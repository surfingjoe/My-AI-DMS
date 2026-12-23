# Verification summary

## HTTPS-01 working tree · 2026-12-21 UTC

On CPython 3.14.4 and SQLite 3.46.1, `sh tests/run.sh` passed 40 methods in 13.781 seconds and `sh tests/run_http.sh` passed 18 in 5.837 seconds. All 58 passed with zero failures, errors or skips. The HTTP total includes 11 prior methods and seven new methods. Leave DMS_PUBLIC_ORIGIN unset when running the baseline. See the [change record](My-AI_DMS_HTTPS_Compatibility_Change.md#7-implementation-and-verification-record) for coverage, the sandbox retry and pending deployment checks.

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

Check each log independently. tests/runner.py discovers test_dms.py with Python socket auditing. HTTP tests in http_suite.py require their own runner. Both create temporary libraries under the copy's data directory. Do not run the interactive seeder against an existing library.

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
