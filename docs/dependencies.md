# Dependencies and attribution

[Release notes](../CHANGELOG.md) · [External notices](../THIRD_PARTY_NOTICES.txt) · [Package audit](verification/P9.3/RESULTS.md)

**Scope.** The six host ZIPs contain the Python helper, viewer, instructions, host integration files and copies of the [MIT License](../LICENSE) and [third-party notices](../THIRD_PARTY_NOTICES.txt). The inventory below separates software the user installs from development tooling and stored examples. Package checks operate on local bytes. They cannot establish the authorship of every source line or the terms of a future binary distribution.

## Local runtime

| Component | Use and source | Treatment |
|---|---|---|
| CPython 3.12 and standard library | Python analysis via `ast`, CLI, SQLite binding, package builder and installer. [Python licensing and component notices](https://docs.python.org/3.12/license.html) | Interpreter supplied separately. PSF License Version 2 and Python's component terms apply to that distribution |
| SQLite | Embedded index via Python's `sqlite3`. [SQLite copyright](https://www.sqlite.org/copyright.html) | SQLite's authors dedicate its engine to the public domain. The ZIP contains no SQLite library or database |
| `tree-sitter==0.27.0` | Python binding for structural TS/TSX analysis. [Upstream license](https://github.com/tree-sitter/py-tree-sitter/blob/master/LICENSE) | MIT. Copyright (c) 2019 Max Brunsfeld, GitHub |
| `tree-sitter-typescript==0.23.2` | TypeScript and TSX grammars. [Upstream license](https://github.com/tree-sitter/tree-sitter-typescript/blob/master/LICENSE) | MIT. Copyright (c) 2017 Max Brunsfeld |

The [parser pins](../skills/read-codebase/scripts/requirements-structural.txt) are installed separately. The [parser](../skills/read-codebase/scripts/typescript_structure.py) imports them on demand. Neither distribution declares a mandatory additional dependency in the checked environment. Extras for tests, documentation and alternative installation modes are outside this configuration. The notice file reproduces the two installed license texts. The offline viewer uses the project's [HTML, CSS and JavaScript](../skills/read-codebase/assets) and does not require an external renderer.

## Development and verification only

| Use | Direct components | Distribution boundary |
|---|---|---|
| Metadata checks | [PyYAML](https://github.com/yaml/pyyaml/blob/main/LICENSE) 6.0.3 (MIT) and a locally supplied Skill Creator validator | The validator is an external tool. Its source and Python environment stay outside the packages |
| Parser experiments | [TypeScript](https://github.com/microsoft/TypeScript/blob/main/LICENSE.txt) 5.9.3 (Apache-2.0) and [tree-sitter-python](https://github.com/tree-sitter/tree-sitter-python/blob/master/LICENSE) 0.25.0 (MIT) | Historical checks in [P0.3](verification/P0.3/RESULTS.md). No compiler or Python grammar wheel in the runtime |
| Viewer and diagram checks | [Node.js](https://github.com/nodejs/node/blob/main/LICENSE) 24.15.0 and its component notices, [Playwright Core](https://github.com/microsoft/playwright/blob/main/LICENSE) 1.56.1 / 1.62.1 (Apache-2.0), [Mermaid](https://github.com/mermaid-js/mermaid/blob/develop/LICENSE) 11.16.1 / 13.0.0 (MIT), local Chrome | [Screenshots and diagram outputs](verification/P9.2/RESULTS.md) document synthetic inputs. No browser, npm packages, font bundle or renderer in the ZIPs |
| Portability and client checks | [Checkout](https://github.com/actions/checkout/blob/main/LICENSE) and [Setup Python](https://github.com/actions/setup-python/blob/main/LICENSE) actions (MIT), local containers, host clients and their tools | Workflow references and test scripts only. Client software, credentials, images and installed profiles stay separate |

The [interoperability experiment](verification/P2.4/RESULTS.md) has a separate [nine-distribution inventory with hashes](../research/interop/P2.4/requirements-probe.txt). It uses different parser versions in an isolated environment. Preserve the original producer metadata in the synthetic exports and keep the research dependencies out of the runtime. The research directory contains scripts, requirements and generated data. It does not contain the external implementation. Do not apply the project's license to third-party materials. Recheck the exact upstream license, notice and prior contribution terms before redistributing any upstream files.

## Review when changing the distribution

1. Check the source, license files, copyright holders, mandatory dependencies and hashes of the exact artifacts. Recheck transitive components if adding a library, vendored code, wheel, font, executable or container to the distribution.
2. Update the runtime pin, notices, package file list and [independent checks](verification/P9.3/check_packages.py) together. Review changes to viewer assets and dynamically loaded dependencies manually. The import check covers ordinary Python import statements.
3. Build into a new directory. Compare all six ZIPs with the trusted checkout and review the final source file list independently. A matching checksum establishes byte equality with that build. Use the [reviewed file list](verification/P9.4/source-files.txt) and [publication checks](verification/P9.4/RESULTS.md) before shipping.
