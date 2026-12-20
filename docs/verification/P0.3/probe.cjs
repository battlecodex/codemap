// Companion to probe.py. Parse in-memory, without loading target modules.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const [pkg, folder, bad] = process.argv.slice(2);
const ts = require(pkg);
const invalid = JSON.parse(bad);
for (const [name, kind] of [['client.ts', ts.ScriptKind.TS], ['Board.tsx', ts.ScriptKind.TSX]]) {
  const file = path.join(folder, name);
  const text = fs.readFileSync(file, 'utf8');
  const source = ts.createSourceFile(file, text, ts.ScriptTarget.Latest, true, kind);
  const seen = new Set();
  function visit(node) {
    seen.add(node.kind);
    ts.forEachChild(node, visit);
  }
  visit(source);
  assert(seen.has(ts.SyntaxKind.ArrowFunction));
  if (kind === ts.ScriptKind.TSX) {
    for (const k of ['ImportDeclaration', 'JsxElement', 'CallExpression']) {
      assert(seen.has(ts.SyntaxKind[k]));
    }
  }
  const check = input => ts.transpileModule(input, {
    fileName: file, reportDiagnostics: true, compilerOptions: {jsx: ts.JsxEmit.Preserve}
  }).diagnostics.filter(d => d.category === ts.DiagnosticCategory.Error);
  assert.equal(check(text).length, 0);
  assert(check(invalid[name]).length > 0);
  if (kind === ts.ScriptKind.TSX) {
    const generic = fs.readFileSync(path.join(folder, 'client.ts'), 'utf8');
    const codes = check(generic).map(d => d.code);
    assert(codes.includes(17008));
    console.log('OBS TypeScript TSX generic arrow diagnostics', codes.join(','));
  }
}
console.log('PASS Node', process.version, 'TypeScript', ts.version, 'TS/TSX valid and invalid');
