"""End-to-end tests over a temporary knowledge base, driven through the CLI."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
from typer.testing import CliRunner

from aimind.cli import app

runner = CliRunner()


def run(kb: Path, *args: str):
    return runner.invoke(app, ["--kb", str(kb), *args])


@pytest.fixture
def kb(tmp_path: Path) -> Path:
    kb_dir = tmp_path / "kb"
    result = run(kb_dir, "init")
    assert result.exit_code == 0, result.output
    return kb_dir


@pytest.fixture
def doc(tmp_path: Path) -> Path:
    path = tmp_path / "android-16k.md"
    path.write_text(
        "# Android 16KB page size migration\n\n"
        "Steps to migrate an app. ELF segments must be aligned to 16KB.\n",
        encoding="utf-8",
    )
    return path


def declare(kb: Path, *names: str):
    for name in names:
        result = run(kb, "tags", "declare", name)
        assert result.exit_code == 0, result.output


def ingest_doc(kb: Path, doc: Path) -> str:
    declare(kb, "android", "memory")
    result = run(
        kb,
        "add",
        str(doc),
        "--summary",
        "Steps to migrate an Android app to 16KB memory pages",
        "--keywords",
        "16k,page_size,memory_alignment",
        "--tags",
        "android,memory",
        "--collection",
        "google/android_handbook",
        "--json",
    )
    assert result.exit_code == 0, result.output
    payload = json.loads(result.output)
    assert payload["pass"] is True
    return payload["id"]


def test_init_creates_kb_skeleton(kb: Path):
    assert (kb / "AIMIND.md").is_file()
    assert (kb / ".git").is_dir()
    assert ".aimind/state/" in (kb / ".gitignore").read_text()


def test_add_gate_rejects_undeclared_tags(kb: Path, doc: Path):
    declare(kb, "android")
    result = run(
        kb,
        "add",
        str(doc),
        "--summary",
        "s",
        "--keywords",
        "16k",
        "--tags",
        "android,memory",
        "--json",
    )
    assert result.exit_code == 1
    payload = json.loads(result.output)
    rules = [p["rule"] for p in payload["problems"]]
    assert "tag-not-declared" in rules
    # fix loop: declare the missing tag, re-check the same resource
    declare(kb, "memory")
    result = run(kb, "check", payload["id"], "--json")
    assert result.exit_code == 0
    assert json.loads(result.output)["pass"] is True


def test_recall_three_tiers(kb: Path, doc: Path):
    rid = ingest_doc(kb, doc)

    # tier 1: collection locate (derived from tag, and explicit path prefix)
    for query in (["--tag", "android"], ["--collection", "android"], ["--collection", "google"]):
        result = run(kb, "recall", *query, "--json")
        assert result.exit_code == 0, result.output
        assert json.loads(result.output)["results"][0]["id"] == rid

    # tier 2: keyword hit on the card
    result = run(kb, "recall", "--keyword", "16k", "--json")
    assert json.loads(result.output)["results"][0]["matched"] == ["keyword:16k"]

    # tier 3: "elf" is only in the raw content, not on the card
    result = run(kb, "recall", "--keyword", "elf", "--json")
    assert json.loads(result.output)["results"] == []
    result = run(kb, "recall", "--keyword", "elf", "--scan", "--json")
    hits = json.loads(result.output)["results"]
    assert hits and hits[0]["matched"] == ["content:elf"]


def test_recall_requires_a_filter(kb: Path):
    assert run(kb, "recall").exit_code == 2


def test_edit_lands_new_knowledge_on_old_resource(kb: Path, tmp_path: Path):
    light = tmp_path / "light.md"
    light.write_text("Notes about light.", encoding="utf-8")
    declare(kb, "wave", "electromagnetic")
    result = run(
        kb,
        "add",
        str(light),
        "--summary",
        "What light is",
        "--keywords",
        "light",
        "--tags",
        "wave",
        "--json",
    )
    rid = json.loads(result.output)["id"]

    assert (
        json.loads(run(kb, "recall", "--tag", "electromagnetic", "--json").output)["results"] == []
    )
    assert run(kb, "edit", rid, "--add-tag", "electromagnetic").exit_code == 0
    hits = json.loads(run(kb, "recall", "--tag", "electromagnetic", "--json").output)["results"]
    assert [h["id"] for h in hits] == [rid]

    collections = json.loads(run(kb, "collections", "--json").output)["collections"]
    em = next(c for c in collections if c["name"] == "electromagnetic")
    assert em == {"name": "electromagnetic", "kind": "derived", "count": 1, "description": ""}


def test_declare_flags_near_duplicates(kb: Path):
    declare(kb, "has_wings")
    result = run(kb, "tags", "declare", "winged")
    assert result.exit_code == 2
    assert "has_wings" in result.output
    assert run(kb, "tags", "declare", "winged", "--force").exit_code == 0
    # distinct compound tags must NOT be flagged
    declare(kb, "unity_component", "godot_component")


def test_link_integrity(kb: Path, doc: Path):
    ingest_doc(kb, doc)
    assert run(kb, "link", "android", "nonexistent", "--type", "related").exit_code == 2
    assert run(kb, "link", "android", "memory", "--type", "related").exit_code == 0
    assert run(kb, "check").exit_code == 0

    # a dangling edge injected behind the tool's back is caught by the sweep
    rels_path = kb / "catalog" / "relationships.json"
    rels = json.loads(rels_path.read_text())
    rels.append({"src": "ghost", "dst": "android", "type": "related"})
    rels_path.write_text(json.dumps(rels))
    result = run(kb, "check", "--json")
    assert result.exit_code == 1
    assert any(p["rule"] == "relationship-endpoint" for p in json.loads(result.output)["problems"])


def test_hotness_sidecar_stays_out_of_git(kb: Path, doc: Path):
    rid = ingest_doc(kb, doc)
    run(kb, "recall", "--keyword", "16k")
    run(kb, "recall", "--keyword", "16k")
    hotness = json.loads((kb / ".aimind" / "state" / "hotness.json").read_text())
    assert hotness[rid] == 2
    status = subprocess.run(
        ["git", "-C", str(kb), "status", "--porcelain"], capture_output=True, text=True, check=True
    )
    assert status.stdout.strip() == ""


def test_cards_are_markdown_with_json_frontmatter(kb: Path, doc: Path):
    rid = ingest_doc(kb, doc)
    text = (kb / "cards" / f"{rid}.md").read_text()
    assert text.startswith("---\n")
    meta = json.loads(text.split("---")[1])
    assert meta["id"] == rid
    assert (kb / meta["pointer"]).is_file()  # raw file was imported into the KB
