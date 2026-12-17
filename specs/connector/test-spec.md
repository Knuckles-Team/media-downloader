# CONN-MEDIA-DOWNLOADER — Test specification

Governing spec: [spec.md](spec.md).

| Test ID | Requirement | Proving test | Expected observation |
|---|---|---|---|
| T-001 | `CONN-MEDIA-DOWNLOADER-R001` | covered by the child rows | `test_get_channel_videos_returns_links` in `tests/test_coverage_booster.py` must show two returned links for `limit=2`, equal to `self.links`. |
| T-002 | `CONN-MEDIA-DOWNLOADER-R001.1` | `tests/test_coverage_booster.py::test_get_channel_videos_reads_embedded_video_ids` | `test_get_channel_videos_reads_embedded_video_ids` in `tests/test_coverage_booster.py` must show two unique watch links for `limit=2`. |

## Negative and boundary cases

Each proving test above includes the refusal or error case that its row names. A vendor outage or an unauthorised call must return the SDK typed error.

## Quality and release proof

Run `uv run pytest tests` and `pre-commit run --all-files` from the repository root. A planned test is added by the code change that lands the row.

## Row test entries

- `CONN-MEDIA-DOWNLOADER-R002`: `tests/test_scion_sdk_served.py::test_the_installed_scion_sdk_satisfies_every_declared_requirement` — reads every scion-sdk requirement from pyproject.toml, asserts the installed scion-sdk satisfies each, and drives the SDK RefusalError the served refusals ride on.
- `CONN-MEDIA-DOWNLOADER-R003`: `tests/test_media_link_emission.py::test_a_download_carries_the_key_the_contract_mints` — syncs download jobs through the SDK source sync and asserts the edge, the shared key node, the digest case folding, the absent key of a failed download, the digest recorded for a finished file and the per-edge refusal of an unusable key.

## Failure modes

| Row | Invalid input | Missing dependency | Concurrency or race | Partial failure | Retry and idempotency | Timeout or limit | Authz boundary | Upgrade, migration, rollback |
|---|---|---|---|---|---|---|---|---|
| `CONN-MEDIA-DOWNLOADER-R002` | n/a: the row reads a manifest and the installed distribution, it takes no input | n/a: the dependency set is fixed by pyproject.toml | n/a: resolution is single-threaded at build time | n/a: an unsatisfied requirement fails the bound test whole | n/a: reading them is a pure read | n/a: no I/O beyond the local files | n/a: the row holds no credential | `CONN-MEDIA-DOWNLOADER-R002` (the bound test fails when the installed scion-sdk leaves a declared range) |
| `CONN-MEDIA-DOWNLOADER-R003` | n/a: the row reads one job record of the download list | n/a: the contract registry ships in the SDK | n/a: a sync reads each record once and keeps no shared state | `CONN-MEDIA-DOWNLOADER-R003` (a refused key leaves the record and its other edges in the batch) | n/a: the key is a pure function of the file content, so a replay mints the same node | n/a: the digest is computed once when the job ends | n/a: the row holds no credential | n/a: the key field is additive and the edge is removed with the declaration |
