# Third-party notices

OpenWebQuality is licensed under the MIT License (see `LICENSE`). It composes third-party open source packages. This notice summarizes the declared dependencies and the license audit performed on 2026-12-18. It does not replace the license texts shipped with each package.

## Python runtime dependencies

| Package | Version audited | License |
| --- | --- | --- |
| httpx | 0.29.0 | BSD-3-Clause |
| beautifulsoup4 | 4.15.0 | MIT |

Transitive Python runtime packages observed in a clean install: httpcore (BSD-3-Clause), h11 (MIT), anyio (MIT), certifi (MPL-2.0), idna (BSD-3-Clause), soupsieve (MIT), typing_extensions (PSF-2.0).

## Python development dependencies (optional)

| Package | Version audited | License |
| --- | --- | --- |
| pytest | 8.4.2 | MIT |
| ruff | 0.14.14 | MIT |
| setuptools (build) | 84.2.1 | MIT |

Transitive development packages observed: pluggy (MIT), iniconfig (MIT), packaging (Apache-2.0 OR BSD-2-Clause), Pygments (BSD-2-Clause), colorama (BSD).

## Optional Node.js tools (development helpers)

| Package | Version audited | License |
| --- | --- | --- |
| playwright | 1.62.1 | Apache-2.0 |
| lighthouse | 13.9.0 | Apache-2.0 |
| axe-core | 4.14.1 | MPL-2.0 |

Installed Node tree audit: 66 packages. License counts: MIT 42, Apache-2.0 12, BSD-3-Clause 4, ISC 4, MPL-2.0 1, BSD-2-Clause 1, BlueOak-1.0.0 1, (MIT OR CC0-1.0) 1. No GPL, AGPL, LGPL, SSPL, EUPL, OSL or CDDL packages were found in the installed Node tree.

## License notes

- MIT, BSD-2-Clause, BSD-3-Clause, Apache-2.0, ISC, BlueOak-1.0.0, PSF-2.0 and CC0-1.0 are permissive licenses. Keep copyright and license notices when redistributing.
- MPL-2.0 (`certifi`, `axe-core`) is a file-level copyleft license. The packages are used unmodified. If you modify their files, publish those modified files under MPL-2.0 and keep the notices.
- Apache-2.0 packages (`playwright`, `lighthouse` and transitive packages) require keeping the license and NOTICE files when redistributed.
- Versions reflect the local audit environment on 2026-12-18. Dependency constraints may resolve newer compatible versions; re-run a license audit before a release.
- PyYAML 6.0.5 (MIT) was installed only in a local environment to validate YAML files. It is not a declared project dependency.

## Full license texts

Each installed package keeps its license file under `.venv/` or `node_modules/`. Refer to the upstream repositories for full license texts and notices.
