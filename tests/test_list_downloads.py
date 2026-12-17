"""CONN-MEDIA-DOWNLOADER-COMPETENCY-OPERATIONS-R001: list_downloads returns the job fields."""

from __future__ import annotations

import asyncio
import hashlib
import importlib
from unittest.mock import patch

import pytest
from fastmcp import Client

from media_downloader.download_jobs import DownloadJobs
from media_downloader.media_downloader import MediaDownloader

pytestmark = pytest.mark.spec("CONN-MEDIA-DOWNLOADER-COMPETENCY-OPERATIONS-R001")

FIELDS = {
    "id",
    "source_url",
    "status",
    "error",
    "completedAt",
    "output_path",
    "mediaLinkKey",
}


def _server():
    module = importlib.import_module("media_downloader.mcp_server")

    with patch(
        "sys.argv", ["connector", "--transport", "stdio", "--auth-type", "none"]
    ):
        return module.get_mcp_instance()[0]


async def _list():
    async with Client(_server(), mode="legacy") as client:
        tool = next(
            t
            for t in await client.list_tools()
            if t.name == "media_downloader_list_downloads"
        )
        assert tool.annotations.readOnlyHint is True
        return (await client.call_tool("media_downloader_list_downloads", {})).data


def test_list_downloads_returns_the_documented_fields(tmp_path):
    jobs = DownloadJobs()
    media = tmp_path / "clip.mp4"
    media.write_text("x")

    class Fake(MediaDownloader):
        pass

    Fake.jobs = jobs
    downloader = Fake(
        links=["https://user:pw@example.org/ok?token=1", "https://example.org/bad"],
        output_root=str(tmp_path),
        download_directory=str(tmp_path),
        ingest_to_kg=False,
    )

    class SerialPool:
        def __init__(self, processes=None):
            pass

        def map(self, func, items):
            return [str(media) if "/ok" in item else None for item in items]

        def close(self):
            pass

        def join(self):
            pass

    with patch("media_downloader.media_downloader.Pool", SerialPool):
        downloader.download_all()

    with patch.object(MediaDownloader, "jobs", jobs):
        data = asyncio.run(_list())

    assert data["count"] == 2
    done, failed = data["downloads"]
    assert set(done) == FIELDS and set(failed) == FIELDS
    assert done["status"] == "completed"
    assert done["source_url"] == "https://example.org/ok"
    assert done["output_path"] == "clip.mp4"
    assert done["error"] is None and done["completedAt"]
    assert done["mediaLinkKey"] == hashlib.sha256(b"x").hexdigest()
    assert failed["mediaLinkKey"] is None
    assert failed["status"] == "failed"
    assert failed["error"] and failed["output_path"] is None and failed["completedAt"]


def test_job_records_are_bounded():
    jobs = DownloadJobs(limit=2)
    ids = [jobs.start(f"https://example.org/{n}") for n in range(3)]
    listed = [record["id"] for record in jobs.list()]
    assert listed == ids[1:]
