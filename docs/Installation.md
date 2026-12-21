# Independent local installation

Tested with Ubuntu 26.04.1 x86_64, CPython 3.14.4 and SQLite 3.46.1. Reproduce those versions where possible. Python needs venv, sqlite3 and fcntl. SQLite must support STRICT tables. No third-party packages, package installation from a registry, AI services or My-AI checkout are required.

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

Choose an unused root. Stop on errors. Expect zero verified documents, empty issues and no differences. To reopen, set root and PYTHONPATH from the checkout again and skip creation and init. Keep src/dms/static with the Python files. Start the optional foreground UI with `.venv/bin/python -m dms.web --root "$root" --port 8765`. With DMS_PUBLIC_ORIGIN unset, use the exact numeric loopback URL printed. For an authorized reverse proxy, follow the [browser interface contract](Integration-Interface.md#browser-interface). No service provisioning is included.

Stop all writers and the server before taking a permission-preserving independent copy of the entire root including hidden state and Trash. Test recovery in a separate private directory with verify, reconcile, history and sample exports before relying on a copy. SQLite alone cannot recover originals or deleted identities. See [security](Security.md) before use and [verification](Verification-Summary.md) for test prerequisites.
