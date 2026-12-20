"""Structural syntax facts captured from the inventory's exact source buffer."""
from collections import Counter
import json
from pathlib import Path
import re

from snapshot_store import canonical, digest
from module_paths import parse_config


class ParseFailure(Exception):
    def __init__(self, code, line=None):
        self.code = code
        self.line = line


def specifier(text):
    # Avoid persisting URL credentials, query strings or arbitrary source literals.
    if not text or len(text) > 512 or not re.fullmatch(r"(?:node:)?[\w./@~$+#-]+", text):
        return None
    return text


class Module:
    def __init__(self, graph, entry, lines):
        self.graph = graph
        self.path = entry["path"]
        self.hash = entry["hash"]
        self.lines = lines
        self.ids = Counter()
        self.module = self.declare(None, "module", self.path, (1, lines))

    def proof(self, symbol, span, *, role=None):
        start, end = span
        start = min(max(start, 1), self.lines)
        end = min(max(start, end), self.lines)
        record = dict(path=self.path, hash=self.hash, symbol=symbol, lines=[start, end])
        if role:
            record["role"] = role
        key = "E-" + digest(record)
        self.graph.proofs[key] = dict(id=key, **record)
        return [key]

    def call(self, source, name, member, span):
        label = (name + "." + member if member else name) if name else self.path
        proof = self.proof(label, span, role="call")
        if name:
            self.graph.calls.append((source, name, member, proof))
        else:
            self.unknown(source, "calls", "dynamic_call", proof)

    def declare(self, parent, kind, name, span):
        # The parent ID distinguishes bindings in separate lexical scopes.
        base = digest([self.path, parent, kind, name])
        self.ids[base] += 1
        node_id = f"N-{base}-{self.ids[base]}"
        proof = self.proof(name, span)
        self.graph.nodes.append(dict(id=node_id, kind=kind, name=name, module=self.path, evidence=proof))
        if parent:
            self.graph.edges.append(dict(source=parent, target=node_id, kind="declares",
                                         status="EXTRACTED", method="syntax", evidence=proof))
        return node_id

    def unknown(self, source, kind, reason, proof):
        self.graph.unresolved.append(dict(source=source, kind=kind, status="UNKNOWN",
                                          reason=reason, evidence=proof))

    def binding(self, group, source, module, name, alias, span, *, type_only=False, inferred=False,
                module_import=False):
        proof = self.proof(alias or name or self.path, span)
        if module is not None and specifier(module) is None:
            self.unknown(source, group, "non_static_or_redacted", proof)
            return
        record = dict(source=source, module=module, name=name, alias=alias,
                      type_only=type_only, evidence=proof, status="INFERRED" if inferred else "EXTRACTED")
        if inferred:
            record["reason"] = "public_namespace_candidate"
        if module_import:
            record["module_import"] = module_import
        getattr(self.graph, group).append(record)


class Structure:
    FACTS = ("nodes", "edges", "imports", "exports", "unresolved", "calls", "frontend", "backend", "database", "events")

    def __init__(self, *, deep=False):
        self.nodes, self.edges, self.imports, self.exports, self.unresolved = [], [], [], [], []
        self.proofs = {}
        self.unsupported = Counter()
        self.errors = []
        self.parsed = 0
        self.parsers = {}
        self.configs = {}
        self.calls = []
        self.frontend = []
        self.backend = []
        self.database = []
        self.events = []
        self.jsx_owners = set()
        self.shadowed = set()
        self.syntax = {}
        self.cache = {}
        self.reused = 0
        # This built-in Python capability stays constant even when the first
        # .py file appears or the last one disappears between two snapshots.
        self.versions = {"extractor": "syntax-3", "evidence": "lines-2", "python": "ast",
                         "calls": "direct-1", "backend": "fastapi-1", "database": "python-data-1",
                         "events": "python-events-1"}
        self.deep = deep
        if deep:
            self.versions["control"] = "control-1"
            self.control = []
            self.FACTS = self.FACTS + ("control",)

    def profile(self, base, files):
        configs = {f["path"]: f["hash"] for f in files if Path(f["path"]).name == "tsconfig.json"}
        return dict(base, depth="deep" if self.deep else "structural", parser=dict(self.versions),
                    resolver=dict(version="local-1", configs=digest(configs)))

    def prepare(self, files):
        # Verify installed grammar versions even if no TS syntax needs extracting.
        for ext in sorted({Path(f["path"]).suffix.lower() for f in files}):
            if ext in (".ts", ".mts", ".cts", ".tsx"):
                from typescript_structure import parser_for
                parser_for(self, ".tsx" if ext == ".tsx" else ".ts")

    def inspect(self, entry, text):
        ext = Path(entry["path"]).suffix.lower()
        config = Path(entry["path"]).name == "tsconfig.json"
        if ext not in (".py", ".pyi", ".ts", ".mts", ".cts", ".tsx"):
            self.unsupported[entry["language"]] += 1
            if not config:
                return
        # Normalize newlines only after the scanner computed the byte hash.
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        line_count = max(1, text.count("\n") + int(not text.endswith("\n")))
        if config:
            path = entry["path"]
            proof = dict(path=path, hash=entry["hash"], symbol="compilerOptions", lines=[1, line_count])
            key = "E-" + digest(proof)
            self.proofs[key] = dict(id=key, **proof)
            self.configs[path.rpartition("/")[0]] = parse_config(text), [key]
            return
        path = entry["path"]
        cached = self.cache.pop(path, None)
        if cached and cached[0] == entry["hash"]:
            self.syntax[path] = cached[1]
            self.merge(json.loads(cached[1]))
            self.reused += 1
            return

        # Extract into an isolated module. Freeze its syntax before the resolver
        # mutates bindings or adds graph links and resolution diagnostics.
        local = Structure(deep=self.deep)
        local.parsers, local.versions = self.parsers, self.versions
        try:
            if ext in (".py", ".pyi"):
                from python_structure import extract
                extract(Module(local, entry, line_count), text)
            else:
                from typescript_structure import extract
                extract(Module(local, entry, line_count), text, ".tsx" if ext == ".tsx" else ".ts")
        except ParseFailure as exc:
            self.errors.append(dict(path=entry["path"], code=exc.code, line=exc.line))
        except (RecursionError, OverflowError):
            self.errors.append(dict(path=entry["path"], code="PARSER_LIMIT", line=None))
        else:
            facts = {k: getattr(local, k) for k in self.FACTS}
            facts.update(proofs=local.proofs, shadowed=sorted(local.shadowed))
            self.syntax[path] = canonical(facts)
            self.merge(facts)

    def merge(self, facts):
        for key in self.FACTS:
            if key == "frontend" and key not in facts and "frontend" not in self.versions:
                continue  # Python-only caches predating frontend extraction.
            getattr(self, key).extend(facts[key])
        self.proofs.update(facts["proofs"])
        self.shadowed.update(tuple(item) for item in facts["shadowed"])
        self.parsed += 1

    def summary(self):
        return dict(parsed=self.parsed, unsupported=dict(sorted(self.unsupported.items())),
                    errors=sorted(self.errors, key=lambda item: item["path"]))

    def finish(self):
        if self.errors:
            raise ValueError("Cannot publish incomplete syntax")
        from resolver import Resolver
        resolver = Resolver(self)
        cycles = resolver.resolve()
        from backend import resolve as resolve_backend
        from database import resolve as resolve_database
        from events import resolve as resolve_events
        result = {"backend": sorted(resolve_backend(resolver), key=canonical),
                  "database": sorted(resolve_database(resolver), key=canonical),
                  "events": sorted(resolve_events(resolver), key=canonical)}
        if self.deep:
            result["control"] = sorted(self.control, key=canonical)
        if "frontend" in self.versions:
            from frontend import resolve
            result["frontend"] = sorted(resolve(resolver), key=canonical)
        return dict(result, nodes=sorted(self.nodes, key=lambda n: n["id"]), cycles=cycles,
                    edges=sorted(self.edges, key=lambda e: (e["source"], e["kind"], e["target"])),
                    evidence=[self.proofs[key] for key in sorted(self.proofs)],
                    imports=sorted(self.imports, key=canonical), exports=sorted(self.exports, key=canonical),
                    unresolved=sorted(self.unresolved, key=canonical))
