"""Deep-only control facts. Keep source spans and shapes, never evaluate expressions."""
import ast
import re

from python_structure import span


def record(module, owner, kind, lines, label, **fields):
    site, = module.proof(kind, lines, role="control")
    module.graph.control.append(dict(source=owner, kind=kind, label=label, site=site,
                                     evidence=[site], status="EXTRACTED", **fields))


def client_guard(module, owner, condition, body):
    """Only a direct equality against a literal HTTP-sized status on an early exit."""
    from typescript_structure import span as ts_span
    if condition.end_byte - condition.start_byte > 256:
        return
    match = re.fullmatch(rb"\(\s*[\w$]+\s*\.\s*status\s*===?\s*([1-5]\d\d)\s*\)", condition.text)
    if match:
        code = int(match[1])
        action = body.type.split("_")[0]
        record(module, owner, "client_guard", (ts_span(condition)[0], ts_span(body)[1]),
               f"Client status {code} → {action}", code=code)


def outcome(statement):
    value = getattr(statement, "value", None)
    if not isinstance(statement, (ast.Assign, ast.AnnAssign, ast.Return)):
        return None
    prefix = "return" if isinstance(statement, ast.Return) else "assign"
    if isinstance(value, ast.Name):
        return f"{prefix} {value.id}"
    if isinstance(value, ast.List) and not value.elts:
        return f"{prefix} empty list"
    if isinstance(value, ast.ListComp) and len(value.generators) == 1:
        gen, = value.generators
        if (isinstance(gen.target, ast.Name) and isinstance(value.elt, ast.Name)
                and gen.target.id == value.elt.id and len(gen.ifs) == 1):
            test = gen.ifs[0]
            if isinstance(test, ast.Compare) and len(test.ops) == 1 and isinstance(test.ops[0], ast.Eq):
                left, right = test.left, test.comparators[0]
                if (isinstance(left, ast.Subscript) and isinstance(left.value, ast.Name)
                        and left.value.id == gen.target.id and isinstance(left.slice, ast.Constant)
                        and left.slice.value == "owner" and isinstance(right, ast.Attribute)
                        and right.attr == "id" and isinstance(right.value, ast.Name)):
                    return f"{prefix} only rows where owner == {right.value.id}.id"
        return f"{prefix} list comprehension"
    return None


def field_name(key):
    return (isinstance(key, str) and re.fullmatch(r"[a-z][a-zA-Z0-9_]{0,47}", key)
            and not re.search("pass|secret|token|credential|auth|key|cookie", key, re.I))


def client_map(module, owner, receiver):
    from typescript_structure import identifier, span as ts_span
    if receiver is not None and receiver.type == "member_expression":
        name = identifier(receiver.child_by_field_name("object"))
        field = identifier(receiver.child_by_field_name("property"))
        if name and field_name(field):
            record(module, owner, "client_map", ts_span(receiver), f"UI maps {name}.{field}", field=field)


def return_shape(node):
    if isinstance(node.value, ast.Dict):
        keys = [k.value for k in node.value.keys if isinstance(k, ast.Constant) and field_name(k.value)]
        return "Return fields " + ", ".join(keys[:12]) if keys else "Return mapping"
    return outcome(node) or "Return"


def python_facts(module, definitions):
    for fn, owner in definitions.items():
        if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        pending = list(fn.body)
        preceding = {}
        while pending:
            node = pending.pop()
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
                continue
            if isinstance(node, ast.Return):
                record(module, owner, "return", span(node), return_shape(node))
            if isinstance(node, ast.If):
                # An elif also requires each earlier condition to have failed.
                # Never reduce a compound expression to just one role comparison.
                prior = preceding.get(node, ())
                simple = isinstance(node.test, ast.Compare) and len(node.test.ops) == 1
                if node.orelse and isinstance(node.orelse[0], ast.If):
                    preceding[node.orelse[0]] = (prior + (node.test.lineno,) if prior is not None
                                                  and simple and len(prior) < 12 else None)
                for side, block in (("then", node.body), ("else", node.orelse)):
                    if not block or (side == "else" and len(block) == 1 and isinstance(block[0], ast.If)):
                        continue
                    result = outcome(block[0]) if len(block) == 1 else None
                    record(module, owner, "branch", (block[0].lineno, block[-1].end_lineno),
                           result or side, condition_line=node.test.lineno, side=side,
                           preceding=list(prior) if simple and prior is not None else None)
            if isinstance(node, ast.ExceptHandler):
                exc = node.type.id if isinstance(node.type, ast.Name) else "exception"
                record(module, owner, "catch", span(node), f"except {exc}")
            pending.extend(ast.iter_child_nodes(node))
