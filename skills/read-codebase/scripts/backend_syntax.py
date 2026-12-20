"""Collect module-level FastAPI declarations from Python AST, without execution."""
import ast
import re

from python_structure import span

METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS", "TRACE"}
FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)


def ref(node):
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
        return node.value.id + "." + node.attr
    return None


def keyword(call, key, position=None):
    for arg in call.keywords:
        if arg.arg == key:
            return arg.value
    if position is not None and position < len(call.args):
        return call.args[position]
    return None


def string(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return None


def path(call, key):
    value = keyword(call, key, 0 if key == "path" else None)
    if value is None and key == "prefix" and all(k.arg for k in call.keywords):
        return ""
    text = string(value)
    if text == "":
        return ""
    if text and re.fullmatch(r"/(?!/)[\w./{}:-]{0,255}", text):
        if key != "prefix" or not text.endswith("/"):
            return text
    return None


def methods(call, action):
    if action.upper() in METHODS:
        return [action.upper()]
    values = keyword(call, "methods")
    if values is None and all(k.arg for k in call.keywords):
        return ["GET"]
    if isinstance(values, (ast.Tuple, ast.List, ast.Set)) and values.elts:
        names = {(string(n) or "").upper() for n in values.elts}
        if names <= METHODS:
            return sorted(names)
    return []


def framework_names(tree):
    aliases = {}
    for stmt in tree.body:
        if isinstance(stmt, ast.ImportFrom) and not stmt.level and stmt.module in (
                "fastapi", "fastapi.routing", "fastapi.applications", "fastapi.params", "fastapi.exceptions"):
            for item in stmt.names:
                aliases[item.asname or item.name] = item.name
        if isinstance(stmt, ast.Import):
            for item in stmt.names:
                if item.name == "fastapi":
                    aliases[item.asname or item.name] = "fastapi"
    return aliases


def extract(module, tree, definitions):
    aliases = framework_names(tree)

    def framework(node):
        name = ref(node)
        if not name:
            return None
        base, dot, member = name.partition(".")
        if dot:
            return member if aliases.get(base) == "fastapi" else None
        return aliases.get(base)

    def emit(source, kind, node, **info):
        site, = module.proof(f"{kind}@{node.col_offset+1}", span(node), role="backend")
        module.graph.backend.append(dict(source=source, kind=kind, site=site, evidence=[site], **info))
        return site

    def dependency(source, node, **info):
        if isinstance(node, ast.Call) and framework(node.func) in ("Depends", "Security"):
            name = ref(keyword(node, "dependency", 0))
        else:
            name = None
        emit(source, "dependency", node, name=name, **info)

    def options(source, call, site):
        deps = keyword(call, "dependencies")
        if isinstance(deps, (ast.List, ast.Tuple)):
            for dep in deps.elts:
                dependency(source, dep, scope=site)
        elif deps:
            dependency(source, deps, scope=site)

    def register(call, handler=None):
        if not isinstance(call, ast.Call) or not isinstance(call.func, ast.Attribute):
            return
        receiver, action = ref(call.func.value), call.func.attr
        source = module.module
        if handler is None and action == "include_router":
            site = emit(source, "include", call, receiver=receiver, prefix=path(call, "prefix"),
                        name=ref(keyword(call, "router", 0)))
        elif handler and action == "exception_handler":
            exc = keyword(call, "exc_class_or_status_code", 0)
            label = ref(exc)
            if isinstance(exc, ast.Constant) and type(exc.value) is int and 100 <= exc.value <= 599:
                label = str(exc.value)
            emit(source, "error_handler", call, receiver=receiver, name=handler.name, exception=label)
            return
        elif (handler and action == "middleware") or (not handler and action == "add_middleware"):
            name = handler.name if handler else ref(keyword(call, "middleware_class", 0))
            emit(source, "middleware", call, receiver=receiver, name=name)
            return
        elif ((handler and (action in ("api_route", "route") or action.upper() in METHODS))
              or (not handler and action == "add_api_route")):
            name = handler.name if handler else ref(keyword(call, "endpoint", 1))
            site = emit(source, "route", call, receiver=receiver, name=name,
                        path=path(call, "path"), methods=methods(call, action))
        else:
            return
        options(source, call, site)

    for stmt in tree.body:
        if isinstance(stmt, (ast.Assign, ast.AnnAssign)) and isinstance(stmt.value, ast.Call):
            targets = stmt.targets if isinstance(stmt, ast.Assign) else [stmt.target]
            call = stmt.value
            constructor = framework(call.func)
            if (len(targets) == 1 and isinstance(targets[0], ast.Name)
                    and constructor in ("FastAPI", "APIRouter")):
                app = constructor == "FastAPI"
                key = definitions[stmt]
                site = emit(key, "app" if app else "router", call, name=targets[0].id,
                            factory=ref(call.func), prefix="" if app else path(call, "prefix"))
                options(key, call, site)
        elif isinstance(stmt, ast.Expr):
            register(stmt.value)
        elif isinstance(stmt, FUNCTIONS):
            source = definitions[stmt]
            for decorator in stmt.decorator_list:
                register(decorator, stmt)
            args = stmt.args
            for default in args.defaults + args.kw_defaults:
                if isinstance(default, ast.Call) and framework(default.func) in ("Depends", "Security"):
                    dependency(source, default)
            for arg in args.posonlyargs + args.args + args.kwonlyargs:
                annotation = arg.annotation
                if (isinstance(annotation, ast.Subscript)
                        and ref(annotation.value) in ("Annotated", "typing.Annotated")
                        and isinstance(annotation.slice, ast.Tuple)):
                    for meta in annotation.slice.elts[1:]:
                        if isinstance(meta, ast.Call) and framework(meta.func) in ("Depends", "Security"):
                            dependency(source, meta)
            inspect_body(stmt, source, framework, emit)


def inspect_body(function, source, framework, emit):
    """Do not assign checks inside nested definitions to the outer function."""
    pending = list(function.body)
    conditions = {}
    while pending:
        node = pending.pop()
        if isinstance(node, (*FUNCTIONS, ast.ClassDef, ast.Lambda)):
            continue
        pending.extend(ast.iter_child_nodes(node))
        if isinstance(node, ast.ExceptHandler):
            emit(source, "except", node, exception=ref(node.type))
        elif isinstance(node, ast.Raise) and isinstance(node.exc, ast.Call):
            if framework(node.exc.func) == "HTTPException":
                status = keyword(node.exc, "status_code", 0)
                code = status.value if isinstance(status, ast.Constant) else None
                if type(code) is not int or not 100 <= code <= 599:
                    match = re.fullmatch(r"\w+\.HTTP_(\d{3})_\w+", ref(status) or "")
                    code = int(match[1]) if match else None
                emit(source, "error", node, code=code, **conditions.get(node, {}))
        elif isinstance(node, ast.If):
            tests = node.test.values if isinstance(node.test, ast.BoolOp) else [node.test]
            for test in tests:
                if not isinstance(test, ast.Compare) or len(test.ops) != 1:
                    continue
                if (ref(test.left) or "").split(".")[-1] != "role":
                    continue
                op = {ast.Eq: "==", ast.NotEq: "!=", ast.In: "in", ast.NotIn: "not in"}.get(type(test.ops[0]))
                if not op:
                    continue
                rhs = test.comparators[0]
                values = rhs.elts if isinstance(rhs, (ast.Tuple, ast.Set, ast.List)) else [rhs]
                for value in values:
                    label = string(value) or ref(value)
                    if not label or not re.fullmatch(r"[\w.-]{1,48}", label):
                        label = None
                    site = emit(source, "role", test, role=label, operator=op)
                    if test is node.test and len(values) == 1:
                        for branch, statements in (("then", node.body), ("else", node.orelse)):
                            for stmt in statements:
                                if isinstance(stmt, ast.Raise):
                                    conditions[stmt] = dict(condition=site, branch=branch)
