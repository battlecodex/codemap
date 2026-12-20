# Changelog

[read-codebase](README.md) by [@BattleCodex](https://github.com/BattleCodex) · [Compatibility and rollback](docs/versioning.md)

## Unreleased

The [release candidate notes](RELEASE-CANDIDATE.md) cover the first local candidate and its support limits. No public tag has been assigned. Phase numbers refer to the [development roadmap](ROADMAP.md).

### Added

- [MIT License](LICENSE) for the original project, copyright 2026 BattleCodex. All six host packages include the license and [third-party notices](THIRD_PARTY_NOTICES.txt).
- A local Python CLI with previews, inventory, structural and deep scans, plus adapters for Claude Code, Codex, Antigravity, Kiro, OpenCode and Hermes Agent.
- Numbered SQLite snapshots, incremental updates, historical queries, direct comparisons, checksummed evidence and recovery after an interrupted write.
- Python, TypeScript and TSX dependency analysis, architecture diagrams, a self-contained offline viewer, graph export, static flows and impact analysis.
- A [two-version quickstart](docs/quickstart.md), [three-version ticket walkthrough](docs/verification/P9.2/RESULTS.md) and [repeatable performance measurements](docs/verification/P7.3/RESULTS.md).
- Dependency inventory and a rollback rehearsal using separate copies of a synthetic project index.

### Compatibility

- CLI JSON, SQLite identity, snapshot headers, graph export, package manifest and installer receipts remain at version 1. No data migration is required for this packaging change.
- Rebuild archives from the same trusted checkout used by the installer. An existing managed install with different bytes requires an explicit `upgrade`. Keep a copy of its original checkout and matching packages.

### Known limits

- [Host checks](docs/verification/P8.3/RESULTS.md) passed six operations each in five Windows clients with scripted responses. Kiro chat still needs an authenticated test profile. [macOS](docs/verification/P8.4/RESULTS.md) is pending. [Local release checks](docs/verification/P9.4/RESULTS.md) passed on Windows and Linux. GitHub Actions has not run.
- Static links do not prove execution or delivery. Cache reuse does not guarantee faster updates. Snapshots cannot restore application source files.
