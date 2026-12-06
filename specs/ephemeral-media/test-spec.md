# CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA — Test specification

Governing spec: [spec.md](spec.md).

| Test ID | Requirement | Proving test | Expected observation |
|---|---|---|---|
| T-001 | `CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001` | covered by the child rows | The policy is delivered when every child row is delivered and proven. |
| T-002 | `CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001.1` | `tests/test_ephemeral_media.py::test_ephemeral_download_reports_the_digest_and_scratch_path` (planned) | The response carries the scratch path, the sha256 digest and the job id. No knowledge-graph asset is returned. |
| T-003 | `CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001.1` | `tests/test_ephemeral_media.py::test_ephemeral_watch_manifest_reports_the_digest` (planned) | The watch manifest carries the digest and the job id. Ingestion stays off. |
| T-004 | `CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001.2` | `tests/test_ephemeral_media.py::test_release_media_deletes_the_file_and_writes_the_audit_record` (planned) | The media file is gone. One audit line names the job, the origin, the digest, both times and the trigger. |
| T-005 | `CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001.3` | `tests/test_ephemeral_media.py::test_sweep_deletes_expired_entries_and_audits_them` (planned) | An expired entry is deleted with a `ttl` record. An overflow evicts the oldest with an `eviction` record. |
| T-006 | `CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001.4` | `tests/test_ephemeral_media.py::test_skills_and_tool_descriptions_state_the_ephemeral_contract` (planned) | Both watch skills and the three tool descriptions state delete-after-analysis. |

## Failure modes

| Row | Invalid input | Missing dependency | Concurrency or race | Partial failure | Retry and idempotency | Timeout or limit | Authz boundary | Upgrade, migration, rollback |
|---|---|---|---|---|---|---|---|---|
| `CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001.1` | `CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001.1` refuses a symbolic-link or escaping scratch root | n/a: the registry module has no prerequisite row | `CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001.3` bounds and locks the registry | `CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001.1` registers nothing for a failed download | n/a: a repeated download creates a fresh job and entry | `CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001.3` caps the registry at 1000 entries | n/a: the tool surface carries the SDK auth; the row adds no auth | n/a: the registry is in-memory; nothing migrates |
| `CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001.2` | `CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001.2` refuses an unknown job with NOT_FOUND | `CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001.1` fills the registry the release consumes | `CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001.3` locks the registry against a concurrent sweep | `CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001.2` refuses a job a sweep already deleted | `CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001.2` refuses a second release; nothing deletes twice | n/a: deletion has no external timeout | n/a: the tool surface carries the SDK auth; the row adds no auth | n/a: the registry is in-memory; nothing migrates |
| `CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001.3` | `CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001.3` falls back to 86400 for a non-numeric TTL | `CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001.1` provides the entries the sweep reads | `CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001.3` serialises the sweep with the registry lock | `CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001.3` audits an already-deleted file as deleted | `CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001.3` finds nothing expired on a second sweep | `CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001.3` applies the TTL and the 1000-entry bound | n/a: the sweep runs in the connector process; no external call | n/a: the registry is in-memory; nothing migrates |
| `CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001.4` | n/a: the row edits text only | `CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001.1`, `CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001.2`, `CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001.3` make the contract real | n/a: text edits hold no runtime state | n/a: the test reads the shipped files | n/a: the edit is a one-shot text change | n/a: no runtime path | n/a: skill text carries no credential | n/a: packaged content ships with the package |

## Negative and boundary cases

Each proving test above includes the refusal or error case that its row names. A vendor outage or an unauthorised call must return the SDK typed error. An unknown job must be refused with NOT_FOUND and must delete nothing. A path outside the scratch root must be refused and never deleted. The audit record must hold no credential, query or fragment.

## Quality and release proof

Run `uv run pytest tests` and `pre-commit run --all-files` from the repository root. A planned test is added by the code change that lands the row.
