# Verification summary

## WP-05 pre-release verification

**WP-05 pre-release results accepted. Operational acceptance remains open.** Tested
`80b29cf5adf2f49f965657f7f868a1522b804335` against the tagged v0.2.0
baseline on 2026-12-22 Pacific time. Only documentation changed after the
tested commit. The v0.3.0 release retains API v1.
Git identifies this build. No new embedded version field was introduced.

### Integrated regression

CPython 3.14.4 and SQLite 3.46.1 ran the WP-01 suite commands with fresh
local evidence under `evidence/wp05/`. All 101 methods passed with zero
failures, errors or skips. Core and CLI passed 60 in 24.275 s, browser
HTTP and proxy compatibility passed 21 and 8 together in 10.226 s, and
API passed 12 in 3.611 s. Source and test manifest SHA-256 was
`5a6d061fa4092d7a705e00dab096a4a5542f9492e9e765a82a274b28fca6ca01`.

Two additional runs passed. Chromium 158.0.8127.0 exercised the WP-04
browser suite on populated and empty fixtures, including offline assets,
narrow layouts, restore, fallback and request monitoring. The WP-01
isolated Apache harness used temporary loopback ports, a private test
certificate and disposable credentials. Syntax, untrusted CA rejection,
Basic and bearer separation, denied writes, revocation, log checks and
the curl and Python examples passed. See local core, http, api, browser.log,
PNG captures and https logs. UI-V09 is the user's separate WP-04 acceptance.

### Section 8 disposition

The following supersedes earlier checkpoint status for the 49 current
checks. Detailed scenarios appear in the work package tables below.

| Checks | Result | Evidence or remaining action |
|---|---|---|
| CAT-V01–05 | Pass | Legacy read, assignment, management, history and reconstruction |
| CORE-V01–07 | Pass | Catalog, identity conflicts, pending state, rebuild, original restoration and credential lifecycle |
| TR-V01–06 | Pass | Trash round trip, corruption, conflict, retry and request protection at the application boundary |
| UI-V01–08 | Pass | Browser, HTTP and independent API regression including category controls and referenced removal denial |
| UI-V09 | Pass | User accepted the interactive fixture evaluation |
| API-V01–12, API-V14–16 | Pass | Inventory, identity, history, bytes, errors, lifecycle, read-only grants, credential isolation and existing interfaces |
| DEP-V01 | Pass on fixtures | Verified backup, independent recovery, migration and reconstructed acquisition. Operational use of the procedure awaits review |
| DEP-V02 | Pass | Integrated regression plus local HTTPS and browser runs |
| DEP-V04 | Partial | Isolated HTTPS and application checks passed. Confirm actual proxy, TLS, network restrictions, route isolation and forms |
| DEP-V05 | Partial | Local assets, hashes and browser traffic passed. Repeat on installed site with external access blocked |
| DEP-V03 | Outstanding | Match running deployment, runtime and assets to approved release |
| API-V13, DEP-V06 | Outstanding | From the intended Local-RAG runtime demonstrate trusted HTTPS, denial paths and independent read-only acquisition |

44 passed, two partial, three outstanding and no current failures or
deferrals. Earlier DV and HV deferrals and individual historical UE findings
remain historical evidence. UI-V09 records overall acceptance without a
separate verdict on each older scenario. Permanent purge, API writes and
Trash API access remain outside this release. No production security,
power-loss, cross-browser, assistive technology or capacity certification
is implied. Keep downstream integration on hold pending deployed checks.

### Controlled upgrade and independent recovery

A Git archive of v0.2.0 at `c0c31543ce6de93d361e387668d171d9258afd68`
supplied the old implementation. It created 50 documents across four
locations, two associations and two distinct 128 KiB versions per document,
with revision notes. Ten documents were moved to Trash. Verify and
reconcile agreed on 40 active documents. A quiescent whole-root backup
and two independent copies matched all 532 entries by relative path,
type, owner, group, mode and file SHA-256. These were separate directories
on the test host. Independent media failure was outside the exercise.

* Recovery used the old code and the recovery copy. All ten retained
  documents were restored. All 50 registrations and histories matched,
  all 100 revision exports matched SHA-256, and reconciliation was clean.
  A second copy exercise ran the [runbook](Installation.md#upgrade-from-v020)
  shell blocks with the same system Python in place of a venv interpreter.
* The new code read the upgrade copy as schema 1. Active registrations and
  retained metadata matched. Creating Migration review materialized schema
  2. Assigning one record preserved its revisions. Restoring one retained
  record gave 41 active and nine retained. Detaching SQLite and rebuilding
  preserved identity, associations, timestamps, notes, category and bytes.
  Registry HTML showed 40 active and nine retained Unclassified entries.
* A temporary active-read credential obtained the complete expected UUID
  set and all 41 detail records from the loopback backend configured for a
  test origin. Both revisions of every active document matched their
  original size and digest, including the restored pair. The credential
  was revoked. Final verify and reconcile had no pending work or differences.

Local evidence includes control.py, seed, expected.json, pre.json,
recovery.log, upgrade.log, after.json, runbook.sh and runbook.log. The
pre-upgrade manifest SHA-256 is
`3969882fd5826e7d0d5f6d02dd81b36f9912968c936b7d7b67c7436e836fd231`.

### Fixture performance

The migrated collection held 100 originals totaling 12.5 MiB, including
10.25 MiB active. Times in milliseconds are five sequential samples after
one warm-up per operation. Browser navigation at 1440 × 980 waited for
25 active or nine Trash rows and two animation frames. HTML timings are
separate backend measurements. API timings include transfer over loopback
without Apache, TLS or consumer parsing. CPU measures the combined Python
server and client process, excluding Chromium. RSS is a cumulative process
high-water mark, so differences cannot be attributed to one operation.

| Operation | Median elapsed | Range | Median CPU | Response bytes |
|---|---:|---:|---:|---:|
| Active browser | 783 | 744–811 | — | — |
| Trash browser | 667 | 659–684 | — | — |
| Active HTML | 295 | 256–328 | 295 | 12,410 |
| Trash HTML | 372 | 366–373 | 373 | 3,734 |
| Complete inventory | 368 | 361–399 | 369 | 20,460 |
| UUID detail | 370 | 362–372 | 370 | 1,298 |
| First revision | 365 | 363–375 | 366 | 131,072 |
| Registry reconstruction | 344 | 294–382 | 333 | — |

Python peak RSS reached 34,716 KiB through timed API reads and 48,924 KiB
by the rebuild phase after full acquisition. See measure.py, ui.cjs, perf
and perf.err locally. Full verification on reads makes individual requests
costly even for small responses. Browser pagination still transfers the
full matching HTML. These observations cover a single modest fixture,
with no concurrency or cold-cache guarantee. No optimization was applied.

## HTTPS-01 working tree · 2026-12-21 UTC

On CPython 3.14.4 and SQLite 3.46.1, `sh tests/run.sh` passed 40 methods in 13.781 seconds and `sh tests/run_http.sh` passed 18 in 5.837 seconds. All 58 passed with zero failures, errors or skips. The HTTP total includes 11 prior methods and seven new methods. Leave DMS_PUBLIC_ORIGIN unset when running the baseline. This historical result predates the API. See the current [proxy instructions](Installation.md#apache-routing-for-v1).

## Baseline · 2026-12-18 UTC

Ubuntu 26.04.1 LTS, Linux 7.0.0-48-generic x86_64, CPython 3.14.4, SQLite 3.46.1. The evaluation virtual environment listed only pip 25.1.1. No third-party runtime packages. Times are unittest elapsed seconds.

| Command | Passed | Failed | Errors | Skipped | Seconds | Dec 17 DM-13 |
|---|---:|---:|---:|---:|---:|---:|
| sh tests/run.sh | 40 | 0 | 0 | 0 | 12.682 | 40 in 14.633 |
| sh tests/run_http.sh | 11 | 0 | 0 | 0 | 6.810 | 11 in 7.295 |

All 51 methods completed in 19.492 seconds combined. The initial HTTP attempt recorded 11 setup errors in 0.142 seconds because the sandbox denied socket creation. The complete approved loopback rerun above used unchanged code. The prior final HTTP manifest matched current covered files. Counts are unchanged. Timing differences of 1.951 and 0.485 seconds are single-run observations.

## Reproduce

Use an ordinary Linux account, the [installation environment](Installation.md), /proc network information, POSIX shell, GNU date and standard utilities including hostname, id, uname, sha256sum, cmp, cat and find. The HTTP suite requires permission to listen on ephemeral IPv4 loopback ports. From the checkout root run in a separate copy as follows.

```sh
umask 077
mkdir -p evidence
work=$(mktemp -d evidence/baseline.XXXXXXXX)
cp -R src tests "$work"
ln -s "$PWD/.venv" "$work/.venv"
(
  cd "$work" || exit 1
  mkdir -p data evidence/runs evidence/http-runs
  sh tests/run.sh
  sh tests/run_http.sh
)
```

Check each log independently. tests/runner.py discovers test_dms.py and test_tokens.py with Python socket auditing. HTTP tests in http_suite.py require their own runner. Both create temporary libraries under the copy's data directory. Do not run the interactive seeder against an existing library.

## Evidence and scope

Run IDs below locate private evidence under the isolated copy's evidence directory. Each run contains log, environment and manifest. Core also retains network observations and selected state snapshots. Raw artifacts and historical reports remain local.

* Core runs/20261218T142147058972570Z
* Restricted attempt http-runs/20261218T142200019062484Z
* Completed HTTP http-runs/20261218T142221711248280Z

The following December 17 historical records use scenario identifiers. Methods and scenarios have different groupings.

* **DMS Prototype Verification Results.md** and **DMS Prototype Verification Plan.md** record 31 methods and 44 of 45 current scenarios passed, including DV-043 by reference and DV-044 by user confirmation. DV-048 was pending at that time. DV-026 and 028 were consolidated. DV-027 and 049–051 were deferred.
* **DMS Interactive Evaluation Results.md** records 7 initial HTTP methods covering 24 scenarios, then 10 methods after UI changes. HV-022–024 browser maintenance was deferred. HV-028 browser and tunnel inspection lacks a recorded sign-off.
* **DMS Interactive User Evaluation - Deletion Update.md** records 16 functional passes, UE-05 failed and UE-16 unconfirmed. UE-23 also failed the usability question. Recheck UE-02, 05, 15, 16, 23 and Home after UI changes. Automated coverage does not replace user findings.
* **DMS Recoverable Deletion Results.md** adds DV-052–057 covering preservation, confirmation, reference isolation, reconstruction, interruption and restoration. It establishes the comparison counts above. Browser deletion checks UE-26–29 remain pending independent evaluation.

## DV-048 independent acceptance · 2026-12-18

The user independently performed and formally accepted **DV-048 as PASSED**. All six checks passed, covering Python dependencies, source imports, external communications and inference dependencies, command execution, installation instructions and maintenance. No unauthorized dependencies, inference integrations, external service requirements, deviations or corrective actions were identified within scope.

This brings the original plan to **45 of 45 current scenarios passed**. The two consolidated and four deferred identifiers remain excluded. The separate 51 automated method results are unchanged. The local record is `evidence/DV-048-Acceptance.md`.

DV-048 does not constitute an exhaustive security audit, penetration test, runtime network analysis or production security certification. Other manual checks remain open as listed above. Power-loss recovery remains unverified and deployment approval is outstanding.

## v0.3.0 development review — stages 2 and 3

The controlling document is My-AI_DMS_v0.3.0_Enhancements_Design_and_Verification_Plan_v0.2.md,
sections 4.4, 6, 8 and 9. This is a development checkpoint before WP-02.

### Baseline and implementation

Fast-forwarded main from 502dfe8 through 53ea4ea to the verified origin/main
and v0.2.0 tag at c0c31543ce6de93d361e387668d171d9258afd68.
The working tree was clean before implementation. SHA-256 checks confirmed
the enhancement plan and both local IP-03 documents were unchanged.

- DocumentLibrary now generates document and revision UUIDs under its exclusive
  lock. IdentityConflict stops a collision before staging or publishing.
  Reservations derive from active authority and private Trash slots, including
  interrupted moves. No new persistent schema or migration was introduced.
- Verification and reconstruction check identity claims across both trees.
  Duplicate claims block registry installation even with allow_incomplete.
  The pending map reports verified filesystem intents. A completed move into
  Trash with a stale matching registry row is deletion_pending until reconciliation
  or reconstruction removes the stale row. Filesystem-only verification cannot
  detect that SQL-only difference.
- lifecycle_state(key) returns active, missing, deleted, deletion_pending or
  restore_pending. strict_inventory() returns UUID-ordered registration and
  current revision pairs from one shared-lock snapshot. Both raise
  InventoryIncomplete on inconclusive inspection, including a corrupt retained
  document, scan failure or registry mismatch. No repair is performed.
  Existing list_documents() retains its partial recovery behavior.
- Restore validates cross-state ownership before resuming. Test helpers now
  close their SQLite connections explicitly.

### Verification evidence

Python 3.14.4 and SQLite 3.46.1 ran against disposable libraries under data/
using the repository fixtures. HTTP tests used loopback only. The local logs
and snapshots under evidence/ are ignored by Git.

| Check | Expected and observed | Result |
|---|---|---|
| Stage 2 regression | 40 core/CLI and 18 HTTP tests passed | Pass |
| CORE-V03 | Forced active, deleted and pending collisions refused with unchanged authority and registry | Pass |
| CORE-V04 | Mixed-state rebuild preserved reservations and revision IDs. Pending moves remained excluded and recoverable | Pass |
| CORE-V05 | Active/Trash and Trash/Trash duplicates reported. Even explicit partial rebuild refused replacement | Pass |
| API-V08 core | Stray entry, stale or missing registry and corrupt original caused explicit failure, including after partial rebuild | Pass |
| Stage 3 focused | 8/8 including interrupted restore before and after move | Pass |
| Stage 3 regression | 47/47 core/CLI including the focused cases and 18/18 HTTP | Pass |

Reproduction from the repository root with a fresh evidence directory and
DMS_PUBLIC_ORIGIN unset follows.

```sh
export PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1
mkdir -p data evidence
export RUN=$(mktemp -d evidence/stages23.XXXXXXXX)
PYTHONPATH=src:tests python3 -m unittest -v test_dms.Tests -k CORE_V -k API_V08 -k restore_interrupted_metadata
python3 tests/runner.py
python3 tests/http_suite.py
```

Baseline logs are evidence/stage2/{core,http}. Final logs and the SHA-256
source and fixture manifest are in evidence/stage3/. The manifest digest is
c4fb40677ef10cdb83a3ced39cf6e954b9927cbe2fb4dda4dd4adebd16d3e1ff.

### Remaining work

Strict reads hash active and retained originals. Measure cost at representative
scale. A snapshot cannot detect history lost from both authority and registry.
Backup and upgrade verification remains outstanding. The future API must
project public fields only, exclude internal storage paths, and classify and
retrieve within one lock to avoid races between separate calls. HTTP API-V08,
token enforcement, category persistence, Trash UI, deployment and user acceptance
remain unverified. No operational library or deployment was used.

## WP-02 development review — categories

The accepted shared core checkpoint is 6dc431161e8c289c8e2a053cb8a3e58be14b3507.
The WP-02 working tree adds the authoritative catalog, optional assignment,
SQLite v2 index, management forms, registry filter and CLI/Python operations.
See [storage](Architecture.md#wp-02-category-storage), [compatibility and recovery](User-Guide.md#compatibility-and-recovery)
and [interfaces](Integration-Interface.md).

Tests used temporary fixture roots under data/ with Python 3.14.4 and SQLite
3.46.1. HTTP and automated form tests used a loopback listener on a temporary
port. All counts below describe the development checkout.

| Plan checks | Expected and observed | Result |
|---|---|---|
| CAT-V01 | A fixture created by the exact v0.2.0 release opened without registration changes. Creating a category upgraded SQL while active and Trash file hashes remained unchanged. Two-revision history and retained registration survived rebuild and restore. | Pass |
| CAT-V02 | Browser, CLI and Python assigned, changed and cleared category. Unknown and inactive assignments were rejected. | Pass |
| CAT-V03 | Category changes preserved UUID, history, original bytes and checksums. Clearing restored the original metadata. | Pass |
| CAT-V04, CORE-V01 | Missing and stale indexes rebuilt from the catalog, including unused, renamed and deactivated definitions. A simulated interruption after JSON publication blocked strict reads until rebuild. A dangling reference failed inspection. | Pass |
| CAT-V05 | Document rename, metadata edit, relocation, revision, deletion, category rename, deactivation and restoration retained the same category UUID. | Pass |
| CORE-V02 | Invalid, reserved and normalized duplicate names were denied. Active, pending and retained references blocked removal. Confirmed unused removal succeeded. | Pass |
| UI-V07 | Management forms, registration, editing, filtering, escaping, reactivation and rejection of invalid Origin or form token passed. | Pass |
| UI-V08 | Browser removal attempts for active and then retained references both returned 400 with an in-use explanation. | Pass |

The full suites passed 54/54 core and CLI tests and 20/20 HTTP tests.
The seven focused core cases and two category HTTP cases are included in
those totals. Use the stages 2 and 3 reproduction commands above with the
focused selection replaced by `-k CAT_V -k CORE_V01 -k CORE_V02`.
The HTTP suite includes the category tests by default.

Ignored local evidence under evidence/wp02/ includes core, focused, http,
legacy.py and legacy.log, browser.py and browser.log, and manifest. The
legacy harness exports only src from c0c31543ce6de93d361e387668d171d9258afd68.
The separate browser harness used Mechanize 0.4.10 from temporary packages,
with no application dependency. It submitted actual forms without visual
rendering. The source, fixture and harness manifest SHA-256 is
d635ce72d9d3dd4b5ad1bf00afe974772021a520b70bb47d4563f225658df55a.

The registry filtering portion of CAT-03 is complete. The API representation
remains deferred to WP-01 implementation. Interactive acceptance, visual layout,
representative-scale performance, controlled backup and upgrade validation,
and deployed access remain open. No operational library was used.

## WP-03 development review — Trash and restoration

Tested the WP-03 working tree over the accepted WP-02 commit
`a3353d001dd66d319fae1cc0e1a8814e3a2037d3`. The implementation adds a
[Trash inspection and restore workflow](User-Guide.md#restore-from-the-browser)
and [changes the order of SQL commit and slot archival](Architecture.md#wp-03-recovery-boundary).
No schema upgrade is required by WP-03.

Python 3.14.4 and SQLite 3.46.1 ran with disposable private libraries under
data/ and repository fixtures. The HTTP listener used temporary IPv4 loopback
ports. The full suites passed 58/58 core and CLI cases, 19/19 HTTP interface
cases and 8/8 public-origin/reverse-proxy compatibility cases (85/85 total).
All 16 focused core cases are included in the full run.

| Plan checks | Expected and observed | Disposition |
|---|---|---|
| TR-V01 | Browser deletion removed the active entry and blocked direct access. Trash showed the same UUID, purpose, associations, category, original location, deletion time and revision history. | Pass |
| TR-V02, CORE-V06 | Confirmed restoration returned to the original UUID. Registration, category including inactive status, revision UUIDs, notes, timestamps, bytes and checksums matched. Active and strict inventories contained one restored registration. | Pass |
| TR-V03 | A stale SQL row produced deletion pending. Malformed deletion JSON produced an integrity warning. Both withheld browser restoration. Local reconciliation resolved the completed move. | Pass |
| TR-V04 | Duplicate identity, corrupted original, occupied destination and unsafe alternate path were refused. A free alternate location worked and left the replacement intact. | Pass |
| TR-V05 | Interruptions before and after the directory move, during metadata or registry work and after SQL commit left a retryable reservation. A reviewed retry used the recorded destination and produced a single active identity. | Pass |
| TR-V06 | Wrong Host, Origin or token, missing confirmation, forged or stale proof and another document's confirmation were denied. A valid public-origin form succeeded. | Pass at the application boundary |
| CORE-V03–V05 | Collision refusal, reconstruction across lifecycle states and duplicate detection still passed. | Pass |

An additional automated Mechanize 0.4.10 browser run registered a classified
document, submitted a second revision, deleted it through the form, inspected
Trash and restored it through the checkbox and submit button. It confirmed
unchanged history and inventory membership. Interactive user evaluation,
visual layout and accessibility acceptance remain open. The proxy tests
simulate public Host and Origin at the backend. Actual Apache authentication,
TLS and deployment verification remain separate.

For reproduction, use the stages 2 and 3 setup and full suite commands above.
The focused command was
`PYTHONPATH=src:tests python3 -m unittest -v test_dms.Tests -k TR_V -k CORE_V0 -k restore -k deletion_intent`.
Local ignored evidence in evidence/wp03/ includes focused, core, http,
browser.py, browser.log, network audit, fixture snapshots and manifest.
The source, asset, fixture and browser harness manifest SHA-256 is
`4b21e8d5923a68fb38817f4b2ae43c47d88240c8a52af41661f4af336ecf0334`.

Trash inspection hashes the active and retained originals. Representative
performance, power-loss recovery and deployed authorization remain unverified.
The programmatic inventory check in this stage used the strict core operation.
HTTP API behavior remains deferred.

## WP-01 development review — HTTPS API v1 and application tokens

The WP-01 working tree is based on the accepted WP-03 checkpoint
`ec3be685df737a170fd1e8990cee7cefbc39e1bb`. The
[consumer contract](Programmatic-API.md), [credential procedures](Security.md#application-credentials)
and [proxy example](Installation.md#apache-routing-for-v1) describe this build.

The test suites used Python 3.14.4, SQLite 3.46.1, disposable fixture roots
and IPv4 loopback. All 99 automated cases passed. The 60 core/CLI cases
include both credential tests. The 27 human HTTP cases comprise 19 browser
interface tests and 8 public-origin compatibility tests. The remaining 12
cases exercised the programmatic HTTP boundary.

| Plan checks | Expected and observed | Result |
|---|---|---|
| CORE-V07 | Terminal-only CLI issuance and replacement, listing without secrets or verifiers, independent revocation, expiry, owner modes, failed replacement rollback and registry rebuild isolation passed. No issued plaintext found in fixture storage. | Pass |
| API-V01–V05, UI-V06 | Inventory count and unique sorted IDs matched the fixture independently of UI filtering. Rename, associations containing punctuation, category rename and deactivation, legacy unclassified fields, timestamps, null/empty notes and current sequence/UUID matched authority. | Pass |
| API-V06–V07 | Numbered historical and current originals matched bytes and SHA-256 after a later submission. Zero-byte and UTF-8 filenames passed. An exclusive lock probe was blocked during the verified byte read. Corruption and missing originals were rejected. | Pass |
| API-V08 | Stray entries, damaged originals, explicitly partial rebuild, mismatched SQL and missing registry all prevented complete inventory. Errors carried no successful inventory fields. | Pass |
| API-V09 | Invalid requests and identities, unsupported paths and versions, unknown sequences, unavailable stores and lifecycle errors were distinguishable. | Pass |
| API-V10–V11, V14–V15 | Invalid, duplicate, absent, replaced and revoked credentials failed. Independent inventory, metadata and active-read permissions were enforced. Mutating methods, UI access with Bearer and management routes were denied. Application logs omitted credentials. | Pass |
| API-V12 | Existing core, CLI, human HTTP and proxy compatibility regression remained green. | Pass |
| API-V16 | Pending deletion, deletion and interrupted restoration produced distinct states and stayed out of inventory. Verified empty inventory succeeded. Restoration returned the same document and revision UUIDs. | Pass |
| API-V13, DEP-V04, DEP-V06 | Actual deployed Apache, approved client network, certificate trust and acquisition from the intended Local-RAG runtime were outside this checkpoint. | Unverified in deployment |

### Independent local HTTPS check

A separate ephemeral Apache 2.4.66 process used its own temporary server
root, high loopback ports, TLS certificate for localhost, Basic password file
and fixture DMS instance. Configuration syntax passed. The untrusted certificate
failed validation. With the fixture certificate explicitly trusted, the human
UI required Basic, Bearer could not access Trash or submit category changes,
Basic could not authenticate to the API, and authorized API requests returned
metadata and exact bytes. A mutation returned 405. Revocation took effect
on the next request. Fixture Apache logs did not contain the test token.
Both curl 8.18.0 and Python examples extracted from the contract passed over
TLS with OpenSSL 3.5.5. This additional check is outside the 99 suite cases.
It does not establish production configuration or interactive user acceptance.

### Reproduction and evidence

Use an isolated checkout with the test fixtures and DMS_PUBLIC_ORIGIN unset.
Run from the repository root with permission to bind loopback sockets.

```sh
umask 077
mkdir -p data evidence
export PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1
export RUN=$(mktemp -d evidence/wp01.XXXXXXXX)
python3 tests/runner.py > "$RUN/core" 2>&1
python3 tests/http_suite.py > "$RUN/http" 2>&1
python3 tests/api_suite.py > "$RUN/api" 2>&1
```

Local ignored evidence under evidence/wp01/ includes core, tokens, api, http,
https.py, https.log, the socket audit, fixture snapshots and manifest.
The source, tests, fixtures, static assets, contract and HTTPS harness manifest
has SHA-256 `a7ce73abfe4e394317c0fe6db86ea136b3a2a784adb8fff38eb0f076ce060631`.
The private project records and evidence are excluded from Git.
Representative load, real client trust, network restrictions, deployment
identity and operational recovery remain release verification tasks.

## WP-04 development review — local Tabulator registries

The accepted WP-01 checkpoint is `bbe3437d7ce9ab28fe15f92a0ce9a1d9212c6a24`.
The working tree adds [Tabulator 6.7.1](Tabulator.md) to Home and Trash.
No storage, registry reconstruction, authorization or API contract changes
were required.

### Automated results

Using disposable libraries, Python 3.14.4 and SQLite 3.46.1, the complete
regression passed 101/101 cases. The totals are 60 core and CLI, 21 human
HTTP, 8 reverse-proxy compatibility and 12 programmatic API. Reproduce with
the three WP-01 suite commands above in a fresh evidence directory.

The separate [browser suite](Tabulator.md#browser-verification) passed using
Node 24.11.1, playwright-core 1.66.1, Chromium 158.0.8127.0 and local
Liberation Sans. It used a populated collection with 103 active and 12
retained documents and an independent empty collection. These browser
checks are additional to the 101 regression cases.

| Plan checks | Expected and observed | Result |
|---|---|---|
| UI-01, UI-02, UI-V01 | Default 25. At each of 10, 25, 50 and 100, every active link appeared once across all pages. Counts and page positions agreed. Trash paging also passed. | Pass |
| UI-03, UI-04, UI-08, UI-V02 | Numeric revision sorting placed 10 above 3. Search by purpose combined with location, association and category produced the expected 8 of 103. Dates sorted across the matches. Name and narrow-screen sort controls worked. | Pass |
| UI-05, UI-06, UI-V03 | Active viewport widths 1440, 1024, 768, 390 and 320 pixels and Trash widths 1440 and 390 showed no measured page overflow or cell/header clipping. Long locations and titles remained accessible. Pointer resizing changed document width from 432 to 475 pixels. Keyboard resizing changed it to 459. | Pass |
| UI-07, UI-09, UI-V04 | Keyboard sorting, normal links, lifecycle navigation, category labels, empty and zero-match states, HTML escaping and no-JavaScript fallback passed. Trash review restored the original UUID and changed counts to 104 active and 11 retained. Existing HTTP tests covered operation failures. | Pass |
| UI-10, UI-V05 | HTTP checks matched pinned JS, CSS and license digests. The enhanced browser context intercepted requests and rejected unexpected origins and API paths. No external requests, API calls, browser errors or CSP errors were observed. | Pass |
| UI-11, UI-V06 | The API suite retained its complete unpaginated inventory despite UI filtering. The registry uses the human HTML response without an application token. | Pass |

The first pointer drag exposed a header handle alignment issue. The corrected
alignment and keyboard resize behavior passed the final run. Local evidence
in `evidence/wp04/` includes core, http, api, browser.log, socket audit,
fixture snapshots, PNG captures, review.html and screenshots.sha256.
The source, vendor, fixture and test manifest SHA-256 is
`f303810663d3b837b54805d8ef983eafe76a7b4e2dc090b511360ae4169c28ca`.
The screenshot gallery is local and excluded from Git.

Full filtered HTML still reaches the browser. Large-collection performance,
other browser engines, assistive technology and operational asset availability
remain unverified. No deployment or release verification was undertaken.

### Interactive user evaluation

UI-V09 passed. The user evaluated WP-02 categories, WP-03 Trash and
restoration, and WP-04 registry presentation on a separate loopback
instance seeded with 103 active and 12 deleted documents. The user
reported “Everything works” and approved proceeding. No issues were
reported. This records overall acceptance of the fixture workflows.
Individual checklist observations and browser details were not supplied.
