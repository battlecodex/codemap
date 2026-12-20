"""Link static bindings to unique local declarations. Never execute target code."""
from collections import defaultdict
import posixpath

from module_paths import Unresolved, python_files, python_stem, ts_files, ts_stems, unique


def resolve_reference(resolver, source, expression, evidence, *, assignments=()):
    """Respect lexical shadowing and use the already resolved local import graph."""
    if not expression:
        return None
    scope = source
    parts = expression.split(".")
    for index, name in enumerate(parts):
        while scope:
            key = scope, name
            local = resolver.locals.get(key, [])
            # A declared variable is also an AST Store. Only accept explicitly
            # recognized single assignments in the caller's allowlist.
            if key in resolver.graph.shadowed and not (len(local) == 1 and local[0] in assignments):
                return None
            imported = resolver.imported.get(key, [])
            if local or imported:
                break
            if index:
                return None
            scope = resolver.parents.get(scope)
        if not scope or len(local) + len(imported) != 1:
            return None
        if imported:
            target = imported[0].get("target")
            if not target:
                return None
            evidence.update(resolver.links[scope, "imports", target])
        else:
            target = local[0]
        if index + 1 < len(parts) and resolver.nodes[target]["kind"] != "module":
            return None
        scope = target
    return scope


def cycle_groups(adjacency):
    """Strongly connected components of direct module links, without recursive DFS."""
    reverse = defaultdict(set)
    for source, targets in adjacency.items():
        for target in targets:
            reverse[target].add(source)
    order = []
    seen = set()
    for start in adjacency:
        stack = [(start, False)]
        while stack:
            node, complete = stack.pop()
            if complete:
                order.append(node)
            elif node not in seen:
                seen.add(node)
                stack.append((node, True))
                stack.extend((n, False) for n in adjacency.get(node, ()) if n not in seen)
    groups = []
    while order:
        start = order.pop()
        if start not in seen:
            continue
        component = []
        pending = [start]
        while pending:
            node = pending.pop()
            if node in seen:
                seen.remove(node)
                component.append(node)
                pending.extend(reverse[node])
        if len(component) > 1 or start in adjacency.get(start, ()):
            groups.append(sorted(component))
    return sorted(groups)


class Resolver:
    def __init__(self, graph):
        self.graph = graph
        self.nodes = {n["id"]: n for n in graph.nodes}
        self.modules = {n["module"]: n["id"] for n in graph.nodes if n["kind"] == "module"}
        self.declared = defaultdict(list)
        self.parents = {}
        self.locals = defaultdict(list)
        self.imported = defaultdict(list)
        self.exported = defaultdict(list)
        self.dependencies = defaultdict(set)
        self.links = defaultdict(set)
        self.type_only = {p for b in graph.imports + graph.exports if b["type_only"] for p in b["evidence"]}
        for edge in graph.edges:
            node = self.nodes[edge["target"]]
            self.parents[node["id"]] = edge["source"]
            self.locals[edge["source"], node["name"].rsplit(".", 1)[-1]].append(node["id"])
            self.declared[edge["source"], node["name"]].append(node["id"])
        for item in graph.imports:
            self.imported[item["source"], item["alias"]].append(item)
        for item in graph.exports:
            self.exported[item["source"], item["alias"]].append(item)

    def python_module(self, path, item):
        spec, name = item["module"], item["name"]
        stem = python_stem(path, spec)
        options = list(python_files(stem, self.modules))
        if not item.get("module_import") and name != "*":
            # A namespace package can have a child module without an __init__.py.
            child = list(python_files(posixpath.join(stem, name), self.modules))
            if child and not options:
                return unique(child, "module"), True
            if child and len(options) == 1:
                parent = options[0]
                init = self.nodes[parent]["module"]
                if posixpath.basename(init) in ("__init__.py", "__init__.pyi"):
                    key = parent, name
                    imports = self.imported[key]
                    if self.declared[key] or len(imports) > 1:
                        raise Unresolved("ambiguous_symbol")
                    if imports and imports[0] is not item:
                        # The package explicitly forwards its own child. Follow that
                        # binding so the initializer is included in the evidence.
                        forwarded = imports[0]
                        if (forwarded["name"] == name and not forwarded.get("module_import")
                                and python_stem(init, forwarded["module"]) == stem):
                            return parent, False
                        raise Unresolved("ambiguous_symbol")
                    return unique(child, "module"), True
        if not options and not spec.startswith("."):
            raise Unresolved("external_or_missing")
        return unique(options, "module"), item.get("module_import", False)

    def follow(self, item, trail, proof):
        self.remaining -= 1
        if self.remaining < 0 or len(trail) >= 64:
            raise Unresolved("resolution_limit")
        proof.update(item["evidence"])
        path = self.nodes[item["source"]]["module"]
        spec, name = item["module"], item["name"]
        python = path.lower().endswith((".py", ".pyi"))
        if python:
            module, whole = self.python_module(path, item)
        else:
            stems = ts_stems(path, spec, self.graph.configs, proof)
            module = unique((m for stem in stems for m in ts_files(stem, self.modules)), "module")
            whole = name is None or name == "*"
        item["module_id"] = module
        self.dependencies[self.modules[path]].add(module)
        if whole:
            proof.update(self.nodes[module]["evidence"])
            return module
        if name == "*":
            raise Unresolved("wildcard_import")
        return self.symbol(module, name, python, trail, proof)

    def symbol(self, module, name, local, trail, proof):
        key = module, name
        step = module, name, local
        if step in trail:
            raise Unresolved("reexport_cycle")
        trail = trail | {step}
        if local:
            declarations = self.declared[key]
            imports = self.imported[key]
            if len(declarations) + len(imports) > 1:
                raise Unresolved("ambiguous_symbol")
            if declarations:
                proof.update(self.nodes[declarations[0]]["evidence"])
                return declarations[0]
            if imports:
                binding = imports[0]
                if binding.get("module_import") == "root":
                    # 'import pkg.child' binds pkg in this scope.
                    proof.update(binding["evidence"])
                    package = unique(python_files(name, self.modules), "module")
                    proof.update(self.nodes[package]["evidence"])
                    return package
                return self.follow(binding, trail, proof)
            raise Unresolved("missing_symbol")

        # TS only exposes public bindings. A named export shadows star exports.
        explicit = self.exported[key]
        if len(explicit) > 1:
            raise Unresolved("ambiguous_symbol")
        if explicit:
            binding = explicit[0]
            proof.update(binding["evidence"])
            if binding["module"] is not None:
                return self.follow(binding, trail, proof)
            if binding["name"] is None:
                raise Unresolved("anonymous_export")
            return self.symbol(module, binding["name"], True, trail, proof)
        if name == "default":
            raise Unresolved("missing_symbol")

        candidates = []
        for star in self.exported[module, "*"]:
            branch = set()
            try:
                remote = self.follow(star, trail, branch)
                target = self.symbol(remote, name, False, trail, branch)
            except Unresolved as exc:
                if exc.args[0] == "missing_symbol":
                    continue
                proof.update(branch)
                raise
            proof.update(branch)
            candidates.append(target)
        return unique(candidates, "symbol")

    def callee(self, source, name, member, proof):
        scope = source
        while scope:
            key = scope, name
            if key in self.graph.shadowed:
                raise Unresolved("shadowed_call")
            local = self.locals[key]
            imported = self.imported[key]
            if len(local) + len(imported) > 1:
                raise Unresolved("ambiguous_call")
            if local:
                target = local[0]
                break
            if imported:
                binding = imported[0]
                proof.update(binding["evidence"])
                if binding["type_only"] or "target" not in binding or binding.get("module_import") == "root":
                    raise Unresolved("unresolved_call")
                target = binding["target"]
                proof.update(self.links[scope, "imports", target])
                break
            scope = self.parents.get(scope)
            # Methods are not bare lexical names inside other methods.
            while scope and self.nodes[scope]["kind"] == "class":
                scope = self.parents.get(scope)
        else:
            raise Unresolved("unresolved_call")
        if member:
            if self.nodes[target]["kind"] != "module":
                raise Unresolved("dynamic_call")
            python = self.nodes[target]["module"].lower().endswith((".py", ".pyi"))
            self.remaining = 2048
            target = self.symbol(target, member, python, set(), proof)
        if self.type_only.intersection(proof) or self.nodes[target]["kind"] != "function":
            raise Unresolved("dynamic_call")
        proof.update(self.nodes[target]["evidence"])
        return target

    def resolve(self):
        for group, bindings in (("imports", self.graph.imports), ("exports", self.graph.exports)):
            for item in bindings:
                if item["module"] is None:
                    continue
                self.remaining = 2048
                proof = set()
                try:
                    target = self.follow(item, set(), proof)
                except Unresolved as exc:
                    item["unresolved_reason"] = exc.args[0]
                    self.graph.unresolved.append(dict(source=item["source"], kind=group,
                                                      status="UNKNOWN", reason=exc.args[0],
                                                      evidence=sorted(proof)))
                    continue
                item["target"] = target
                kind = "imports" if group == "imports" else "reexports"
                self.links[item["source"], kind, target].update(proof)
        for source, name, member, site in self.graph.calls:
            proof = set(site)
            try:
                target = self.callee(source, name, member, proof)
            except Unresolved as exc:
                self.graph.unresolved.append(dict(source=source, kind="calls", status="UNKNOWN",
                                                  reason=exc.args[0], evidence=sorted(proof)))
            else:
                self.links[source, "calls", target].update(proof)
        for (source, kind, target), evidence in self.links.items():
            self.graph.edges.append(dict(source=source, kind=kind, target=target, status="INFERRED",
                                         method="direct-1" if kind == "calls" else "local-1",
                                         reason="unique_static_binding",
                                         evidence=sorted(evidence)))
        return cycle_groups(self.dependencies)
