# Security boundary

Run under one trusted ordinary OS account. Anyone able to reach the loopback listener can request forms and act with the server account's privileges. There are no application users, roles, per-document permissions or attribution. Confirmation expresses intent. It does not establish identity. Keep the listener off shared or exposed hosts.

* Use a private 0700 root and umask 077. DMS requests private modes for Knowledge Library, state, staging and Trash and checks Trash ownership and group/other bits. It resolves the supplied root and does not audit all ancestor permissions. Keep uploads, exports, backups, logs and temporary storage private. Source paths can follow symlinks.
* Component validation, managed symlink checks, exclusive creation, selected O_NOFOLLOW opens and same-device checks reduce accidental traversal and overwrite. Cooperative flock cannot protect against hostile writers, races or direct access. SHA-256 compares bytes against local metadata. Coordinated replacement can defeat this check.
* HTTP binds IPv4 loopback. It checks Host, requires matching Origin and a server token for POST, and binds browser deletion confirmation to a registration snapshot. The CLI preview is a separate invocation without snapshot binding. Responses use escaping, restrictive CSP, no-store and nosniff. Plain HTTP has no TLS. Do not expose or proxy it publicly.
* Requests and verified files can occupy memory in full. There is no application upload size ceiling, malware scan or PDF sanitization. Use trusted inputs and monitor memory, disk and temporary space. Names may appear in URLs, logs and error reports. Keep raw test evidence private.

These are implementation observations. Independent security acceptance remains outstanding.
