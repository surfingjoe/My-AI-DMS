# Registry presentation dependency

DMS pins [Tabulator 6.7.1](https://github.com/tabulator-tables/tabulator/releases/tag/6.7.1)
from the [tabulator-tables npm distribution](https://registry.npmjs.org/tabulator-tables/-/tabulator-tables-6.7.1.tgz).
The package is MIT licensed. Copyright 2015–2026 Oli Folkerd.
The unmodified [license](../src/dms/static/tabulator/LICENSE) accompanies the
distributed JavaScript and CSS. The full browser build supplies the table,
sorting, local pagination, responsive layout and column resizing modules.
It requires no additional runtime packages. DMS uses no external fonts,
icons, telemetry endpoints, external requests or CDN fallback.

## Pinned distribution

The npm archive integrity value is
`sha512-6CMy17XdemQaIdg1BOqD5K6nzF2xoD47eRNiBYJBK+QrLWji7sgukyPjKXYrjRdWLwbGENdUsiAYJrNS3XeUfw==`.
Archive SHA-256 is `e962fb9df2d3e77fe515e583081088b3d1e8e16b89cd1d23e2301052e4df96d8`.

| File in package | File under src/dms/static/tabulator | SHA-256 |
|---|---|---|
| dist/js/tabulator.min.js | tabulator.min.js | `4e218e8d309e9b704089e7808f5484f5257ea645ba4e4808c0ae13969500d55c` |
| dist/css/tabulator.min.css | tabulator.min.css | `ff598d8e961398e09a8e52ab21740e5ed952c84feebbdacec8f8a362dd3f73db` |
| LICENSE | LICENSE | `191a2ee554684e1064c897b432f0e1bc6dfa714ca045d3f6ea2cf692cbd398b7` |

The server permits those exact three URLs under /tabulator/, plus the local
/registry.js and /registry.css adapters. Keep the entire static directory
when packaging. Development source maps and alternate themes are unnecessary
for operation and are omitted. Opening developer tools may request a local
source map that is unavailable.

## Upgrade procedure

1. Review the proposed stable release, changelog, licensing, browser compatibility
   and dependency inventory. Inspect the version-specific npm metadata and record
   the tarball URL and integrity value. Do not resolve a floating version at runtime.
2. Download in an isolated development directory. For the pinned version use
   the commands below. Compare the SHA-512 result with the recorded npm integrity
   before extracting the selected files. Review changes before copying them.
3. Replace the three files together. Update this record and the pinned HTTP
   integrity test in tests/http_suite.py. Review any new resource requirements
   and ensure the same-origin content security policy still works.
4. Repeat the fixture browser, HTTP, API and core suites. Inspect desktop and
   mobile screenshots, sort and resize interactions, filtered counts, keyboard
   behavior, Trash workflow and all browser requests. Keep deployment separate
   from the dependency update.

```sh
curl --fail --location --proto '=https' -o tabulator.tgz \
  https://registry.npmjs.org/tabulator-tables/-/tabulator-tables-6.7.1.tgz
openssl dgst -sha512 -binary tabulator.tgz | openssl base64 -A
sha256sum tabulator.tgz
# Only after checking both digests
tar -xzf tabulator.tgz package/LICENSE package/dist/js/tabulator.min.js package/dist/css/tabulator.min.css
sha256sum package/LICENSE package/dist/js/tabulator.min.js package/dist/css/tabulator.min.css
```

## Browser verification

The optional test runner needs Node.js, playwright-core and a compatible
Chromium executable on a development host. The DMS service and the browser
client do not depend on the test runner. Set NODE_PATH if needed to resolve
playwright-core and CHROMIUM_PATH to the browser executable. Use a local font
available to the browser. From the checkout root with loopback access run

```sh
mkdir -p data evidence
export RUN=$(mktemp -d evidence/registry.XXXXXXXX)
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 tests/registry_browser.py > "$RUN/browser.log" 2>&1
```

The launcher builds disposable empty and populated libraries, starts local
servers on random ports, runs the browser, saves PNGs under RUN and tears
down the servers and data. It does not accept a library path. The populated
case begins with 103 active registrations and 12 retained registrations.
