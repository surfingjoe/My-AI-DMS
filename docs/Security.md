# Security boundary

Run under one trusted ordinary OS account. Anyone able to reach the loopback listener can request forms and act with the server account's privileges. The human interface has no built-in users or roles. API grants apply across the active library. There are no per-document permissions or human audit attribution. Confirmation expresses intent. It does not establish identity. Keep the listener off shared or exposed hosts.

* Use a private 0700 root and umask 077. DMS requests private modes for Knowledge Library, state, staging and Trash and checks Trash ownership and group/other bits. It resolves the supplied root and does not audit all ancestor permissions. Keep uploads, exports, backups, logs and temporary storage private. Source paths can follow symlinks.
* Component validation, managed symlink checks, exclusive creation, selected O_NOFOLLOW opens and same-device checks reduce accidental traversal and overwrite. Cooperative flock cannot protect against hostile writers, races or direct access. SHA-256 compares bytes against local metadata. Coordinated replacement can defeat this check.
* HTTP binds IPv4 loopback. It checks Host, requires matching Origin and a server token for browser POST, and binds browser deletion confirmation to a registration snapshot. Restore requires an explicit confirmation and a server-signed review of the document, deletion timestamp, category, history and lifecycle state. A separate per-process signing key stays on the server. Restarting invalidates outstanding forms. Protect all Trash pages under the same proxy authentication rules as the rest of the UI. The CLI preview is a separate invocation without snapshot binding. Responses use escaping, restrictive CSP, no-store and nosniff. Keep the plaintext backend private.
* Requests and verified files can occupy memory in full. There is no application upload size ceiling, malware scan or PDF sanitization. Use trusted inputs and monitor memory, disk and temporary space. Names may appear in URLs, logs and error reports. Keep raw test evidence private.

## Private HTTPS access

Use only a trusted reverse proxy on the same host. It must terminate trusted TLS, authenticate the authorized human user on UI routes and enforce network restrictions on every route. On the dedicated [API namespace](Installation.md#apache-routing-for-v1), pass Bearer credentials to DMS for authentication and authorization. Preserve the browser Host and Origin without synthesizing or rewriting them. DMS ignores Forwarded and X-Forwarded-* for authorization. The [configured origin](Integration-Interface.md#browser-interface) identifies the expected browser site. It establishes neither identity nor transport security.

Local processes with loopback access can supply matching headers and fetch form tokens directly, bypassing proxy authentication. Keep the host restricted to trusted processes and users. The application remains single-user and provides no TLS termination or human login service.

These are implementation observations. Independent security acceptance remains outstanding.

## Application credentials

Run these administrative commands under the dedicated DMS root owner's OS
account with the checkout's Python environment. Use an existing private root
(mode 0700 recommended, group or other write permission rejected). The CLI
is local only. There is no token-management HTTP route.

```sh
python3 -m dms --root "$root" token issue --application Local-RAG --profile active-read
python3 -m dms --root "$root" token list
python3 -m dms --root "$root" token replace "$old_token_id"
python3 -m dms --root "$root" token revoke "$replacement_token_id"
```

Each issuance has a unique management UUID. Use that ID for administration.
Application names use up to 64 ASCII letters, digits, dots, hyphens or
underscores and start with a letter or digit. Choose an explicit profile.

| Profile | Stored grants |
|---|---|
| inventory | documents:list |
| metadata | documents:list, documents:read |
| active-read | documents:list, documents:read, revisions:read |

Issue and replace require stdout to be a terminal. Use a private, unrecorded
terminal. Only this response includes the new `token`. Transfer it immediately
through an approved secure channel to a runtime secret outside source control,
logs and the library. No retrieval is possible later. If delivery fails, use
the management ID from list to revoke or replace the credential. Listing
shows nonsecret IDs, applications, grants, creation, expiry and revocation
times. An optional `--expires 2030-01-01T00:00:00Z` on issue or replacement
must be a future ISO timestamp with timezone. Issue defaults to no expiry.
Replacement retains the existing deadline unless overridden. Supply a new
future deadline when replacing an expired token. Replacement inserts the new
verifier and revokes the old in one transaction, retaining application and
permissions. To change permissions, issue a separate credential and revoke
the old one. Revocation applies to subsequent checks. A request already
authorized can finish.

DMS generates 32 random bytes using [Python secrets](https://docs.python.org/3/library/secrets.html)
and encodes them as an opaque URL-safe credential. The independent
`.api-auth/tokens.sqlite3` database under the root stores only SHA-256
verifiers and management metadata. The directory must be owner-only (0700),
the database owner-only (0600), regular and singly linked. The service
compares verifiers with compare_digest on every request. The document
registry, category catalog and Knowledge Library contain no credentials.
Rebuilding the registry cannot reissue tokens. Protect authentication state
separately during backup. Never restore an older credential store over newer
revocations. If freshness is uncertain, keep the API offline and reprovision
credentials before enabling it. Access to the server OS account remains
administrative access. The UI form secret and signing key are separate.
Follow [Bearer transport precautions](https://www.rfc-editor.org/rfc/rfc6750)
and the [consumer contract](Programmatic-API.md). DMS uses no OAuth exchange.
