# My-AI Document Management System

v0.3.0 · single-user DMS with read-only application access

DMS keeps submitted files and their revision history in ordinary directories. JSON describes each registration and accepted submission. SQLite indexes the active library and can be reconstructed. A document UUID survives renaming, relocation and controlled restoration.

The CLI, Python library, browser UI and [versioned read-only API](docs/Programmatic-API.md) share the DMS core. Use disposable synthetic data for evaluation. The [verification summary](docs/Verification-Summary.md) separates automated results from outstanding independent checks. Operational deployment and consumer verification remain outstanding.

Upgrading from v0.2.0? Start with the [controlled upgrade procedure](docs/Installation.md#upgrade-from-v020).
Keep the full backup. First category use can change the registry format.
See the [pre-release results](docs/Verification-Summary.md#wp-05-pre-release-verification)
for the tested revision and open deployment checks.

## Try a fresh library

From the checkout root on the [tested Linux environment](docs/Installation.md), with no existing virtual environment, run

```sh
umask 077
python3 -m venv .venv
export PYTHONPATH=src
demo=$(mktemp -d)
.venv/bin/python tests/seed_interactive.py "$demo/library"
.venv/bin/python -m dms --root "$demo/library" list
.venv/bin/python -m dms.web --root "$demo/library"
```

Open http://127.0.0.1:8765/ and select Project Context under Notebooks/My-AI to inspect three revisions. Stop with Ctrl+C. Keep the printed references and the value of `$demo` to revisit this temporary library during the session. Never seed an existing library.

## Optional HTTPS reverse proxy

Leave `DMS_PUBLIC_ORIGIN` unset for the direct HTTP example above. For a private, authenticated HTTPS site, start the web interface with one authorized browser origin. For example, using the temporary library above after stopping the local server, run

```sh
DMS_PUBLIC_ORIGIN=https://my-ai-eval.test:8675 .venv/bin/python -m dms.web --root "$demo/library" --port 8766
```

The printed URL is the browser address. DMS still listens on HTTP at `127.0.0.1:8766`. A separately managed proxy must provide TLS, authentication and network access controls and preserve Host and Origin. See the [proxy contract](docs/Integration-Interface.md#browser-interface) and [security boundary](docs/Security.md) before use. For application access, review [Apache routing](docs/Installation.md#apache-routing-for-v1) and [token administration](docs/Security.md#application-credentials). Deployed HTTPS verification remains outstanding.

## Documentation

* [Installation and backup](docs/Installation.md) and [operations and recovery](docs/User-Guide.md)
* [Architecture](docs/Architecture.md) and [Python interface](docs/Integration-Interface.md)
* [Security](docs/Security.md) and [known limitations](docs/Known-Limitations.md)
* [Local Tabulator assets and browser verification](docs/Tabulator.md)
* [Change history](CHANGELOG.md)

Git includes only explicitly reviewed paths. Extend .gitignore when adding source or tests. Keep library roots, exports, logs and credentials outside the checkout.
