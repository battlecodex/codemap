"""Python data-layer syntax. Never evaluate annotations, SQL, migrations or cache keys."""
import ast
import re

from python_structure import span

IDENT = r"[A-Za-z_]\w{0,95}"
TABLE = rf"{IDENT}(?:\.{IDENT})?"
FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)
STMT = {"select": "read", "update": "write", "insert": "write", "delete": "write"}
TRANSACTIONS = {"begin", "begin_nested", "commit", "rollback", "flush"}
CACHE = {"get", "mget", "hget", "hgetall", "set", "setex", "hset", "delete", "expire", "incr", "exists"}
DDL = {"create_table", "drop_table", "add_column", "drop_column", "alter_column", "create_foreign_key",
       "rename_table", "create_index", "drop_constraint", "create_unique_constraint"}


def name(node):
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
        return node.value.id + "." + node.attr
    return None


def arg(call, pos, key=None):
    if not isinstance(call, ast.Call):
        return None
    if pos is not None and pos < len(call.args):
        return call.args[pos]
    return next((k.value for k in call.keywords if key and k.arg == key), None)


def literal(node, pattern=IDENT):
    if isinstance(node, ast.Constant) and isinstance(node.value, str) and re.fullmatch(pattern, node.value):
        return node.value
    return None


def assigned(stmt):
    if isinstance(stmt, ast.AnnAssign):
        return name(stmt.target)
    if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1:
        return name(stmt.targets[0])
    return None


def imports(tree):
    result = {}
    for stmt in tree.body:
        if isinstance(stmt, ast.ImportFrom) and not stmt.level and stmt.module:
            for item in stmt.names:
                result[item.asname or item.name] = stmt.module + "." + item.name
        elif isinstance(stmt, ast.Import):
            for item in stmt.names:
                root = item.name.split(".")[0]
                result[item.asname or root] = item.name if item.asname else root
    for stmt in tree.body:
        key = stmt.name if isinstance(stmt, (*FUNCTIONS, ast.ClassDef)) else assigned(stmt)
        result.pop(key, None)
    return result


def qualified(node, aliases):
    ref = name(node) or ""
    head, dot, tail = ref.partition(".")
    return aliases[head] + dot + tail if head in aliases else ""


def sql_name(node, aliases):
    module, _, key = qualified(node, aliases).rpartition(".")
    if module in ("sqlalchemy", "sqlalchemy.orm", "sqlalchemy.ext.asyncio", "sqlalchemy.sql"):
        return key
    return None


def model_fields(cls, source, aliases, emit):
    assignments = [(assigned(s), s) for s in cls.body if assigned(s)]
    table_stmt = next((s for key, s in assignments if key == "__tablename__"), None)
    if not table_stmt:
        return
    table = literal(table_stmt.value)
    for key, stmt in assignments:
        if key == "__table_args__" and isinstance(stmt.value, ast.Dict):
            for k, v in zip(stmt.value.keys, stmt.value.values):
                if literal(k) == "schema":
                    schema = literal(v)
                    table = f"{schema}.{table}" if schema and table else None
    fields = []
    for key, stmt in assignments:
        call = stmt.value
        annotation = stmt.annotation if isinstance(stmt, ast.AnnAssign) else None
        mapped = isinstance(annotation, ast.Subscript) and sql_name(annotation.value, aliases) == "Mapped"
        op = sql_name(call.func, aliases) if isinstance(call, ast.Call) else None
        if op in ("Column", "mapped_column", "relationship") or (mapped and not call):
            fields.append((key, stmt, op, annotation.slice if mapped else None))
    if not fields:
        return
    emit(source, "model", table_stmt, table=table)
    for key, stmt, op, hint in fields:
        call = stmt.value
        if op == "relationship":
            target = arg(call, 0, "argument")
            if target is None:
                target = hint.slice if isinstance(hint, ast.Subscript) else hint
            emit(source, "relationship", stmt, table=table, attribute=key, model=name(target) or literal(target))
            continue
        pk = arg(call, None, "primary_key")
        explicit = arg(call, 0, "name")
        column = literal(explicit) if isinstance(explicit, ast.Constant) else key
        primary = pk.value if isinstance(pk, ast.Constant) and type(pk.value) is bool else None
        emit(source, "column", stmt, table=table, attribute=key, column=column, primary_key=primary)
        for item in call.args if call else ():
            if isinstance(item, ast.Call) and sql_name(item.func, aliases) == "ForeignKey":
                emit(source, "foreign_key", item, column=column, table=table,
                     reference=literal(arg(item, 0, "column"), TABLE + r"\." + IDENT))


def table_name(call, pos, key, schema_key="schema"):
    table = literal(arg(call, pos, key), TABLE)
    schema = arg(call, None, schema_key)
    if schema is None or (isinstance(schema, ast.Constant) and schema.value is None):
        return table
    prefix = literal(schema)
    return f"{prefix}.{table}" if prefix and table and "." not in table else None


def migration(call, op, direction, source, aliases, emit):
    pos = 1 if op in {"create_foreign_key", "create_index", "drop_constraint", "create_unique_constraint"} else 0
    if op == "create_foreign_key":
        table = table_name(call, pos, "source_table", "source_schema")
    else:
        table = table_name(call, pos, "old_table_name" if op == "rename_table" else "table_name")
    columns, refs = [], []
    for value in call.args:
        if isinstance(value, ast.Call) and sql_name(value.func, aliases) == "Column":
            columns.append(literal(arg(value, 0, "name")))
            for fk in value.args:
                if isinstance(fk, ast.Call) and sql_name(fk.func, aliases) == "ForeignKey":
                    refs.append(literal(arg(fk, 0, "column"), TABLE + r"\." + IDENT))
    if op in ("drop_column", "alter_column"):
        columns.append(literal(arg(call, 1, "column_name")))
    if op == "create_foreign_key":
        target = table_name(call, 2, "referent_table", "referent_schema")
        local, remote = arg(call, 3, "local_cols"), arg(call, 4, "remote_cols")
        if isinstance(local, (ast.List, ast.Tuple)) and isinstance(remote, (ast.List, ast.Tuple)):
            columns.extend(literal(n) for n in local.elts)
            refs.extend(f"{target}.{literal(n)}" if target and literal(n) else None for n in remote.elts)
        else:
            refs.append(None)
    info = {}
    if op == "rename_table":
        info["new_table"] = table_name(call, 1, "new_table_name")
    emit(source, "migration", call, operation=op, direction=direction, table=table,
         columns=columns, references=refs, **info)


def statement(expr, aliases):
    """Recognize a statement only at an execution site. Retain no SQL text."""
    while isinstance(expr, ast.Call) and isinstance(expr.func, ast.Attribute) and isinstance(expr.func.value, ast.Call):
        expr = expr.func.value
    if not isinstance(expr, ast.Call):
        return None
    op = sql_name(expr.func, aliases)
    first = arg(expr, 0)
    if op in STMT:
        return STMT[op], dict(operation=op, model=name(first))
    if op == "text" and isinstance(first, ast.Constant) and isinstance(first.value, str):
        text = first.value.strip().removesuffix(";")
        if len(text) > 4096 or any(s in text for s in (";", "--", "/*")):
            return None
        match = re.fullmatch(rf"(select\s+[\w.,* ]+\s+from|insert\s+into|update|delete\s+from)\s+"
                             rf"({TABLE})(?:\s.*|\(.*)?", text, re.I | re.S)
        if match:
            verb = match[1].lower().split()[0]
            return STMT[verb], dict(operation=verb, table=match[2])
    return None


def client_type(expr, aliases, clients):
    if isinstance(expr, ast.Subscript) and qualified(expr.value, aliases) == "typing.Annotated":
        if isinstance(expr.slice, ast.Tuple) and expr.slice.elts:
            expr = expr.slice.elts[0]
    if isinstance(expr, ast.Call):
        expr = expr.func
        if clients.get(name(expr)) == "factory":
            return "session"
    cls = qualified(expr, aliases)
    if sql_name(expr, aliases) in ("Session", "AsyncSession", "Connection", "AsyncConnection"):
        return "session"
    if sql_name(expr, aliases) in ("sessionmaker", "async_sessionmaker"):
        return "factory"
    if cls in ("redis.Redis", "redis.asyncio.Redis", "redis.StrictRedis", "redis.from_url"):
        return "redis"
    return None


def statements(body):
    """Stay inside the current lexical scope. Source order is not execution order."""
    pending = list(body)
    while pending:
        node = pending.pop()
        if isinstance(node, (*FUNCTIONS, ast.ClassDef, ast.Lambda)):
            continue
        pending.extend(ast.iter_child_nodes(node))
        if isinstance(node, (ast.Assign, ast.AnnAssign, ast.Call, ast.With, ast.AsyncWith)):
            yield node


def query_terminal(call, clients):
    """A bare Session.query constructs a query. Only classify recognized consumers."""
    terminal = call.func.attr
    if terminal not in ("first", "all", "one", "one_or_none", "count", "scalar", "get", "update", "delete"):
        return None
    inner = call.func.value
    while isinstance(inner, ast.Call) and isinstance(inner.func, ast.Attribute):
        if inner.func.attr == "query":
            if clients.get(name(inner.func.value)) == "session":
                return name(arg(inner, 0))
            break
        if inner.func.attr not in ("filter", "filter_by", "order_by", "limit", "offset", "options", "join"):
            break
        inner = inner.func.value
    return None


def activity(fn, source, aliases, globals_, emit):
    clients = globals_.copy()
    objects = {}
    if isinstance(fn, FUNCTIONS):
        args = fn.args
        for p in args.posonlyargs + args.args + args.kwonlyargs:
            clients[p.arg] = client_type(p.annotation, aliases, clients)
            aliases.pop(p.arg, None)
        for dec in fn.decorator_list:
            decorator = qualified(dec.func if isinstance(dec, ast.Call) else dec, aliases)
            if decorator in ("functools.cache", "functools.lru_cache"):
                emit(source, "cache", dec, operation=decorator.split(".")[-1], client="functools")
    for n in sorted(statements(fn.body), key=lambda item: (item.lineno, item.col_offset)):
        if isinstance(n, (ast.With, ast.AsyncWith)):
            for item in n.items:
                if isinstance(item.optional_vars, ast.Name):
                    clients[item.optional_vars.id] = client_type(item.context_expr, aliases, clients)
            continue
        key = assigned(n)
        if key:
            expr = n.value
            annotation = n.annotation if isinstance(n, ast.AnnAssign) else None
            clients[key] = client_type(expr, aliases, clients) or client_type(annotation, aliases, clients)
            aliases.pop(key, None)
            objects[key] = expr
            continue
        if not isinstance(n, ast.Call) or not isinstance(n.func, ast.Attribute):
            continue
        owner, op = name(n.func.value), n.func.attr
        if qualified(n.func.value, aliases) == "alembic.op" and op in DDL:
            direction = getattr(fn, "name", None)
            if direction in ("upgrade", "downgrade"):
                migration(n, op, direction, source, aliases, emit)
            continue
        client = clients.get(owner)
        query_model = query_terminal(n, clients)
        if query_model:
            emit(source, "write" if op in ("update", "delete") else "read", n, operation=op, model=query_model)
            continue
        if client == "redis" and op in CACHE:
            emit(source, "cache", n, operation=op, client="redis")
        if client != "session":
            continue
        first = arg(n, 0, "statement")
        if op in TRANSACTIONS:
            emit(source, "transaction", n, operation=op)
        elif op == "get":
            emit(source, "read", n, operation=op, model=name(first))
        elif op in ("add", "merge", "delete"):
            expr = objects.get(name(first), first)
            model = name(expr.func) if isinstance(expr, ast.Call) else None
            emit(source, "write", n, operation=op, model=model)
        elif op in ("execute", "scalars", "scalar", "stream", "stream_scalars"):
            parsed = statement(objects.get(name(first), first), aliases)
            if parsed:
                kind, fields = parsed
                emit(source, kind, n, **fields)
            else:
                emit(source, "statement", n, operation=op, reason="dynamic_or_unsupported_statement")
    return clients


def extract(module, tree, definitions):
    aliases = imports(tree)
    if not any(s.split(".")[0] in {"sqlalchemy", "alembic", "redis", "functools"} for s in aliases.values()):
        return

    def emit(source, kind, node, **info):
        site, = module.proof(f"{kind}@{node.col_offset+1}", span(node), role="database")
        module.graph.database.append(dict(source=source, kind=kind, site=site, evidence=[site], **info))

    clients = activity(tree, module.module, aliases.copy(), {}, emit)
    for node, source in definitions.items():
        if isinstance(node, ast.ClassDef):
            model_fields(node, source, aliases, emit)
        elif isinstance(node, FUNCTIONS):
            activity(node, source, aliases.copy(), clients, emit)
