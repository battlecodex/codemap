"""Python syntax only. Never import a target module or evaluate __all__."""
import ast
import warnings

from structure import ParseFailure


def span(node):
    return node.lineno, node.end_lineno or node.lineno


def names(target):
    if isinstance(target, ast.Name):
        yield target.id
    elif isinstance(target, (ast.List, ast.Tuple)):
        for elt in target.elts:
            yield from names(elt)
    elif isinstance(target, ast.Starred):
        yield from names(target.value)


class Visitor(ast.NodeVisitor):
    def __init__(self, module, tree):
        self.m = module
        self.parent = module.module
        self.scope = ""
        self.body = set(tree.body)
        self.public = {}
        self.explicit = None
        self.dynamic = None
        self.definitions = {}

    def remember(self, name, node):
        if self.parent == self.m.module and not name.startswith("_") and name != "*":
            self.public[name] = span(node)

    def declaration(self, node, kind, name):
        self.remember(name, node)
        key = self.m.declare(self.parent, kind, self.scope + name, span(node))
        if node in self.body or kind in ("function", "class"):
            self.definitions[node] = key
        return key

    def nested(self, node, kind):
        parent, scope = self.parent, self.scope
        self.parent = self.declaration(node, kind, node.name)
        self.scope += node.name + "."
        if kind == "function":
            args = node.args
            for arg in [*args.posonlyargs, *args.args, *args.kwonlyargs, args.vararg, args.kwarg]:
                if arg:
                    self.m.graph.shadowed.add((self.parent, arg.arg))
        for child in node.body:
            self.visit(child)
        self.parent, self.scope = parent, scope

    def visit_FunctionDef(self, node):
        self.nested(node, "function")

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_Call(self, node):
        fn = node.func
        if isinstance(fn, ast.Name):
            self.m.call(self.parent, fn.id, None, span(node))
        elif isinstance(fn, ast.Attribute) and isinstance(fn.value, ast.Name):
            self.m.call(self.parent, fn.value.id, fn.attr, span(node))
        else:
            self.m.call(self.parent, None, None, span(node))
        self.generic_visit(node)

    def visit_Lambda(self, node):
        # No named caller for an anonymous body.
        return

    def visit_comprehension(self, node):
        self.m.graph.shadowed.update((self.parent, name) for name in names(node.target))
        self.generic_visit(node)

    def visit_ClassDef(self, node):
        self.nested(node, "class")

    def visit_TypeAlias(self, node):
        self.declaration(node, "type", node.name.id)

    def visit_Import(self, node):
        for item in node.names:
            alias = item.asname or item.name.split(".")[0]
            mode = "root" if "." in item.name and not item.asname else "direct"
            self.m.binding("imports", self.parent, item.name, item.name, alias, span(node), module_import=mode)
            self.remember(alias, node)

    def visit_ImportFrom(self, node):
        source = "." * node.level + (node.module or "")
        for item in node.names:
            alias = item.asname or item.name
            self.m.binding("imports", self.parent, source, item.name, alias, span(node))
            if node.module != "__future__":
                self.remember(alias, node)

    def visit_Assign(self, node):
        for target in node.targets if isinstance(node, ast.Assign) else [node.target]:
            for name in names(target):
                self.declaration(node, "variable", name)
                if self.parent == self.m.module and name == "__all__":
                    value = node.value
                    if (isinstance(target, ast.Name) and node in self.body and
                            isinstance(value, (ast.List, ast.Tuple)) and
                            all(isinstance(i, ast.Constant) and isinstance(i.value, str)
                                and i.value.isidentifier() for i in value.elts)):
                        self.explicit = value.elts
                    else:
                        self.dynamic = node
        self.generic_visit(node)

    visit_AnnAssign = visit_Assign

    def visit_Name(self, node):
        if isinstance(node.ctx, ast.Store):
            self.m.graph.shadowed.add((self.parent, node.id))
        # A use of __all__ outside a simple store could mutate or replace its contents.
        if self.parent == self.m.module and node.id == "__all__" and not isinstance(node.ctx, ast.Store):
            self.dynamic = node

    def visit_AugAssign(self, node):
        if self.parent == self.m.module and "__all__" in names(node.target):
            self.dynamic = node
        self.generic_visit(node)

    def exports(self):
        source = self.m.module
        if self.dynamic:
            self.m.unknown(source, "exports", "dynamic_exports", self.m.proof("__all__", span(self.dynamic)))
        elif self.explicit is not None:
            for item in self.explicit:
                self.m.binding("exports", source, None, item.value, item.value, span(item))
        else:
            for name, location in self.public.items():
                self.m.binding("exports", source, None, name, name, location, inferred=True)


def extract(module, text):
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", SyntaxWarning)
            warnings.simplefilter("ignore", DeprecationWarning)
            tree = ast.parse(text)
    except SyntaxError as exc:
        raise ParseFailure("PARSE_ERROR", exc.lineno) from None
    visitor = Visitor(module, tree)
    visitor.visit(tree)
    visitor.exports()
    if module.path.lower().endswith(".py"):
        from backend_syntax import extract as extract_backend
        extract_backend(module, tree, visitor.definitions)
        from database_syntax import extract as extract_database
        extract_database(module, tree, visitor.definitions)
        from events_syntax import extract as extract_events
        extract_events(module, tree, visitor.definitions)
        if module.graph.deep:
            from control import python_facts
            python_facts(module, visitor.definitions)
