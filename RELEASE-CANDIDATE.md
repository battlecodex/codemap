# read-codebase · Release candidate notes

**Unreleased** · 20 December 2026 · [@BattleCodex](https://github.com/BattleCodex) · [MIT License](LICENSE)

The local CLI and six adapter packages are available for evaluation from a trusted source checkout. No public version or Git tag has been assigned. Real-client coverage, native macOS execution and hosted CI are still open.

## What changed in the architecture?

In the [ticket demo](docs/verification/P9.2/RESULTS.md), the first snapshot shows access checks inside a request handler. The second moves them into a policy module. The third adds an audit publisher and a possible worker. [Compare the first and third snapshots](docs/verification/P9.2/S001-S003.md), then [follow the request](docs/verification/P9.2/flow.md) to see where the evidence ends. The source shows the publish call. Confirming event delivery requires runtime evidence.

![The offline comparison highlights three new modules and the changed ticket handler](docs/verification/P9.2/tickets.png)

- **Map the code.** Inventory a project, then use the structural profile to find imports, callers and dependency paths in Python, TypeScript and TSX. Explore the graph in an offline viewer, Mermaid diagrams or Markdown tables.
- **Trace a feature.** Inspect supported UI, FastAPI, data access and event patterns. Use `deep` for additional branches and returns. Follow the file and line references behind a claim.
- **Revisit a change.** Each successful `read`, `update` or `deep` gets a snapshot ID, even when an update reuses the entire cache. Compare any two saved versions and check whether their evidence still matches the current source.

## Try it locally

With Python 3.12 and SQLite, run this from the checkout root. The demo creates a small synthetic project in a new temporary folder and leaves it there for inspection.

```sh
python -I -B examples/quickstart.py
```

Open the printed `graph.html` link. Select **Compare** to see the dependency on `discount()` added in S002. The [quickstart](README.md#quickstart) needs no parser installation. For the three-snapshot demo, install the [pinned TS/TSX parsers](skills/read-codebase/scripts/requirements-structural.txt) in a separate virtual environment and run `python -I -B examples/tickets.py`.

For your own code, follow [the CLI examples](README.md#read-your-own-project). A plain `read` saves an inventory. Add the separate CLI flag `--profile structural` for the graph. Keep the project root and external data directory consistent across sessions.

## Choose a client

Build and [install one adapter](README.md#install-one-adapter) from the same trusted checkout. The [package manifest](docs/verification/P9.3/manifest.json) lists filenames and SHA-256 digests. Each ZIP includes the project license and [third-party notices](THIRD_PARTY_NOTICES.txt). Supply Python and any parser wheels separately.

| Package ID | [Client evidence](docs/verification/P8.3/RESULTS.md) |
|---|---|
| `claude-code` | Slash expansion and Bash calls passed with scripted model responses. |
| `codex` | App Server loaded the project skill and executed the approved test command. |
| `antigravity` | Print mode expanded the command and called `run_command` with a local Gemini-compatible endpoint. |
| `kiro` | The package helper passed. Chat verification is deferred. CLI 3.13.0 failed to resolve the isolated Windows home. Both Linux engines required authentication. |
| `opencode` | Command registration and scripted skill and shell calls worked. Automatic slash expansion still needs verification. |
| `hermes` | One-shot chat loaded the skill and called the terminal through the installed Python CLI module. |

Five Windows clients each passed six operations with scripted model responses. Codex, Antigravity, OpenCode and Claude Code also shared a single snapshot history across processes.

Use `$read-codebase update` in Codex or `/read-codebase update` as the intended command elsewhere. The packages do not register standalone `/read` or `/update` aliases.

## Evidence and limits

[Local checks](docs/verification/P9.4/RESULTS.md) covered Windows 11 x64 and Linux x86_64 in Docker. Clean builds matched all six package checksums. Each platform passed 42 adapter operations, including a shared history. The regression suite recorded 296 passes and one skip on Windows, 294 passes and three skips on Linux. These checks do not measure model answer quality.

- **Coverage.** Dynamic calls, HTTP routing, permissions and broker delivery can remain unresolved. Review gaps and partial results before relying on a flow or impact estimate.
- **Performance.** On a [synthetic 10,000-file TypeScript project](docs/verification/P7.3/RESULTS.md), a one-file update took a median 47.6 seconds against 56.0 seconds for the first scan. Cache reuse still leaves scanning and graph resolution work.
- **Privacy.** Keep indexes, graphs and reports private. An AI client may forward tool output to its provider. Share only a minimal invented example in a [bug report](.github/ISSUE_TEMPLATE/bug_report.md).
- **Upgrades.** This candidate keeps the v1 storage format. Back up the entire project index before replacing a managed installation. Snapshots preserve analysis and evidence. Use source control or backups to restore code. See [recovery](README.md#data-and-recovery) and [rollback](docs/versioning.md).

[Changelog](CHANGELOG.md) · [Panduan Indonesia](docs/quickstart.md) · [Release review](docs/verification/P9.5/RESULTS.md)
