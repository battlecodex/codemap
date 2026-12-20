"""Collect Python messaging sites without evaluating clients, decorators or payloads."""
import ast
import re
from urllib.parse import urlsplit

from database_syntax import FUNCTIONS, arg, assigned, imports, literal, name, qualified
from module_paths import Unresolved, python_stem
from python_structure import span

LABEL = r"[A-Za-z0-9_][A-Za-z0-9_.:-]{0,159}"
HTTP = {"get", "post", "patch", "put", "delete", "head", "options"}


def route(call, topic=None, *, options=True):
    queue = arg(call, None, "queue") if options else None
    unpacked = options and isinstance(call, ast.Call) and any(k.arg is None for k in call.keywords)
    return dict(topic=literal(topic, LABEL), queue=literal(queue, LABEL),
                dynamic_queue=bool(unpacked or (queue is not None and not literal(queue, LABEL))))


def hostname(url):
    if isinstance(url, ast.Constant) and isinstance(url.value, str):
        try:
            parsed = urlsplit(url.value)
            host = parsed.hostname
            if parsed.scheme in ("http", "https") and host and re.fullmatch(r"[a-z0-9.-]{1,253}", host):
                return host
        except ValueError:
            pass
    return None


def number(call, key):
    value = arg(call, None, key)
    if isinstance(value, ast.Constant) and type(value.value) is int and 0 <= value.value <= 2**31 - 1:
        return value.value
    return None


def body_nodes(scope):
    stack = list(scope.body)
    while stack:
        node = stack.pop()
        if isinstance(node, (*FUNCTIONS, ast.ClassDef, ast.Lambda)):
            continue
        yield node
        stack.extend(ast.iter_child_nodes(node))


def extract(module, tree, definitions):
    def emit(source, node, kind, provider, operation, **fields):
        site, = module.proof(f"{kind}@{node.col_offset + 1}", span(node), role="events")
        module.graph.events.append(dict(source=source, kind=kind, provider=provider,
                                        operation=operation, evidence=[site], site=site, **fields))

    aliases = imports(tree)
    top = set(tree.body)
    for stmt in tree.body:
        if isinstance(stmt, ast.ImportFrom) and stmt.level and stmt.module:
            if stmt.module.split(".")[-1] != "broker":
                continue
            try:
                namespace = python_stem(module.path, "." * stmt.level + stmt.module).replace("/", ".")
            except Unresolved:
                continue
            for item in stmt.names:
                alias = item.asname or item.name
                if (module.module, alias) not in module.graph.shadowed:
                    aliases[alias] = namespace + "." + item.name
        if stmt in definitions and assigned(stmt) and isinstance(stmt.value, ast.Call):
            if qualified(stmt.value.func, aliases) == "celery.Celery":
                emit(definitions[stmt], stmt.value, "app", "celery", "Celery")

    aliases = {k: v for k, v in aliases.items() if v.split(".")[0] in ("celery", "requests", "httpx")
               or "broker" in v.split(".")}
    scopes = [(tree, module.module)] + [(fn, key) for fn, key in definitions.items()
                                        if isinstance(fn, FUNCTIONS)]
    for scope, owner in scopes:
        bound = None
        if scope in top:
            for dec in scope.decorator_list:
                fn = dec.func if isinstance(dec, ast.Call) else dec
                namespace, _, op = qualified(fn, aliases).rpartition(".")
                if namespace.split(".")[-1] == "broker" and op == "consume":
                    emit(owner, dec, "consumer", "broker", op, namespace=namespace,
                         **route(dec, arg(dec, 0, "topic")))
                elif (namespace, op) == ("celery", "shared_task") or (
                        isinstance(fn, ast.Attribute) and fn.attr == "task" and name(fn.value)):
                    app = name(fn.value) if isinstance(fn, ast.Attribute) and fn.attr == "task" else None
                    topic = arg(dec, None, "name")
                    emit(owner, dec, "consumer", "celery", "task" if app else "shared_task",
                         app_ref=app, implicit_name=topic is None, **route(dec, topic))
                    auto = arg(dec, None, "autoretry_for")
                    if auto and not (isinstance(auto, (ast.Tuple, ast.List)) and not auto.elts):
                        emit(owner, auto, "retry", "celery", "autoretry_for",
                             max_retries=number(dec, "max_retries"), retry_backoff=(
                                 getattr(arg(dec, None, "retry_backoff"), "value", None) is True))
                    params = scope.args.posonlyargs + scope.args.args
                    if params and getattr(arg(dec, None, "bind"), "value", None) is True:
                        bound = params[0].arg

        visible = aliases.copy()
        nodes = list(body_nodes(scope))
        if scope is not tree:
            for key in aliases:
                if (owner, key) in module.graph.shadowed:
                    visible.pop(key)
            for stmt in nodes:
                if isinstance(stmt, (ast.Import, ast.ImportFrom)):
                    for item in stmt.names:
                        visible.pop(item.asname or item.name.split(".")[0], None)
        for call in nodes:
            if not isinstance(call, ast.Call):
                continue
            fn = call.func
            namespace, _, op = qualified(fn, visible).rpartition(".")
            if namespace.split(".")[-1] == "broker" and op == "publish":
                emit(owner, call, "publish", "broker", op, namespace=namespace,
                     **route(call, arg(call, 0, "topic")))
            elif namespace in ("httpx", "requests") and op in HTTP:
                emit(owner, call, "external", namespace, op, method=op.upper(),
                     host=hostname(arg(call, 0, "url")))
            elif isinstance(fn, ast.Attribute) and (ref := name(fn.value)):
                if fn.attr in ("delay", "apply_async"):
                    emit(owner, call, "publish", "celery", fn.attr, task_ref=ref,
                         **route(call, options=fn.attr != "delay"))
                elif fn.attr == "send_task":
                    emit(owner, call, "publish", "celery", fn.attr, app_ref=ref,
                         **route(call, arg(call, 0, "name")))
                elif fn.attr == "retry" and bound == ref:
                    emit(owner, call, "retry", "celery", "retry",
                         max_retries=number(call, "max_retries"), countdown=number(call, "countdown"))
