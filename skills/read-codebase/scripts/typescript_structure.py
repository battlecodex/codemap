"""Tree-sitter extraction for TS and TSX. No type checking or module resolution."""
from importlib.metadata import PackageNotFoundError, version

from structure import ParseFailure


KINDS = {
    "class_declaration": "class", "abstract_class_declaration": "class",
    "function_declaration": "function", "generator_function_declaration": "function",
    "function_signature": "function", "method_definition": "method",
    "method_signature": "method", "abstract_method_signature": "method",
    "interface_declaration": "interface", "type_alias_declaration": "type",
    "enum_declaration": "enum", "internal_module": "namespace",
    "public_field_definition": "field", "property_signature": "field",
    "variable_declarator": "variable",
}


def parser_for(graph, ext):
    if ext not in graph.parsers:
        try:
            import tree_sitter_typescript as grammar
            from tree_sitter import Language, Parser
            graph.versions.update({k: version(k) for k in ("tree-sitter", "tree-sitter-typescript")})
            graph.versions["frontend"] = "tsx-1"
            capsule = grammar.language_tsx() if ext == ".tsx" else grammar.language_typescript()
            graph.parsers[ext] = Parser(Language(capsule))
        except (ImportError, PackageNotFoundError, OSError, AttributeError, TypeError, ValueError):
            raise ParseFailure("PARSER_UNAVAILABLE") from None
    return graph.parsers[ext]


def span(node):
    start = node.start_point.row + 1
    return start, max(start, node.end_point.row + int(node.end_point.column > 0))


def child(node, kind):
    return next((c for c in node.children if c.type == kind), None)


def identifier(node):
    if node and node.type in {"identifier", "type_identifier", "property_identifier",
                              "private_property_identifier", "shorthand_property_identifier_pattern",
                              "default", "this"}:
        return node.text.decode()
    return None


def module_name(node):
    source = node.child_by_field_name("source")
    return source.text.decode()[1:-1] if source else None


def named_bindings(m, group, parent, source, clause, type_only):
    for item in clause.named_children:
        if item.type not in ("export_specifier", "import_specifier"):
            continue
        name = identifier(item.child_by_field_name("name"))
        alias_node = item.child_by_field_name("alias")
        alias = identifier(alias_node) if alias_node else name
        if not name or not alias:
            m.unknown(parent, group, "non_static_or_redacted", m.proof(m.path, span(item)))
            continue
        m.binding(group, parent, source, name, alias, span(item),
                  type_only=type_only or child(item, "type") is not None)


def imports(m, node, parent):
    require = child(node, "import_require_clause")
    if require:
        m.binding("imports", parent, module_name(require), "*", identifier(child(require, "identifier")), span(node))
        return
    source = module_name(node)
    clause = child(node, "import_clause")
    if not clause:
        m.binding("imports", parent, source, None, None, span(node))
        return
    typed = child(node, "type") is not None
    for item in clause.named_children:
        if item.type == "identifier":
            m.binding("imports", parent, source, "default", identifier(item), span(node), type_only=typed)
        elif item.type == "namespace_import":
            m.binding("imports", parent, source, "*", identifier(child(item, "identifier")), span(node),
                      type_only=typed)
        elif item.type == "named_imports":
            named_bindings(m, "imports", parent, source, item, typed)


def exports(m, node, parent, scope):
    source = module_name(node)
    clause = child(node, "export_clause")
    namespace = child(node, "namespace_export")
    declaration = node.child_by_field_name("declaration")
    typed = child(node, "type") is not None
    default = child(node, "default") is not None
    if declaration:
        walk(m, declaration, parent, scope, "default" if default else "named")
    elif clause:
        named_bindings(m, "exports", parent, source, clause, typed)
    elif namespace or child(node, "*"):
        alias = identifier(child(namespace, "identifier")) if namespace else "*"
        m.binding("exports", parent, source, "*", alias, span(node), type_only=typed)
    elif default:
        value = node.child_by_field_name("value")
        m.binding("exports", parent, None, identifier(value), "default", span(node))
        if value:
            walk(m, value, parent, scope)
    else:
        m.unknown(parent, "exports", "unsupported_export", m.proof(m.path, span(node)))


def binding_names(node):
    name = identifier(node)
    if name:
        yield name
    elif node and node.type in ("array_pattern", "object_pattern", "rest_pattern"):
        for item in node.named_children:
            yield from binding_names(item)
    elif node and node.type in ("pair_pattern", "assignment_pattern", "object_assignment_pattern"):
        yield from binding_names(node.child_by_field_name("value" if node.type == "pair_pattern" else "left"))


def walk(m, node, parent, scope="", exported=None):
    if node.is_error:  # Only validated TSX literal fragments can reach this point.
        return
    if node.type == "import_statement":
        return imports(m, node, parent)
    if node.type == "export_statement":
        return exports(m, node, parent, scope)
    if node.type in ("jsx_opening_element", "jsx_self_closing_element", "variable_declarator",
                     "call_expression", "if_statement"):
        from frontend import observe
        observe(m, node, parent)
    if node.type == "call_expression":
        fn = node.child_by_field_name("function")
        if child(node, "import"):
            m.unknown(parent, "imports", "dynamic_import", m.proof(m.path, span(node)))
        elif fn and fn.type == "member_expression":
            name = identifier(fn.child_by_field_name("object"))
            member = identifier(fn.child_by_field_name("property"))
            m.call(parent, name if member else None, member, span(node))
        else:
            m.call(parent, identifier(fn), None, span(node))
    if node.type in ("arrow_function", "function_expression", "generator_function"):
        owner = node.parent
        if not owner or owner.type != "variable_declarator":
            return
    kind = KINDS.get(node.type)
    if kind:
        names = list(binding_names(node.child_by_field_name("name")))
        value = node.child_by_field_name("value")
        if kind == "variable" and value and value.type in ("arrow_function", "function_expression", "generator_function"):
            kind = "function"
        if not names:
            m.unknown(parent, "declares", "unsupported_name", m.proof(m.path, span(node)))
        for name in names:
            declared = m.declare(parent, kind, scope + name, span(node))
            if exported:
                m.binding("exports", parent, None, name, "default" if exported == "default" else name,
                          span(node), type_only=kind in ("interface", "type"))
        outer_parent, outer_scope = parent, scope
        if len(names) == 1:
            parent, scope = declared, scope + names[0] + "."
    params = node.child_by_field_name("parameters")
    if params:
        for param in params.named_children:
            for name in binding_names(param.child_by_field_name("pattern")):
                m.graph.shadowed.add((parent, name))
    single = node.child_by_field_name("parameter")
    if single:
        m.graph.shadowed.update((parent, name) for name in binding_names(single))
    if node.type not in ("lexical_declaration", "variable_declaration", "ambient_declaration"):
        exported = None
    for item in node.named_children:
        if kind == "variable" and item == value:
            # A variable initializer runs in the surrounding scope.
            walk(m, item, outer_parent, outer_scope)
            continue
        walk(m, item, parent, scope, exported)


def literal_ampersand(node):
    """Restrict grammar recovery to raw text and quoted JSX attribute values."""
    parent = node.parent
    if not node.is_error or not parent:
        return False
    if parent.type != "jsx_element" and not (
            parent.type == "string" and parent.parent and parent.parent.type == "jsx_attribute"):
        return False
    fragment = node.text
    return fragment.startswith(b"&") and not any(c in fragment for c in b"<>{}\"'")


def validate_syntax(root, parser, source, ext):
    # The TSX grammar can classify a bare '&' and following text as ERROR.
    # Only retry when every error is literal. Require a clean parse after a
    # same-width substitution, then extract from the original tree.
    pending = [root]
    probe = first_line = None
    while pending:
        node = pending.pop()
        if node.is_error or node.is_missing:
            if ext != ".tsx" or not literal_ampersand(node):
                raise ParseFailure("PARSE_ERROR", span(node)[0])
            if probe is None:
                probe = bytearray(source)
                first_line = span(node)[0]
            start, end = node.start_byte, node.end_byte
            probe[start:end] = probe[start:end].replace(b"&", b" ")
            continue
        pending.extend(c for c in reversed(node.children) if c.has_error)
    if probe is None or parser.parse(bytes(probe)).root_node.has_error:
        raise ParseFailure("PARSE_ERROR", first_line)


def extract(module, text, ext):
    parser = parser_for(module.graph, ext)
    source = text.encode()
    root = parser.parse(source).root_node
    if root.has_error:
        validate_syntax(root, parser, source, ext)
    walk(module, root, module.module)
