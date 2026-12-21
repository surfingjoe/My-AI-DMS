# My-AI DMS — HTTPS Reverse-Proxy Compatibility

**Document version:** 0.1  
**Date:** 2026-12-20  
**Status:** Implemented in the working tree. Application tests passed. Review, publication and deployment acceptance pending.  
**Change identifier:** HTTPS-01

## 1. Purpose and reason for change

Enable the existing DMS web interface to operate behind an authorized HTTPS reverse proxy while retaining the security controls and independence of DMS v0.1.0.

During deployment on my-ai-eval, the browser reached Apache over HTTPS, authenticated, and received a DMS-generated response. DMS rejected the external hostname:

```text
Cannot load the registry
Use the configured loopback address and port.
```

The original loopback restriction is intentional and remains appropriate for direct local evaluation. The required enhancement is the ability to explicitly configure the public origin of the web interface without changing its loopback-only backend listener.

Reference: My-AI_DMS_Deployment_Evaluation_Record_2026-12-20.md, sections 4–6.

## 2. Bounded scope and responsibilities

| Component | Responsibility |
|---|---|
| DMS | Validate the authorized request hostname and origin, retain request-token protection, process document operations and provide the existing web interface |
| HTTPS reverse proxy | TLS termination, client authentication, network authorization and forwarding to the loopback backend |
| Deployment automation | Install released DMS, configure the authorized origin, and independently deploy and configure the proxy |
| User | Approve source changes and release, control document access and evaluate integration |

Apache is the selected deployment technology, not an application dependency. DMS must remain usable without Apache, any reverse proxy or AI components.

No changes to document storage, UUIDs, revision history, deletion/recovery, CLI, Python API, service account or access permissions are intended. No new Python packages, SSO, multi-user authorization, API redesign, KMS capabilities or infrastructure changes are included.

## 3. application configuration contract

An optional environment variable defines the single authorized external HTTPS origin:

```text
DMS_PUBLIC_ORIGIN=https://my-ai-eval.test:8675
```

This value is specific to the evaluation deployment; it must not be hardcoded into DMS. If the variable is unset, retain the existing local behavior using the numeric loopback hostname and actual backend port.

The configured value is an HTTPS origin, not a URL path. Support the canonical form `https://hostname[:port]`, including standard HTTPS without an explicit port. Validate it at startup; reject empty or malformed values, invalid ports, credentials, paths, query strings, fragments, control characters, and ambiguous values. A noncanonical default-port representation may be normalized to the browser's canonical origin or rejected with a clear startup error; document and test whichever policy is implemented. Do not accept a wildcard or a list of origins.

Evaluation configuration:

| Element | Value |
|---|---|
| Browser origin | https://my-ai-eval.test:8675 |
| Expected Host | my-ai-eval.test:8675 |
| DMS bind address | 127.0.0.1 |
| DMS backend port | 8766 |
| Proxy authentication | Existing Apache Basic Authentication, outside DMS |

## 4. Application requirements

The identifiers below are local to this change, not replacements for the existing DMS requirements or DV/HV identifiers.

| ID | Requirement |
|---|---|
| HTTPS-01-R1 | With no configured public origin, preserve the existing loopback-only HTTP behavior and validation rules. |
| HTTPS-01-R2 | With an authorized HTTPS public origin configured, accept browser requests carrying the corresponding Host value while continuing to bind the backend only to loopback. |
| HTTPS-01-R3 | Reject missing, duplicate, unexpected or malformed Host headers; no host acceptance based on arbitrary forwarding headers. |
| HTTPS-01-R4 | Require the existing Origin validation for state-changing requests against the explicitly configured origin, including scheme, hostname and effective port. Reject missing, duplicate, null or mismatched Origin values under the existing POST security policy. |
| HTTPS-01-R5 | Preserve existing request-token, deletion confirmation, request validation, response security headers and document integrity controls. A valid origin is not a substitute for a valid token. |
| HTTPS-01-R6 | Do not derive authority from Forwarded, X-Forwarded-Host, X-Forwarded-Proto or similar client-controllable fields. Such headers must not authorize an otherwise invalid request. |
| HTTPS-01-R7 | Fail startup clearly when a supplied public origin is invalid; do not silently fall back to permissive behavior. |
| HTTPS-01-R8 | Retain the existing relative navigation, forms and document links so that normal document operations use the browser's HTTPS origin. |
| HTTPS-01-R9 | Preserve existing DMS application dependencies, storage format, service interfaces and core behavior. |
| HTTPS-01-R10 | Document the generic reverse-proxy contract and remaining single-user/local-backend trust boundary. TLS and proxy authentication are not provided by DMS itself. |

The configured target origin is a trusted operator setting, not evidence of user identity. Other processes capable of reaching the loopback listener remain within the existing local trust boundary. The reverse proxy must preserve the original Host and Origin; do not rewrite them to circumvent DMS validation.

## 5. Verification plan

Use synthetic document fixtures in an isolated development library. Preserve all existing tests rather than altering their expectations to accommodate the new feature.

### Automated application verification

| Test | Expected outcome |
|---|---|
| HTTPS-01-V1: default mode | Existing loopback GET and POST behavior remains as previously verified. All prior core and HTTP regression tests pass (baseline 40 core and 11 HTTP methods). |
| HTTPS-01-V2: configured valid Host | GET registry, document and static routes through the loopback test server with the configured external Host succeed for healthy fixtures. |
| HTTPS-01-V3: invalid Host | Unexpected host, wrong port, missing Host and duplicate Host are rejected with the appropriate existing security response. |
| HTTPS-01-V4: valid POST | A valid configured Host, matching HTTPS Origin and correct request token permit the intended test document operation. |
| HTTPS-01-V5: invalid Origin | Missing, duplicate, null, wrong scheme, wrong hostname and wrong port are rejected; document contents and metadata remain unchanged. |
| HTTPS-01-V6: invalid token | Matching Host and Origin with absent or incorrect request token is rejected; protected state remains unchanged. |
| HTTPS-01-V7: forwarding headers | Spoofed Forwarded and X-Forwarded-* headers cannot override mismatched Host or Origin. |
| HTTPS-01-V8: invalid configuration | Empty, malformed, non-HTTPS, invalid port, path/query/fragment, credentials and ambiguous configured origins fail before binding the server. |
| HTTPS-01-V9: configuration portability | A second test hostname/port and canonical default HTTPS port demonstrate the setting is not hardcoded to the evaluation environment. |
| HTTPS-01-V10: unchanged listener | The application listens only on IPv4 loopback in both modes. |

Record exact commands, Python/SQLite versions, counts passed/failed/skipped and durations. The new HTTP suite should contain additional methods or clearly identified cases; report the actual test counts, not an assumed target total.

### Integration acceptance after publication and deployment

Separate from application regression tests:

1. Configure the deployed service with the approved value for DMS_PUBLIC_ORIGIN and retain backend port 8766.
2. Confirm the existing Apache site is active and that the browser trusts the TLS certificate without an exception.
3. Confirm unauthenticated requests are rejected and authorized requests can access the registry.
4. Perform registration, listing, retrieval, revision with revision note, reference, integrity check and recoverable deletion using synthetic test documents through HTTPS. Check original bytes, UUIDs and metadata.
5. Verify representative rejected requests do not modify document state. Confirm the backend remains inaccessible directly from the remote computer network.
6. Record the deployed source revision and evaluation result before considering deployment on my-ai.

No new storage features or changes to Apache are required merely to implement the proposed application feature.

## 6. Development and release procedure

Use the existing My-AI-DMS development repository, not the My-AI Ansible repository or the installed DMS runtime.

1. Implement the documented HTTPS compatibility requirements in the existing My-AI-DMS development repository.
2. Implement the smallest coherent change in the existing source and extend the automated tests. The operator should be able to review the ordinary Git diff.
3. Run the existing and new tests using a supported Python/SQLite environment (the Ubuntu evaluation development environment if the Mac's system Python is insufficient). Do not modify the operational library or deployment checkout.
4. Update README, Integration-Interface, Security and relevant verification documentation. Describe support for generic HTTPS reverse proxies, not a mandatory Apache dependency. Add a changelog entry explaining why the change was needed and its compatibility impact.
5. Present the source diff, test evidence, limitations and documentation for review. Do not commit, push or change the release version until the user approves.
6. After approval, publish through the normal My-AI-DMS GitHub process. Deploy the published source independently of Apache and conduct HTTPS integration acceptance.

### Implementation task for Codex

> Implement the HTTPS compatibility enhancement in the My-AI-DMS development repository in accordance with this specification.
>
> Complete the application requirements in sections 3–4, execute and document the verification tests in section 5, and update the repository documentation as described in section 6.
>
> Present the implementation changes, verification results, and any outstanding limitations for my review before committing and publishing to GitHub.

## 7. Implementation and verification record

On 2026-12-20 Pacific time, the web server gained startup validation of one optional HTTPS origin before socket creation. The [configuration contract](Integration-Interface.md#browser-interface) uses lowercase ASCII DNS names and normalizes explicit port 443 away. The startup message prints the browser URL. Unset mode uses the actual assigned loopback port. Both modes compare complete Host and POST Origin header lists against single expected values. No forwarding fields participate. The Host error now refers to the configured hostname and port.

The listener, relative views, form token and deletion checks, response headers, storage and non-web interfaces remain unchanged. No dependency or infrastructure changes were made.

From the checkout root with DMS_PUBLIC_ORIGIN unset, both runners used `.venv/bin/python` (CPython 3.14.4, SQLite 3.46.1) and temporary synthetic libraries under data. Times are unittest elapsed seconds.

| Command | Methods passed | Failed | Errors | Skipped | Seconds | Local evidence under evidence/ |
|---|---:|---:|---:|---:|---:|---|
| `sh tests/run.sh` | 40 | 0 | 0 | 0 | 13.781 | runs/20261221T044553752737559Z |
| `sh tests/run_http.sh` | 18 | 0 | 0 | 0 | 5.837 | http-runs/20261221T044658214176201Z |

The initial sandboxed HTTP attempt (http-runs/20261221T044553753313883Z) denied socket creation. V8 passed, 17 methods encountered errors (19 error reports including subtests), zero failures or skips in 0.737 seconds. The table reports the complete unchanged rerun with loopback permission.

V1 uses the 40 core and 11 existing Browser methods. Seven additional PublicOrigin methods cover V2–V10. V2/V4/V10 share a route, edit and listener test. V3 checks Host rejection. V5–V7 compare history and stored bytes after rejected edits. V8 checks rejection before server construction. V9 exercises another hostname, a nonstandard port and both default-port forms. Both test classes check loopback binding.

These tests sent HTTP directly to loopback. No proxy, certificate, remote network isolation or deployed browser workflow was tested. The post-publication acceptance steps in section 5 remain open. No deployment or release approval is implied.

## 8. References

- My-AI_DMS_Deployment_Evaluation_Record_2026-12-20.md — observed evaluation behavior and separation of responsibilities.
- My-AI-DMS v0.1.0 repository documentation and test suite — application baseline.
- OWASP Cross-Site Request Forgery Prevention Cheat Sheet, “Identifying the Target Origin”: https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html
- Python URL parsing security guidance: https://docs.python.org/3.14/library/urllib.parse.html#url-parsing-security

| Revision | Date | Reason |
|---|---|---|
| 0.1 | 2026-12-20 | Propose the bounded application enhancement needed after observed HTTPS reverse-proxy connectivity; define security requirements, verification and normal development/release process. |
| Working tree | 2026-12-20 | Record implementation decisions, application verification and outstanding deployment acceptance. |
