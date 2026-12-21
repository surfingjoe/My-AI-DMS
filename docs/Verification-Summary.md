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
