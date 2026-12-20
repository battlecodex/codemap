"""Static TS/TSX observations. Keep syntax separate from cross-file resolution."""
from collections import defaultdict, deque
import re

from module_paths import Unresolved
from snapshot_store import StoreError, require
from typescript_structure import child, identifier, span


def field(node, name):
    return node.child_by_field_name(name) if node else None


def first(node):
    return next((c for c in node.named_children if c.type != "comment"), None) if node else None


def literal(node):
    if node and node.type == "string" and node.end_byte - node.start_byte <= 512:
        return node.text.decode()[1:-1]
    return None


def path_only(value):
    # Do not retain authorities, URL parameters, fragments or arbitrary expressions.
    value = re.split(r"[?#]", value, 1)[0]
    if re.fullmatch(r"/(?!/)(?:[\w./:-]|\{param\}){0,255}", value):
        return value
    return None


def endpoint(node):
    if not node:
        return None, ["path", "origin"]
    value = literal(node) or ""
    origin = "origin"
    if node.type == "template_string" and node.end_byte - node.start_byte <= 512:
        parts = []
        for part in node.named_children:
            if part.type == "string_fragment":
                parts.append(part.text.decode())
            elif part.type == "template_substitution":
                if not parts:
                    origin = "env" if b".env." in part.text else "dynamic_base"
                else:
                    parts.append("{param}")
            else:
                return None, ["path", "origin"]
        value = "".join(parts)
    elif node.type == "binary_expression" and child(node, "+"):
        left = field(node, "left")
        if left.type in ("identifier", "member_expression"):
            origin = "env" if b".env." in left.text else "dynamic_base"
            value = literal(field(node, "right")) or ""
    elif node.type == "member_expression" and b".env." in node.text:
        origin = "env"
    if re.match(r"^https?://", value):
        origin = "redacted_origin"
        value = re.sub(r"^https?://[^/?#]+", "", value)
    path = path_only(value)
    return path, [origin, "rewrite"] + ([] if path else ["path"])


def fetch_method(options):
    if options is None:
        return "GET"
    if options.type != "object":
        return None
    result = "GET"
    for prop in options.named_children:
        if prop.type == "comment":
            continue
        key = field(prop, "key")
        name = identifier(key) or literal(key)
        if not name or prop.type != "pair":
            result = None
        elif name == "method":
            result = (literal(field(prop, "value")) or "").upper()
    return result if result in {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"} else None


def observe(m, node, owner):
    """Called in the existing syntax walk with the lexical declaration ID."""
    def add(kind, site=node, **values):
        m.graph.frontend.append(dict(source=owner, kind=kind, evidence=m.proof(kind, span(site), role="frontend"),
                                     **values))

    if node.type == "call_expression":
        fn = field(node, "function")
        args = field(node, "arguments")
        if not args or args.type != "arguments":
            return
        name = identifier(fn)
        member = identifier(field(fn, "property"))
        receiver = identifier(field(fn, "object"))
        if m.graph.deep and member == "map":
            from control import client_map
            client_map(m, owner, field(fn, "object"))
        if name == "fetch" or (receiver == "axios" and member in ("get", "post", "put", "patch", "delete")):
            values = [a for a in args.named_children if a.type != "comment"]
            path, unknown = endpoint(values[0] if values else None)
            method = member.upper() if member else fetch_method(values[1] if len(values) > 1 else None)
            if name and not path and len(values) < 2:
                method = None  # A Request instance can supply its own method.
            if not method:
                unknown.append("method")
            add("request", client=name or receiver, method=method, path=path, unknown=unknown)
        return
    if node.type == "variable_declarator":
        names, value = field(node, "name"), field(node, "value")
        if names.type == "array_pattern" and value and value.type == "call_expression":
            fn = field(value, "function")
            pair = [identifier(n) for n in names.named_children]
            if len(pair) == 2 and all(pair) and (identifier(fn) == "useState" or fn.text == b"React.useState"):
                add("state", state=pair[0], setter=pair[1], hook="React" if fn.type == "member_expression" else "useState")
        return
    if node.type == "if_statement":
        body = field(node, "consequence")
        if body.type == "statement_block":
            body = first(body)
        if body and body.type in ("return_statement", "throw_statement"):
            condition = field(node, "condition")
            if m.graph.deep:
                from control import client_guard
                client_guard(m, owner, condition, body)
            pending, names = [condition], set()
            while pending:
                term = pending.pop()
                if term.type == "identifier":
                    names.add(identifier(term))
                elif term.type not in ("arrow_function", "function_expression"):
                    pending.extend(term.named_children)
            add("guard", condition, exit=body.type.split("_")[0], identifiers=sorted(names))
        return

    tag = identifier(field(node, "name"))
    if not tag:
        return
    if owner not in m.graph.jsx_owners:
        m.graph.jsx_owners.add(owner)
        add("component")
    context = {}
    element = node
    while element:
        opening = field(element, "open_tag") if element.type == "jsx_element" else element
        if opening and opening.type in ("jsx_opening_element", "jsx_self_closing_element"):
            if identifier(field(opening, "name")) == "form":
                context["form_at"] = [opening.start_point.row+1, opening.start_point.column+1]
                break
        if element.type in ("function_declaration", "arrow_function", "function_expression"):
            break
        element = element.parent
    context["element_at"] = [node.start_point.row+1, node.start_point.column+1]
    attrs = {}
    for a in node.named_children:
        if a.type == "jsx_attribute":
            key = identifier(first(a))
            val = a.named_children[1] if len(a.named_children) > 1 else None
            attrs[key] = (a, first(val) if val and val.type == "jsx_expression" else val)
    if tag == "Route" and "path" in attrs:
        element = attrs.get("element", (None, None))[1]
        if element and element.type == "jsx_element":
            element = field(element, "open_tag")
        component = identifier(field(element, "name")) or identifier(attrs.get("Component", (None, None))[1])
        add("route", ref=component, path=path_only(literal(attrs["path"][1]) or ""), convention="jsx")
    elif tag[0].isupper():
        add("renders", ref=tag)
    elif tag == "form":
        add("form", **context)
    elif tag in ("input", "select", "textarea"):
        value = attrs.get("value", attrs.get("checked", (None, None)))[1]
        add("field", tag=tag, binding=identifier(value), **context)
        for key in ("required", "minLength", "maxLength", "pattern", "min", "max"):
            if key in attrs:
                site, expr = attrs[key]
                if key == "required" and expr and expr.type == "false":
                    continue
                add("validation", site, rule=key, **context)
    for key, (attr, value) in attrs.items():
        if not key or not re.fullmatch(r"on[A-Z]\w*", key):
            continue
        if value and value.type == "arrow_function":
            # Only a direct expression or one simple statement. Never follow a nested callback.
            body = field(value, "body")
            if body.type == "statement_block" and len(body.named_children) == 1:
                body = first(body)
            if body and body.type in ("expression_statement", "return_statement"):
                body = first(body)
            if body and body.type == "await_expression":
                body = first(body)
            name = identifier(field(body, "function")) if body and body.type == "call_expression" else None
            params = field(value, "parameters")
            if params:
                from typescript_structure import binding_names
                if any(name in binding_names(field(p, "pattern")) for p in params.named_children):
                    name = None
            elif name == identifier(field(value, "parameter")):
                name = None
        else:
            name = identifier(value)
        add("event", attr, ref=name, tag=tag, event=key, **context)

def binding(resolver, owner, name):
    """Return the nearest import or a sentinel for shadowed/absent names."""
    while owner:
        key = owner, name
        if key in resolver.graph.shadowed or resolver.locals.get(key):
            return False
        imports = resolver.imported.get(key)
        if imports:
            return imports[0] if len(imports) == 1 and not imports[0]["type_only"] else False
        owner = resolver.parents.get(owner)
    return None


def file_route(module):
    parts = module.split("/")
    if not module.endswith(".tsx"):
        return None
    for i in range(len(parts)-2, -1, -1):
        if parts[i] == "app" and parts[-1] == "page.tsx":
            segments = [p for p in parts[i+1:-1] if not re.fullmatch(r"\([^()]+\)", p)]
        elif parts[i] == "pages":
            segments = parts[i+1:-1] + [parts[-1][:-4]]
            if segments[0] == "api" or segments[-1] in ("_app", "_document", "_error"):
                return None
            if segments[-1] == "index":
                segments.pop()
        else:
            continue
        if any(p.startswith(("@", "_", "(")) for p in segments):
            return None
        return "/" + "/".join(segments)
    return None


def resolve(resolver):
    """Always rebind cached JSX after the regular imports and calls have been linked."""
    g = resolver.graph
    for item in g.exports:
        if item["alias"] != "default" or item["type_only"] or item["module"] is not None:
            continue
        source = item["source"]
        path = file_route(resolver.nodes[source]["module"])
        if path is None:
            continue
        g.frontend.append(dict(source=source, kind="route", convention="file", path=path,
                               ref=item["name"], evidence=item["evidence"]))
    states = {}
    for fact in g.frontend:
        if fact["kind"] != "state":
            continue
        hook = binding(resolver, fact["source"], fact["hook"])
        if hook and hook["module"] == "react" and hook["name"] in ("useState", "default", "*"):
            for name in (fact["state"], fact["setter"]):
                states[fact["source"], name] = fact
            yield dict(fact, status="INFERRED", evidence=sorted(fact["evidence"] + hook["evidence"]))

    for fact in g.frontend:
        kind, source = fact["kind"], fact["source"]
        result = dict(fact, status="EXTRACTED")
        if kind == "state":
            continue
        if kind == "request":
            client = binding(resolver, source, fact["client"])
            if fact["client"] == "fetch":
                if client is not None:
                    continue
            elif not client or client["module"] != "axios" or client["name"] not in ("default", "*"):
                continue
            result["status"] = "INFERRED"
        elif kind == "guard":
            used = []
            evidence = set(fact["evidence"])
            for name in result.pop("identifiers"):
                scope = source
                while scope:
                    key = scope, name
                    if key in g.shadowed:
                        break
                    if resolver.locals.get(key):
                        state = states.get(key)
                        if state and name == state["state"] and len(resolver.locals[key]) == 1:
                            used.append(name)
                            evidence.update(state["evidence"])
                        break
                    scope = resolver.parents.get(scope)
            if used:
                result.update(states=used, evidence=sorted(evidence), status="INFERRED")
        elif kind == "field":
            state = states.get((source, fact["binding"]))
            if state and state["state"] == fact["binding"]:
                result.update(state=state["state"], status="INFERRED",
                              evidence=sorted(fact["evidence"] + state["evidence"]))
        elif kind in ("route", "renders", "event"):
            name = result.pop("ref")
            proof = set(fact["evidence"])
            state = states.get((source, name))
            try:
                if not name:
                    raise Unresolved("dynamic_binding")
                if kind == "event" and state and name == state["setter"]:
                    proof.update(state["evidence"])
                    result.update(setter=name, state=state["state"])
                else:
                    result["target"] = resolver.callee(source, name, None, proof)
                result.update(status="INFERRED", evidence=sorted(proof))
            except Unresolved as exc:
                result.update(status="UNKNOWN", reason=exc.args[0])
            if kind == "route" and not fact["path"]:
                result.update(status="UNKNOWN", reason="dynamic_path")
        elif kind == "component":
            if resolver.nodes[source]["kind"] != "function":
                continue
            result["status"] = "INFERRED"
        yield result


def site(fact, nodes, proofs):
    """Prefer a usage site over an import or declaration in the same file."""
    source = nodes[fact["source"]]["module"]
    local = [proofs[i] for i in fact["evidence"] if proofs[i]["path"] == source]
    primary = [p for p in local if (p.get("role") == "frontend" and p["symbol"] == fact["kind"])
               or (p.get("role") == "call" and fact["kind"] == "calls")]
    return min(primary or local, key=lambda p: p["lines"])


def project(data, graph, nodes, proofs):
    version = data["profile"]["parser"].get("frontend")
    if version != "tsx-1" and (version or any(n["module"].lower().endswith((".tsx", ".ts", ".mts", ".cts"))
                                             for n in nodes.values())):
        raise StoreError("FRONTEND_UNAVAILABLE")
    require(not version or "frontend" in graph)
    observations = graph.get("frontend", [])
    # Traverse from JSX/route candidates only. A bare import is never a call.
    links = defaultdict(list)
    roots = set()
    for f in observations:
        if f["kind"] == "route" and "target" in f:
            roots.add(f["target"])
        if f["kind"] in ("component", "form", "event") and nodes[f["source"]]["kind"] == "function":
            roots.add(f["source"])
        if "target" in f and f["kind"] != "route":
            links[f["source"]].append(f)
    for edge in graph["edges"]:
        if edge["kind"] == "calls":
            links[edge["source"]].append(edge)
    seen = set(roots)
    queue = deque(sorted(roots))
    calls = []
    while queue:
        source = queue.popleft()
        for edge in links[source]:
            if edge["kind"] == "calls":
                calls.append(edge)
            if edge["target"] not in seen:
                seen.add(edge["target"])
                queue.append(edge["target"])
    facts = []
    for f in observations:
        if f["kind"] == "guard" and f["source"] not in seen:
            continue
        if f["kind"] == "request":
            f = dict(f, linked_to_ui=f["source"] in seen)
        facts.append(f)
    facts.extend(calls)
    facts.sort(key=lambda f: (nodes[f["source"]]["module"], site(f, nodes, proofs)["lines"], f["kind"]))
    ids = {f[k] for f in facts for k in ("source", "target") if k in f}
    selected = [nodes[i] for i in sorted(ids)]
    refs = {i for item in facts + selected for i in item["evidence"]}
    data["limitations"].extend([
        "Routes and JSX owners are candidates. Events and calls do not prove execution or ordering.",
        "Guards are early exits. Validation attributes do not prove enforcement.",
        "HTTP clients are static candidates. Origin, environment, rewrites and backend matching are unverified.",
        "Only TS/TSX syntax is covered. Dynamic bindings, callbacks and client abstractions may be missing.",
    ])
    attach_routes(facts)
    return dict(data, facts=facts, nodes=selected, evidence=[proofs[i] for i in sorted(refs)])


def attach_routes(facts):
    """A shortest syntactic witness per request. Indices refer to the sorted view."""
    previous, links, pending = {}, defaultdict(list), deque()
    for index, f in enumerate(facts):
        if "target" not in f or f["status"] == "UNKNOWN":
            continue
        if f["kind"] == "route":
            if f["target"] not in previous:
                previous[f["target"]] = (None, index)
                pending.append(f["target"])
        else:
            links[f["source"]].append((f["target"], index))
    while pending:
        source = pending.popleft()
        for target, index in links[source]:
            if target not in previous:
                previous[target] = (source, index)
                pending.append(target)
    for f in facts:
        if f["kind"] != "request":
            continue
        key, path = f["source"], []
        while key in previous and len(path) < 32:
            key, index = previous[key]
            path.append(index)
        f["via"] = path[::-1] if key is None else None
        f["via_truncated"] = key in previous


def markdown_lines(data, literal):
    nodes = {n["id"]: n for n in data["nodes"]}
    proofs = {e["id"]: e for e in data["evidence"]}

    def label(key):
        node = nodes[key]
        return node["module"] if node["kind"] == "module" else node["module"] + " · " + node["name"]

    lines = ["", f"Snapshot · {data['snapshot']} · Lane · {literal(data['lane'])}",
             f"Active · {data['active'] or 'none'} · Current lane · {literal(data['current_lane'])}",
             "", "## Static frontend evidence", ""]
    for f in [item for item in data["facts"] if item.get("via")][:10]:
        steps = [data["facts"][i] for i in f["via"]]
        chain = [steps[0]["path"]] + [nodes[s["target"]]["name"] for s in steps]
        chain.append((f["method"] or "?") + " " + (f["path"] or "?"))
        lines.append("- Candidate · " + literal(" → ".join(chain)))
    lines += ["", "| Source | Relation | Detail | Status | Saved location |", "|---|---|---|---|---|"]
    for fact in data["facts"][:100]:
        source = fact["source"]
        details = []
        for key in ("event", "tag", "state", "setter", "rule", "exit", "client", "method", "path", "reason"):
            if key in fact and not (key == "method" and fact["kind"] == "calls"):
                details.append(f"{key}={fact[key] or '?'}")
        if "target" in fact:
            details.append("→ " + label(fact["target"]))
        if "states" in fact:
            details.append("state=" + ", ".join(fact["states"]))
        if "unknown" in fact:
            details.append("unknown " + ", ".join(fact["unknown"]))
            if not fact["linked_to_ui"]:
                details.append("no UI link established")
        if "form_at" in fact:
            details.append("form L" + str(fact["form_at"][0]))
        proof = site(fact, nodes, proofs)
        start, end = proof["lines"]
        location = f"L{start}" if start == end else f"L{start}–{end}"
        values = [label(source), fact["kind"], " · ".join(details), fact["status"], location]
        lines.append("| " + " | ".join(map(literal, values)) + " |")
    lines += ["", f"Showing {min(len(data['facts']), 100)} of {len(data['facts'])} facts. "
              "Use JSON for all locations and evidence hashes.", ""]
    return lines + ["- " + text for text in data["limitations"]]
