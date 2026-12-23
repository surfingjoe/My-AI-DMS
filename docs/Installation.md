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

## Upgrade from v0.2.0

Use this procedure only during an approved change window. Record the operator,
source and target revisions, library root, runtime, service configuration,
proxy rules and recovery destination. Use the established service manager.
Keep the change reversible until acceptance. Keep general traffic and writes
disabled throughout validation.

### Preserve and prove recovery

1. Confirm the old build and its runtime. The v0.2.0 tag resolves to
   `c0c31543ce6de93d361e387668d171d9258afd68`. Record any installed
   differences. Save the previous software and service and proxy settings
   separately under restricted access. Stop the service and all writers,
   including CLI jobs. Check free space for the backup, restored copy and
   upgrade. Use private storage outside the live root.
2. From the old checkout set `PYTHONPATH=src` and use its interpreter.
   Set `root` to the confirmed absolute library root, `backup` to an unused
   path on independent protected storage and `trial` to an unused private
   recovery path. Never nest these paths. Record active and Trash identities,
   revision histories, original checksums and outstanding operations.
   Run the following in a separate shell. Review the JSON before copying.
   Stop on any issues, differences, pending operations or unexplained staging.

   ```sh
   umask 077
   export PYTHONPATH=src
   .venv/bin/python -m dms --root "$root" verify
   .venv/bin/python -m dms --root "$root" reconcile
   ```

3. With all writers still stopped, copy the entire root, including hidden
   entries, Trash and any catalog. Preserve ownership and permissions. Use
   new destinations only. The following Linux example compares file contents
   and relative names. Also compare ownership, modes and protected state.

   ```sh
   (
     set -eu
     : "${root:?}" "${backup:?}" "${trial:?}"
     test -d "$root"
     test ! -e "$backup" && test ! -L "$backup" || exit 1
     test ! -e "$trial" && test ! -L "$trial" || exit 1
     cp -aT -- "$root" "$backup"
     diff -qr -- "$root" "$backup"
     cp -aT -- "$backup" "$trial"
     diff -qr -- "$backup" "$trial"
     .venv/bin/python -m dms --root "$trial" verify
     .venv/bin/python -m dms --root "$trial" reconcile
   )
   ```

4. Keep the backup offline and unchanged. On the isolated trial use
   `history UUID` and `retrieve UUID NEW_OUTPUT --sequence N` with the same
   CLI prefix and trial root. Compare exported SHA-256 values with the
   original record. Restore a retained fixture on the trial only, check
   identity and history, then repeat verify and reconcile. Require a clean
   result. Use a fresh copy for the upgrade rehearsal.

### Switch and verify

1. Rehearse on the fresh copy first. Install the approved revision in a
   separate directory, including all static files. Record the resolved Git
   commit or artifact manifest, Python and SQLite versions, import path and
   [asset hashes](Tabulator.md#pinned-distribution). Point the new runtime
   at the existing root. Never run init on an existing library.
2. Run verify and reconcile with the new interpreter. Compare counts,
   UUIDs, history, checksums, associations and Trash with the saved inventory.
   Schema 1 stays readable. Check Unclassified labels. The first catalog
   edit or assignment writes the catalog and schema 2 under lock. No
   standalone SQL migration or bulk reclassification is required. Exercise
   assignments, restore and rebuild on the rehearsal copy only. Stop on
   discrepancies and follow [recovery](User-Guide.md#recovery).
3. After rehearsal and authorization, repeat the read checks on the intended
   root. Configure the exact HTTPS origin and private listener. Review
   [Apache routing](#apache-routing-for-v1), run the site's configuration
   syntax check before reloading and retain existing UI authentication.
   Verify the hostname resolves locally and the certificate matches it.
   Install the approved CA chain in the actual client's trust store.
4. Use [token administration](Security.md#application-credentials) only
   with separate approval. Issue a distinct least-privilege credential per
   application. Use active-read for full acquisition. Transfer the secret
   privately, record the management ID, test revocation with a temporary
   credential and check that logs omit secrets. Keep the API restricted
   until its authorization and network checks pass.
5. Check the running revision and origin, unauthorized network denial,
   UI Basic challenge, authorized registry, Trash, request protection and
   local assets with external access blocked. Verify missing, invalid and
   revoked bearer denial, insufficient grants, denied mutation and UI
   denial with bearer alone. From the intended runtime use the
   [contract examples](Programmatic-API.md) with normal certificate checks.
   Reconcile complete inventory and UUIDs and compare current and historical
   downloads against known checksums. Reject untrusted certificates. Record
   redacted evidence and obtain sign-off before reopening access.

### Rollback

On any unexplained mismatch, stop traffic and writers. Preserve the failed
root and logs separately. Reconcile any intervening writes before rollback.
Restore the verified pre-upgrade copy to a fresh private path, recheck it
with the matching old runtime, restore the previous service and proxy
settings and switch back only after clean verification. Never point old
software at migrated state or restore SQLite alone. Keep API access closed
and preserve later revocations separately. Never reactivate a stale token
store. Reprovision under approval if credential freshness is uncertain.
