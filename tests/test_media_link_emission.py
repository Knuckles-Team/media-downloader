"""CONN-MEDIA-DOWNLOADER-R003: the download list carries the media-library-link key edge."""

from __future__ import annotations

import asyncio
import hashlib
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from scion_sdk.ingest import ContractSource
from scion_sdk.ingest.live_declaration import load_declaration
from scion_sdk.ingest.source_sync import SourceCheckpointState, SourceSyncRunner
from scion_sdk.links import (
    declaration_problem,
    get_contract,
    key_node_id,
    normalize_key,
)

from media_downloader.download_jobs import DownloadJobs
from media_downloader.media_downloader import MediaDownloader

pytestmark = pytest.mark.spec("CONN-MEDIA-DOWNLOADER-R003")

CONTRACT_NAME = "media-library-link"


class _Session:
    def __init__(self, downloads: list[dict[str, Any]]) -> None:
        self._downloads = downloads

    async def call_tool(self, name: str, arguments: Any) -> Any:
        assert name == "media_downloader_list_downloads"
        return {"status": "success", "downloads": self._downloads}

    async def tool_is_read_only(self, name: str) -> bool:
        return True


class _Ingest:
    def __init__(self) -> None:
        self.changes: list[Any] = []

    async def submit(self, binding: Any, changes: Any) -> Any:
        self.changes.append(changes)
        return SimpleNamespace(batch_digest="d" * 64)


class _Checkpoints:
    async def load(self, connector: str, source_id: str) -> Any:
        return SourceCheckpointState(connector=connector, source_id=source_id), 0

    async def store(self, state: Any, version: int) -> int:
        return version + 1


def _spec() -> Any:
    declaration = load_declaration("media_downloader")
    return next(s for s in declaration.sources if s.source_id == "media-downloads")


def _sync(downloads: list[dict[str, Any]]) -> tuple[Any, Any]:
    ingest = _Ingest()
    runner = SourceSyncRunner(
        connector="media-downloader-mcp",
        server="media-downloader-mcp",
        session=_Session(downloads),
        ingest=ingest,
        checkpoints=_Checkpoints(),
        contract=ContractSource(digest="0" * 64),
    )
    report = asyncio.run(runner.sync(_spec(), mode="full"))
    return report, ingest


def _download(job_id: str, key: Any) -> dict[str, Any]:
    return {"id": job_id, "status": "completed", "mediaLinkKey": key}


def test_the_declared_edge_names_the_contract_and_the_peer_role() -> None:
    spec = _spec()
    (edge,) = spec.edges
    assert (edge.contract, edge.role, edge.relationship) == (
        CONTRACT_NAME,
        "peer",
        "hasLinkKey",
    )
    assert declaration_problem(CONTRACT_NAME, "peer", spec.record_type) is None


def test_a_finished_download_records_the_digest_of_its_file(tmp_path: Path) -> None:
    media = tmp_path / "clip.mp4"
    media.write_bytes(b"frames")
    jobs = DownloadJobs()

    class Fake(MediaDownloader):
        pass

    Fake.jobs = jobs
    downloader = Fake(
        links=[], output_root=str(tmp_path), download_directory=str(tmp_path)
    )
    done, gone = (
        jobs.start("https://example.org/a"),
        jobs.start("https://example.org/b"),
    )
    downloader._end_job(done, str(media))
    downloader._end_job(gone, None)
    ok, failed = jobs.list()
    assert ok["mediaLinkKey"] == hashlib.sha256(b"frames").hexdigest()
    assert failed["mediaLinkKey"] is None


def test_a_download_carries_the_key_the_contract_mints() -> None:
    digest = hashlib.sha256(b"frames").hexdigest()
    report, ingest = _sync([_download("j1", digest)])
    contract = get_contract(CONTRACT_NAME)
    node = key_node_id(contract, normalize_key(contract, digest))
    (changes,) = ingest.changes
    assert [(r.source.id, r.target, r.relationship) for r in changes.relationships] == [
        ("j1", node, "hasLinkKey")
    ]
    key_nodes = {e.id: e for e in changes.entities if e.node_type == "LinkKey"}
    assert key_nodes[node].properties == {
        "contract": CONTRACT_NAME,
        "key": f"media:{digest}",
    }
    assert report.link_refusals == 0


def test_upper_case_digests_reach_the_same_key_node() -> None:
    digest = hashlib.sha256(b"frames").hexdigest()
    _, ingest = _sync([_download("j1", digest), _download("j2", digest.upper())])
    (changes,) = ingest.changes
    assert len({r.target for r in changes.relationships}) == 1
    assert len(changes.relationships) == 2


def test_a_failed_download_takes_no_key() -> None:
    report, ingest = _sync([_download("j1", None)])
    (changes,) = ingest.changes
    assert changes.relationships == ()
    assert report.link_refusals == 0


def test_an_unusable_key_is_refused_for_that_edge_only() -> None:
    digest = hashlib.sha256(b"frames").hexdigest()
    report, ingest = _sync([_download("j1", digest), _download("j2", "not-a-digest")])
    assert report.state == "completed"
    assert report.link_refusals == 1
    assert [s.record_id for s in report.link_refusal_samples] == ["j2"]
    assert report.link_refusal_samples[0].code == "LINK_KEY_INVALID"
    (changes,) = ingest.changes
    assert {r.source.id for r in changes.relationships} == {"j1"}
    assert {e.id for e in changes.entities if e.node_type == "MediaArtifact"} == {
        "j1",
        "j2",
    }


def test_the_served_resource_carries_the_contract_edge() -> None:
    import json

    from fastmcp import Client
    from scion_sdk.connector import build_server

    _, mcp = build_server("media_downloader", command_args=[])

    async def read() -> Any:
        async with Client(mcp) as client:
            return json.loads(
                (await client.read_resource("connector://resources"))[0].text
            )

    served = asyncio.run(read())
    source = next(s for s in served["sources"] if s["source_id"] == "media-downloads")
    (edge,) = source["edges"]
    assert (edge["contract"], edge["role"], edge["relationship"]) == (
        CONTRACT_NAME,
        "peer",
        "hasLinkKey",
    )
