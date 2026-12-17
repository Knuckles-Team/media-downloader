"""CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA: the ephemeral-media policy.

Every download is mocked; nothing here reaches a real site or a real encoder.
The proving tests are the ones the governing test-spec names. The media never
enters long-lived storage: it lands under a scratch root, is reported with its
content path, sha256 digest and job id, and is deleted by the completion
signal, by its TTL, or by an overflow eviction — each deletion audited in text.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from unittest.mock import patch

import pytest

from media_downloader.ephemeral_media import (
    DEFAULT_TTL_SECONDS,
    EphemeralMediaError,
    EphemeralRegistry,
    release_media,
    set_registry,
)
from media_downloader.mcp_server import get_mcp_instance

pytestmark = pytest.mark.spec("CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001")

# A source that carries credential material and a fragment on purpose: the
# audit record must hold the public origin only.
USERINFO = "user" + ":" + "pw"
SOURCE = f"https://{USERINFO}@example.org/watch?v=1#t"
PUBLIC_ORIGIN = "https://example.org"


@pytest.fixture
def registry(tmp_path):
    """A controlled registry over a scratch root inside the test tmp dir."""
    reg = EphemeralRegistry(tmp_path / "scratch", audit_path=tmp_path / "audit.log")
    set_registry(reg)
    yield reg
    set_registry(None)


@pytest.mark.spec("CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001.1")
async def test_ephemeral_download_reports_the_digest_and_scratch_path(registry):
    """T-002: scratch path + sha256 digest + job id; no KG asset."""
    with patch("media_downloader.media_downloader.MediaDownloader") as mock_cls:
        instance = mock_cls.return_value

        def fake_download_all():
            target = Path(mock_cls.call_args.kwargs["download_directory"]) / "clip.mp4"
            target.write_bytes(b"ephemeral-bytes")
            return str(target)

        instance.download_all.side_effect = fake_download_all
        mcp, _, _, _ = get_mcp_instance(command_args=[])
        tool = await mcp.get_tool("media_downloader_download_media")
        result = await tool.fn(
            video_url=SOURCE,
            download_directory=".",
            audio_only=False,
            ephemeral=True,
            ctx=None,
        )

    assert result["status"] == "success"
    assert result["ephemeral"] is True
    content = Path(result["content_path"])
    # The download landed under the scratch root.
    assert content.is_relative_to(registry.scratch_root)
    assert content.exists()
    # The response carries the sha256 digest, the size and the job id...
    assert result["sha256"] == hashlib.sha256(b"ephemeral-bytes").hexdigest()
    assert result["size_bytes"] == len(b"ephemeral-bytes")
    assert result["job_id"]
    # ...and no knowledge-graph asset is returned.
    assert "kg_asset" not in result
    # Ephemeral mode never ingests: the downloader was built with ingestion off
    # under the scratch root.
    assert mock_cls.call_args.kwargs["ingest_to_kg"] is False
    assert mock_cls.call_args.kwargs["output_root"] == str(registry.scratch_root)

    # The registry holds the entry; its origin is the public origin only.
    entries = registry.entries()
    assert [entry["job_id"] for entry in entries] == [result["job_id"]]
    assert entries[0]["origin"] == PUBLIC_ORIGIN
    assert "pw" not in json.dumps(entries[0])

    # A failed download registers nothing.
    instance.download_all.side_effect = None
    instance.download_all.return_value = None
    failed = await tool.fn(
        video_url=SOURCE,
        download_directory=".",
        audio_only=False,
        ephemeral=True,
        ctx=None,
    )
    assert failed["status"] == "error"
    assert len(registry.entries()) == 1

    # The scratch root refuses a symbolic link...
    link = registry.scratch_root.parent / "scratch-link"
    link.symlink_to(registry.scratch_root)
    with pytest.raises(EphemeralMediaError) as excinfo:
        EphemeralRegistry(link)
    assert excinfo.value.code == "SCRATCH_UNSAFE"

    # ...and a path that escapes it is refused and never deleted.
    outside = registry.scratch_root.parent / "outside.mp4"
    outside.write_bytes(b"keep")
    with pytest.raises(EphemeralMediaError) as excinfo:
        registry.register(outside, SOURCE)
    assert excinfo.value.code == "SCRATCH_ESCAPE"
    assert outside.exists()


@pytest.mark.spec("CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001.1")
async def test_ephemeral_watch_manifest_reports_the_digest(registry):
    """T-003: the watch manifest carries the digest and the job id; ingestion off."""
    with patch("media_downloader.media_downloader.MediaDownloader") as mock_cls:
        instance = mock_cls.return_value

        def fake_watch(link, **kwargs):
            bundle = (
                Path(mock_cls.call_args.kwargs["download_directory"]) / "watch-abc123"
            )
            bundle.mkdir(parents=True, exist_ok=True)
            (bundle / "manifest.json").write_text('{"status": "partial"}')
            (bundle / "media.mp4").write_bytes(b"bundle-media")
            return {
                "status": "partial",
                "source_url": PUBLIC_ORIGIN,
                "bundle_dir": str(bundle),
                "media_file": "media.mp4",
                "captions": {"status": "missing"},
                "frames": {"count": 0},
            }

        instance.watch.side_effect = fake_watch
        mcp, _, _, _ = get_mcp_instance(command_args=[])
        tool = await mcp.get_tool("media_downloader_watch_media")
        result = await tool.fn(
            video_url=SOURCE,
            download_directory=".",
            max_frames=12,
            scene_threshold=0.4,
            subtitle_languages="en",
            ephemeral=True,
            ctx=None,
        )

    # The manifest carries the job id and the digest of the registered bundle.
    assert result["job_id"]
    assert result["digest"]
    entry = next(
        item for item in registry.entries() if item["job_id"] == result["job_id"]
    )
    bundle = Path(entry["path"])
    assert bundle.is_relative_to(registry.scratch_root)
    # The digest is the tree digest over the sorted member digests.
    expected = hashlib.sha256()
    for member in sorted(p for p in bundle.rglob("*") if p.is_file()):
        expected.update(member.relative_to(bundle).as_posix().encode("utf-8"))
        expected.update(hashlib.sha256(member.read_bytes()).hexdigest().encode("ascii"))
    assert result["digest"] == expected.hexdigest()

    # Ingestion stays off: no kg asset, and the downloader was built with
    # ingestion off under the scratch root.
    assert "kg_asset" not in result
    assert mock_cls.call_args.kwargs["ingest_to_kg"] is False
    assert mock_cls.call_args.kwargs["output_root"] == str(registry.scratch_root)


@pytest.mark.spec("CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001.2")
def test_release_media_deletes_the_file_and_writes_the_audit_record(registry):
    """T-004: the file is gone; one audit line names job, origin, digest, size, times, trigger."""
    media = registry.scratch_root / "clip.mp4"
    media.write_bytes(b"x" * 100)
    entry = registry.register(media, SOURCE, now=1000.0)

    record = release_media(entry.job_id, now=1500.0)
    assert record["trigger"] == "release"
    assert record["job_id"] == entry.job_id

    # The media file is gone.
    assert not media.exists()
    # One audit line names the job, the origin, the digest, the size, both
    # timestamps and the trigger — and holds no credential material.
    records = registry.audit_records()
    assert len(records) == 1
    assert records[0]["job_id"] == entry.job_id
    assert records[0]["origin"] == PUBLIC_ORIGIN
    assert records[0]["digest"] == entry.digest
    assert records[0]["size_bytes"] == 100
    assert records[0]["registered_at"] == 1000.0
    assert records[0]["deleted_at"] == 1500.0
    assert records[0]["trigger"] == "release"
    assert "pw" not in json.dumps(records[0])

    # A second release is refused: nothing deletes twice.
    with pytest.raises(EphemeralMediaError) as excinfo:
        release_media(entry.job_id)
    assert excinfo.value.code == "NOT_FOUND"
    assert len(registry.audit_records()) == 1

    # A job the registry does not hold is refused and deletes nothing.
    other = registry.scratch_root / "other.mp4"
    other.write_bytes(b"keep")
    with pytest.raises(EphemeralMediaError) as excinfo:
        release_media("no-such-job")
    assert excinfo.value.code == "NOT_FOUND"
    assert other.exists()
    assert len(registry.audit_records()) == 1


@pytest.mark.spec("CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001.2")
async def test_release_media_tool_refuses_an_unknown_job(registry):
    """The served completion signal carries the same typed refusal."""
    mcp, _, _, _ = get_mcp_instance(command_args=[])
    tool = await mcp.get_tool("media_downloader_release_media")
    refused = await tool.fn(job_id="no-such-job", ctx=None)
    assert refused["status"] == "error"
    assert refused["code"] == "NOT_FOUND"
    assert registry.audit_records() == []


@pytest.mark.spec("CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001.3")
def test_sweep_deletes_expired_entries_and_audits_them(tmp_path):
    """T-005: an expired entry is deleted with a ttl record; overflow evicts the oldest."""
    registry = EphemeralRegistry(
        tmp_path / "scratch",
        audit_path=tmp_path / "audit.log",
        ttl_seconds=100,
        limit=3,
    )
    now = 1_000_000.0
    expired = registry.scratch_root / "expired.mp4"
    expired.write_bytes(b"old")
    fresh = registry.scratch_root / "fresh.mp4"
    fresh.write_bytes(b"new")
    old_entry = registry.register(expired, SOURCE, job_id="old", now=now)
    registry.register(fresh, SOURCE, job_id="new", now=now + 50, ttl_seconds=10_000)
    assert old_entry.expires_at == now + 100

    records = registry.sweep(now=now + 120)
    # An expired entry is deleted with a ttl audit record...
    assert [record["job_id"] for record in records] == ["old"]
    assert records[0]["trigger"] == "ttl"
    assert not expired.exists()
    # ...and the unexpired entry survives.
    assert fresh.exists()

    # A second sweep finds nothing expired.
    assert registry.sweep(now=now + 121) == []

    # A sweep that meets an already-deleted file treats it as deleted and
    # still writes the audit record.
    gone = registry.scratch_root / "gone.mp4"
    gone.write_bytes(b"x")
    registry.register(gone, SOURCE, job_id="gone", now=now + 120, ttl_seconds=1)
    gone.unlink()
    records = registry.sweep(now=now + 200)
    assert [record["job_id"] for record in records] == ["gone"]
    assert records[0]["status"] == "deleted"

    # A non-numeric TTL falls back to the default (86400).
    loose = EphemeralRegistry(
        tmp_path / "loose",
        audit_path=tmp_path / "loose-audit.log",
        ttl_seconds="not-a-number",
    )
    assert loose.ttl_seconds == DEFAULT_TTL_SECONDS
    item = loose.scratch_root / "item.mp4"
    item.write_bytes(b"x")
    entry = loose.register(item, SOURCE, now=now)
    assert entry.expires_at == now + DEFAULT_TTL_SECONDS
    assert loose.sweep(now=now + DEFAULT_TTL_SECONDS - 1) == []
    assert [r["job_id"] for r in loose.sweep(now=now + DEFAULT_TTL_SECONDS)] == [
        entry.job_id
    ]

    # An overflow evicts the oldest entry first, with an eviction record.
    small = EphemeralRegistry(
        tmp_path / "small",
        audit_path=tmp_path / "small-audit.log",
        ttl_seconds=100,
        limit=2,
    )
    first = small.scratch_root / "a.mp4"
    second = small.scratch_root / "b.mp4"
    third = small.scratch_root / "c.mp4"
    for name in (first, second, third):
        name.write_bytes(b"x")
    small.register(first, SOURCE, job_id="a", now=now)
    small.register(second, SOURCE, job_id="b", now=now)
    small.register(third, SOURCE, job_id="c", now=now)
    evictions = [
        record for record in small.audit_records() if record["trigger"] == "eviction"
    ]
    assert [record["job_id"] for record in evictions] == ["a"]
    assert not first.exists()
    assert second.exists() and third.exists()


@pytest.mark.spec("CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001.4")
async def test_skills_and_tool_descriptions_state_the_ephemeral_contract():
    """T-006: both watch skills and the three tool descriptions state it."""
    skills = Path(__file__).resolve().parents[1] / "media_downloader" / "skills"
    for name in ("media-watch", "media-downloader-video-watch"):
        text = (skills / name / "SKILL.md").read_text(encoding="utf-8")
        assert "delete-after-analysis" in text, name
        assert "media_downloader_release_media" in text, name

    mcp, _, _, _ = get_mcp_instance(command_args=[])
    for name in (
        "media_downloader_download_media",
        "media_downloader_watch_media",
        "media_downloader_build_watch_skill",
    ):
        tool = await mcp.get_tool(name)
        assert "delete-after-analysis" in (tool.description or ""), name
