# CONN-MEDIA-DOWNLOADER-CONNECTOR-CONTENT — Quickstart

Governing spec: [spec.md](spec.md).

## Scenario: the served surface reads through the package aggregator

Rows: `CONN-MEDIA-DOWNLOADER-CONNECTOR-CONTENT-R002`.

```bash
uv run --frozen --no-sync pytest tests/test_surface_aggregator.py
```

Expected: the served surface reads byte-identical through the
declaration module alone and through the aggregator's reachable
modules (planned: the owning change adds the test).
