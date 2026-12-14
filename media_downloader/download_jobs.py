"""In-memory record of the downloads this server process has run.

The connector keeps no store of its own: the record lives for the life of the
process and is bounded. It holds only the fields ``list_downloads`` returns. ``mediaLinkKey`` is the
SHA-256 of the downloaded file, the raw key of the media-library-link contract.
"""

from __future__ import annotations

import threading
import uuid
from collections import OrderedDict
from datetime import datetime, timezone
from typing import Any

MAX_JOBS = 1_000


class DownloadJobs:
    """Thread-safe, bounded job records; the oldest are dropped first."""

    def __init__(self, limit: int = MAX_JOBS) -> None:
        self._limit = limit
        self._jobs: OrderedDict[str, dict[str, Any]] = OrderedDict()
        self._lock = threading.Lock()

    def start(self, source_url: str) -> str:
        job_id = uuid.uuid4().hex
        record = {
            "id": job_id,
            "source_url": source_url,
            "status": "running",
            "error": None,
            "completedAt": None,
            "output_path": None,
            "mediaLinkKey": None,
        }
        with self._lock:
            self._jobs[job_id] = record
            while len(self._jobs) > self._limit:
                self._jobs.popitem(last=False)
        return job_id

    def finish(
        self,
        job_id: str,
        output_path: str | None,
        error: str | None = None,
        media_link_key: str | None = None,
    ) -> None:
        failed = error is not None or not output_path
        with self._lock:
            record = self._jobs.get(job_id)
            if record is None:
                return
            record["status"] = "failed" if failed else "completed"
            record["error"] = (
                error or "Download failed or did not return a valid file path."
                if failed
                else None
            )
            record["completedAt"] = datetime.now(timezone.utc).isoformat()
            record["output_path"] = None if failed else output_path
            record["mediaLinkKey"] = None if failed else media_link_key

    def list(self) -> list[dict[str, Any]]:
        with self._lock:
            return [dict(record) for record in self._jobs.values()]


DOWNLOAD_JOBS = DownloadJobs()
