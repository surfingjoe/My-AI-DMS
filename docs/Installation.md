# Independent local installation

Tested with Ubuntu 26.04.1 x86_64, CPython 3.14.4 and SQLite 3.46.1. Reproduce those versions where possible. Python needs venv, sqlite3 and fcntl. SQLite must support STRICT tables. The DMS server uses the Python standard library. Browser dependencies ship with the checkout. No runtime package downloads, AI services or My-AI checkout are required.

Use a private ordinary account and a case-sensitive local filesystem supporting flock, hard links, atomic same-device rename, directory fsync and POSIX permissions. Keep the whole library on one filesystem. Use a trusted parent with sufficient space for history, Trash, temporary copies and backups.

From a fresh checkout run

```sh
umask 077
python3 -m venv .venv
export PYTHONPATH=src
.venv/bin/python -c 'import fcntl, sqlite3, sys, dms; print(sys.version, sqlite3.sqlite_version)'
root="$HOME/dms-evaluation"
mkdir -m 700 "$root" && .venv/bin/python -m dms --root "$root" init
.venv/bin/python -m dms --root "$root" verify
.venv/bin/python -m dms --root "$root" reconcile
```

Choose an unused root. Stop on errors. Expect zero verified documents, empty issues and no differences. To reopen, set root and PYTHONPATH from the checkout again and skip creation and init. Keep the complete src/dms/static tree with the Python files, including the tabulator subdirectory and license. See the [asset inventory and upgrade procedure](Tabulator.md). Start the optional foreground UI with `.venv/bin/python -m dms.web --root "$root" --port 8765`. With DMS_PUBLIC_ORIGIN unset, use the exact numeric loopback URL printed. For an authorized reverse proxy, follow the [browser interface contract](Integration-Interface.md#browser-interface). No service provisioning is included.

Stop all writers and the server before taking a permission-preserving independent copy of the entire root including hidden state and Trash. Test recovery in a separate private directory with verify, reconcile, history and sample exports before relying on a copy. SQLite alone cannot recover originals or deleted identities. See [security](Security.md) before use and [verification](Verification-Summary.md) for test prerequisites.

## Apache routing for v1

This configuration is a review example. Apply it only in a separately
approved deployment. Keep the existing trusted TLS virtual host, certificate
chain, firewall, client restrictions and UI password file. DMS requires
`DMS_PUBLIC_ORIGIN` set to the exact external HTTPS origin to serve the API.
Without it the API returns 503. The backend remains HTTP on private IPv4
loopback. Restrict local access to trusted processes. Provision credentials
using [the administrative CLI](Security.md#application-credentials).

Inside the HTTPS virtual host, adapt the backend port, user file and **both**
network rules below. The example permits only loopback clients. Use the
existing approved allowlist for the UI and the approved application network
for the API. Never use a blanket public grant. Keep the API exception after
the human rule. The entire lowercase `/api` namespace belongs to DMS,
including structured denials for unknown operations.

```apache
ProxyRequests Off
ProxyPreserveHost On
ProxyErrorOverride Off
ProxyPass "/" "http://127.0.0.1:8766/"
ProxyPassReverse "/" "http://127.0.0.1:8766/"

<Location "/">
    AuthType Basic
    AuthName "DMS"
    AuthUserFile "/private/path/to/ui-users"
    <RequireAll>
        Require ip 127.0.0.1
        Require valid-user
    </RequireAll>
</Location>
<LocationMatch "^/api(?:/|$)">
    AuthType None
    AuthMerging Off
    Require ip 127.0.0.1
</LocationMatch>
```

The API section replaces inherited authorization rules, so explicitly repeat
all applicable network requirements. Apache must forward the original
Authorization header to DMS on API requests. Do not strip it, inject a
credential or ask the client for Basic and Bearer together. Preserve Host
and browser Origin. Disable response transformations and caching for API
traffic. Do not log authorization headers, request bodies or raw request
targets. For example, use a restricted access log format `"%a %>s %B"`
and check inherited logs, tracing and diagnostics. Keep secrets out of
queries. Reject plaintext client access. Do not redirect credential-bearing
requests to another origin.

Review all overlapping Location, proxy and rewrite rules against Apache's
[AuthType](https://httpd.apache.org/docs/2.4/mod/mod_authn_core.html#authtype),
[AuthMerging](https://httpd.apache.org/docs/2.4/mod/mod_authz_core.html#authmerging)
and [reverse proxy](https://httpd.apache.org/docs/2.4/mod/mod_proxy.html) documentation.
Validate syntax, then check UI Basic challenges, form protections, API Bearer
success, bad or revoked token denial, UI denial to the token, denied mutations,
network restrictions, TLS hostname and CA trust from the intended runtime.
Use the [v1 consumer contract](Programmatic-API.md) for requests. Do not
treat a loopback success as deployment approval.
