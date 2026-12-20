# Codemap

**Created by [@BattleCodex](https://github.com/BattleCodex)** · Local Python CLI and coding agent skill · Pre-release

Trace a feature across files, save the architecture you found, and see what changed the next time you look. Each successful `read`, `deep` or `update` creates a numbered snapshot. Reopen an older snapshot to check a claim against its file paths, line ranges and content hashes.

[Release candidate notes](RELEASE-CANDIDATE.md) · [Quickstart](#quickstart) · [Panduan Indonesia](docs/quickstart.md) · [Host support](#host-support) · [Data and recovery](#data-and-recovery) · [Report a bug](#report-a-bug)

## Quickstart

Use **Python 3.12 with SQLite**. From a trusted copy of this repository, run the following command. On Windows you can replace `python` with `py -3.12`.

```sh
python -I -B examples/quickstart.py
```

Open the printed `graph.html` link in a browser. In **S001**, checkout returns the original amount. In **S002**, checkout imports a pricing module and calls `discount()`. The viewer highlights the added dependency. The call is inferred from source.

The [example](examples/quickstart.py) creates its own small Python project and data store in a new temporary folder. It leaves both there for inspection. No account, network, agent installation or third-party parser is needed. To clean up, close the viewer and delete only the printed `read-codebase-demo-…` folder.

## Follow a ticket across three snapshots

A TSX board requests tickets from a Python service. **S001** keeps the visibility rule inside the handler. **S002** moves it into `policy.py`. **S003** adds an audit publisher and a possible consumer. The graph shows the new call at `service/routes.py` line 12. The [flow report](docs/verification/P9.2/flow.md) explains why HTTP routing and delivery remain unverified.

[![S001 to S003 dependency map showing the new policy and audit modules and the call to emit_audit](docs/verification/P9.2/tickets.png)](docs/verification/P9.2/RESULTS.md)

[Architecture diagrams](docs/verification/P4.1/example/S003.md) · [A → B](docs/verification/P9.2/S001-S002.md) · [B → C](docs/verification/P9.2/S002-S003.md) · [A → C](docs/verification/P9.2/S001-S003.md) · [Replay and benchmark](docs/verification/P9.2/RESULTS.md)

To explore the comparison offline, open [graph.html](docs/verification/P4.3/example/graph.html) from a local checkout. Select `routes.py` and expand `service/events.py` under **Depends on**. To generate all three comparisons, install the pinned parsers below and run `python -I -B examples/tickets.py` from the repository root. The script creates a new `P92-tickets-…` folder for the synthetic project and its history.

## Read your own project

Keep the checkout, Python environment and data directory outside the project under analysis. Replace the quoted placeholders with absolute local paths. Use the same paths across sessions.

For **TypeScript or TSX**, install the [pinned parsers](skills/read-codebase/scripts/requirements-structural.txt) in a dedicated Python 3.12 virtual environment first. Use its interpreter for every command.

```sh
python -I -B -m pip install --only-binary=:all: -r skills/read-codebase/scripts/requirements-structural.txt
```

Preview the project, then save a structural graph and reports.

```sh
python -I -B skills/read-codebase/scripts/read_codebase.py --root "<project>" --output "<data>" --request "/read-codebase quick" --format markdown
python -I -B skills/read-codebase/scripts/read_codebase.py --root "<project>" --output "<data>" --request "/read-codebase read" --profile structural --save-reports --format markdown
```

After a change, update the graph and check the snapshot IDs. Use the IDs from your own history in the last command.

```sh
python -I -B skills/read-codebase/scripts/read_codebase.py --root "<project>" --output "<data>" --request "/read-codebase update" --format markdown
python -I -B skills/read-codebase/scripts/read_codebase.py --root "<project>" --output "<data>" --request "/read-codebase history" --format markdown
python -I -B skills/read-codebase/scripts/read_codebase.py --root "<project>" --output "<data>" --request "/read-codebase diff S001 S002" --save-viewer --format markdown
```

| Goal | Request | Behavior |
|---|---|---|
| Get oriented | `quick` | Samples the tree without saving a version |
| Inventory files | `read` | Saves an inventory by default. Add the separate CLI flag `--profile structural` for a graph |
| Trace branches and returns | `deep` | Saves a deeper static analysis. Omit `--profile` |
| Refresh | `update` | Inherits the active profile. Even an unchanged update gets a new ID |
| Inspect history | `show S001`, `diff S001 S002` | Uses saved versions without rescanning source |
| Follow a feature | `flow "Board" --at S002` | Traces supported paths and reports missing links |
| Check evidence | `verify --at S002` | Checks saved evidence against the current project |

The CLI accepts requests prefixed with `/read-codebase` or `$read-codebase`. For dynamic requests pass UTF-8 on stdin with `--request -` and close the stream. Keep user text out of shell commands. See [graph queries](skills/read-codebase/references/graph.md), [flows and impact](skills/read-codebase/references/layers.md) and [offline diagrams](skills/read-codebase/references/evidence.md).

## Host support

The CLI also works on its own. All six packages passed [installation tests in temporary profiles](docs/verification/P8.2/RESULTS.md). These are the [client checks](docs/verification/P8.3/RESULTS.md). The Windows tests used local scripted model responses.

| Package ID | Intended invocation | What was verified |
|---|---|---|
| `claude-code` | `/read-codebase update` | Slash expansion and Bash tool with scripted model responses |
| `codex` | `$read-codebase update` | App Server loaded the project skill and ran the approved case |
| `antigravity` | `/read-codebase update` | Print mode expanded the command and ran the case through `run_command` |
| `kiro` | `/read-codebase update` | Helper passed. Client verification deferred. Windows profile setup failed and Linux chat required sign-in |
| `opencode` | `/read-codebase update` | Command listed in ACP. Skill and shell tools tested with scripted responses |
| `hermes` | `/read-codebase update` | Hermes Agent one-shot chat and terminal tool via its Python CLI module |

The [core comparison](docs/verification/P8.4/RESULTS.md) matched on Windows 11 and Linux x86_64 in Docker. macOS execution is pending. Model answer quality has not been evaluated across these hosts.

### Install one adapter

Build from the same trusted checkout you use for installation. Choose a **new** output directory for each build. The example uses Codex in an existing, empty test profile. Substitute an absolute profile path and the package ID you need.

```sh
python -I -B adapters/build_packages.py --output "<packages>"
python -I -B adapters/install.py install --host codex --home "<profile>" --dist "<packages>"
```

Review the preview. To apply it, repeat the second command with `--apply`. Use `upgrade` for a changed build or `uninstall` to remove a managed package. Both preview by default. The installer stops on conflicts. It leaves snapshot data in place. ZIPs exclude Python and parser wheels. The adapters do not register `/read` or `/update`. See [host paths and conflict handling](docs/host-adapters.md).

## Data and recovery

`--output` takes priority over `READ_CODEBASE_HOME`. Without either, the CLI uses the following defaults.

| OS | Data directory |
|---|---|
| Windows | `%LOCALAPPDATA%\read-codebase`, falling back to `%USERPROFILE%\AppData\Local\read-codebase` |
| macOS | `~/Library/Application Support/read-codebase` |
| Linux | `$XDG_DATA_HOME/read-codebase` or `~/.local/share/read-codebase` |

Each project gets its own `<data>/<project-id>/` directory. It contains `index.sqlite`, optional `reports/<snapshot>/INDEX.md` and `report.json`, comparison viewers in `reports/S001-S002/graph.html` and optional `exports/<snapshot>/graph.json`. Treat the whole folder as private. Filenames, symbols and relationships can reveal sensitive information. The local scanner does not run project code. An AI host may send tool output to its provider.

**After an interruption**, check the current state before repeating a write. A report export can fail after the snapshot commits.

```sh
python -I -B skills/read-codebase/scripts/read_codebase.py --root "<project>" --output "<data>" --request "/read-codebase status"
```

For `BUSY`, wait for the writer. For `RECOVERY_REQUIRED`, stop other writers and explicitly request SQLite rollback and integrity checks with the original paths.

```sh
python -I -B skills/read-codebase/scripts/read_codebase.py --root "<project>" --output "<data>" --recover
```

Recovery creates no snapshot. For `INDEX_CORRUPT`, preserve the files and restore a known good backup or start a new store elsewhere. Never delete individual journals or edit the database by hand. See [recovery details](skills/read-codebase/references/history.md).

**Delete a project's local history** only when intended. Read `data.project` from the status JSON and confirm the exact directory under the selected data root. Stop all readers and writers. Back up the complete project directory if needed. In a file manager, remove only that project's folder, including its reports and exports. This removes every local version for that project across branches. Leave the source tree, shared data root and other projects intact. Copies stored elsewhere must be managed separately.

## Limits and FAQ

**Which code can it understand?** Structural analysis covers Python, TypeScript and TSX. Inventory can include other file types. The default file limit is 1 MiB. Ignore rules, unsupported syntax and inaccessible files can reduce coverage. A route match or inferred call does not establish that code executed.

**Why is my graph empty?** A bare `read` saves an inventory. Use a structural read or `deep`. Check parser availability and diagnostics. Exit codes are `0` for success, `2` for a partial result and `1` for an error.

**Can another agent continue my work?** Use the same local project root and data directory. Check `history`, then `index --at S002` for the selected version. Moving a checkout can change its project ID. Snapshots store analysis and evidence. Keep source backups or version control for restoring code.

**Will updates be fast on a large repository?** Cache reuse can reduce parsing. Scanning and graph resolution still take time. On a [synthetic 10,000-file benchmark](docs/verification/P7.3/RESULTS.md), a one-file update took a median 47.6 seconds versus 56.0 seconds for the initial read.

## Report a bug

Use the [bug report template](.github/ISSUE_TEMPLATE/bug_report.md) with a tiny invented example, your OS, Python and host versions, command shape, exit code and expected versus observed behavior. Keep private code, paths, prompts, raw logs, databases, screenshots, graphs and credentials out of public issues.

[Roadmap](ROADMAP.md) · [Proposed features](docs/feature-roadmap.md) · [Technical contract](docs/contracts.md) · [Skill instructions](skills/read-codebase/SKILL.md)

## License and compatibility

[MIT License](LICENSE) · Copyright (c) 2026 [BattleCodex](https://github.com/BattleCodex).

Each ZIP includes the project license and [third-party notices](THIRD_PARTY_NOTICES.txt) for external components. The [dependency inventory](docs/dependencies.md) explains what ships.

[Changelog](CHANGELOG.md) · [Schema versions, backup and rollback](docs/versioning.md) · [Package audit](docs/verification/P9.3/RESULTS.md) · [Release checks](docs/verification/P9.4/RESULTS.md)
