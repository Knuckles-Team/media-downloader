"""CONN-MEDIA-DOWNLOADER-CONNECTOR-CONTENT-R007: each operation is served once, as a media_downloader_ tool."""

from __future__ import annotations

import json
from pathlib import Path

import anyio
import pytest
from fastmcp import Client
from scion_sdk.connector._serve import build_server

from media_downloader.connector_contracts import CONTRACTS, EFFECTS, LINKS

pytestmark = pytest.mark.spec("CONN-MEDIA-DOWNLOADER-CONNECTOR-CONTENT-R007")

PACKAGE = Path(__file__).resolve().parents[1] / "media_downloader"
REMOVED = (
    "media_downloader_download_video",
    "media_downloader_download_all",
    "media_downloader_watch",
    "download_media",
    "watch_media",
    "release_media",
    "list_downloads",
    "build_watch_skill",
    "list_watch_skills",
)


def _served() -> set[str]:
    async def listed() -> set[str]:
        _, mcp = build_server("media_downloader", command_args=["--transport", "stdio"])
        async with Client(mcp) as client:
            return {tool.name for tool in await client.list_tools()}

    return anyio.run(listed)


def test_only_the_media_downloader_tools_are_served() -> None:
    served = _served()
    assert not served & set(REMOVED)
    assert (
        sorted(name for name in served if not name.startswith("media_downloader_"))
        == []
    )
    assert {
        "media_downloader_download_media",
        "media_downloader_watch_media",
        "media_downloader_release_media",
    } <= served


def test_no_prompt_or_contract_names_a_removed_tool() -> None:
    named = {step.tool for contract in CONTRACTS for step in contract.steps}
    named |= {tool for link in LINKS for tool in link.tools}
    for prompt in sorted((PACKAGE / "prompts").glob("*.json")):
        named |= set(json.loads(prompt.read_text(encoding="utf-8"))["agent"]["tools"])
    assert sorted(named & set(REMOVED)) == []


def test_every_served_tool_declares_its_effect() -> None:
    assert sorted(_served() - set(EFFECTS)) == []
