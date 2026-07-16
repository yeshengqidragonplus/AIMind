"""Typer entrypoint — thin; delegates to the engine.

Output is terse and machine-friendly: LLMs are the primary consumers. Retrieval
and inspection commands support --json; failures exit non-zero (1 = check
failed, 2 = usage/engine error).
"""

from __future__ import annotations

import json as jsonlib
from pathlib import Path
from typing import List, Optional

import typer

from . import config
from .engine import Engine, EngineError
from .store.fs_store import FsStore
from .validation import Problem

app = typer.Typer(
    add_completion=False,
    no_args_is_help=True,
    help="AIMind — a library card catalog for LLMs: tag resources, find them by collection + keyword.",
)
tags_app = typer.Typer(help="Inspect or grow the attribute vocabulary.")
app.add_typer(tags_app, name="tags")


@app.callback()
def _main(
    ctx: typer.Context,
    kb: Path = typer.Option(
        Path("."), "--kb", envvar="AIMIND_KB", help="Knowledge base directory."
    ),
):
    ctx.obj = kb


def _engine(ctx: typer.Context) -> Engine:
    return Engine(FsStore(ctx.obj))


def _split(value: str) -> list[str]:
    return [part.strip() for part in value.split(",") if part.strip()]


def _die(message: str) -> None:
    typer.echo(f"error: {message}")
    raise typer.Exit(2)


def _emit_check(problems: list[Problem], as_json: bool, rid: str | None = None) -> None:
    ok = not problems
    if as_json:
        payload: dict = {"pass": ok, "problems": [p.to_dict() for p in problems]}
        if rid is not None:
            payload["id"] = rid
        typer.echo(jsonlib.dumps(payload, ensure_ascii=False))
    else:
        for p in problems:
            typer.echo(f"FAIL [{p.scope}] {p.rule}: {p.message}")
        status = "pass" if ok else f"fail ({len(problems)} problems)"
        typer.echo(f"{rid + ': ' if rid else ''}{status}")
    raise typer.Exit(0 if ok else 1)


@app.command()
def init(ctx: typer.Context):
    """Create a knowledge base here (conventions file, catalog, git history)."""
    engine = _engine(ctx)
    engine.init_kb()
    typer.echo(f"initialized knowledge base: {engine.store.root}")


@app.command()
def add(
    ctx: typer.Context,
    file: Path = typer.Argument(..., exists=True, dir_okay=False, readable=True),
    summary: str = typer.Option(..., "--summary", help="LLM-written abstract."),
    keywords: str = typer.Option("", "--keywords", help="Comma-separated salient terms."),
    tags: str = typer.Option("", "--tags", help="Comma-separated attribute tags."),
    collection: Optional[List[str]] = typer.Option(
        None, "--collection", help="Explicit collection path (repeatable)."
    ),
    source: str = typer.Option("", "--source", help="Provenance."),
    json_out: bool = typer.Option(False, "--json"),
):
    """Ingest a resource: import the file, write its card, run the check gate."""
    try:
        rid, problems = _engine(ctx).add(
            file,
            summary=summary,
            keywords=_split(keywords),
            tags=_split(tags),
            collections=collection or [],
            source=source,
        )
    except EngineError as exc:
        _die(str(exc))
    _emit_check(problems, json_out, rid=rid)


@app.command()
def edit(
    ctx: typer.Context,
    rid: str = typer.Argument(..., metavar="ID"),
    add_tag: Optional[List[str]] = typer.Option(None, "--add-tag"),
    rm_tag: Optional[List[str]] = typer.Option(None, "--rm-tag"),
    summary: Optional[str] = typer.Option(None, "--summary"),
    keywords: Optional[str] = typer.Option(
        None, "--keywords", help="Replace keywords (comma-separated)."
    ),
    add_collection: Optional[List[str]] = typer.Option(None, "--add-collection"),
    rm_collection: Optional[List[str]] = typer.Option(None, "--rm-collection"),
    source: Optional[str] = typer.Option(None, "--source"),
    json_out: bool = typer.Option(False, "--json"),
):
    """Update an existing card — how new knowledge lands on old resources."""
    try:
        problems = _engine(ctx).edit(
            rid,
            add_tags=add_tag or [],
            rm_tags=rm_tag or [],
            summary=summary,
            keywords=_split(keywords) if keywords is not None else None,
            add_collections=add_collection or [],
            rm_collections=rm_collection or [],
            source=source,
        )
    except EngineError as exc:
        _die(str(exc))
    _emit_check(problems, json_out, rid=rid)


@app.command()
def recall(
    ctx: typer.Context,
    collection: Optional[List[str]] = typer.Option(
        None, "--collection", help="Narrow to a collection (path prefix matches)."
    ),
    tag: Optional[List[str]] = typer.Option(
        None, "--tag", help="Require a tag (repeat for intersection)."
    ),
    keyword: Optional[List[str]] = typer.Option(
        None, "--keyword", help="Match against card summary/keywords."
    ),
    scan: bool = typer.Option(False, "--scan", help="Tier-3 fallback: also scan raw text content."),
    k: int = typer.Option(config.DEFAULT_K, "--k", "-k"),
    json_out: bool = typer.Option(False, "--json"),
):
    """3-tier retrieval: collections → keywords on cards → full-content scan."""
    if not (collection or tag or keyword):
        _die("give at least one of --collection / --tag / --keyword")
    try:
        hits = _engine(ctx).recall(
            collections=collection or [],
            tags=tag or [],
            keywords=keyword or [],
            scan=scan,
            k=k,
        )
    except EngineError as exc:
        _die(str(exc))
    if json_out:
        typer.echo(jsonlib.dumps({"results": [h.to_dict() for h in hits]}, ensure_ascii=False))
    else:
        for hit in hits:
            typer.echo(
                f"{hit.card.id}\tscore={hit.score:g}\t{hit.card.pointer}\t{hit.card.summary}"
            )
        typer.echo(f"{len(hits)} result(s)")


@app.command()
def check(
    ctx: typer.Context,
    rid: Optional[str] = typer.Argument(None, metavar="[ID]"),
    json_out: bool = typer.Option(False, "--json"),
):
    """Validate one resource (the "done" gate), or the whole catalog if no ID."""
    try:
        problems = _engine(ctx).check(rid)
    except EngineError as exc:
        _die(str(exc))
    _emit_check(problems, json_out, rid=rid)


@app.command()
def lint(ctx: typer.Context, json_out: bool = typer.Option(False, "--json")):
    """Alias for `check` with no ID: run every rule over the whole catalog."""
    try:
        problems = _engine(ctx).check(None)
    except EngineError as exc:
        _die(str(exc))
    _emit_check(problems, json_out)


@app.command()
def collections(ctx: typer.Context, json_out: bool = typer.Option(False, "--json")):
    """List collections (derived from tags + explicit paths) and relationships."""
    try:
        data = _engine(ctx).collections_list()
    except EngineError as exc:
        _die(str(exc))
    if json_out:
        typer.echo(jsonlib.dumps(data, ensure_ascii=False))
    else:
        for coll in data["collections"]:
            typer.echo(f"{coll['name']}\t{coll['kind']}\t{coll['count']}\t{coll['description']}")
        for rel in data["relationships"]:
            typer.echo(f"{rel['src']} -[{rel['type']}]-> {rel['dst']}")


@app.command()
def link(
    ctx: typer.Context,
    src: str = typer.Argument(...),
    dst: str = typer.Argument(...),
    type_: str = typer.Option(
        ..., "--type", help="hierarchy | correspondence | derived-from | related"
    ),
):
    """Create a typed relationship between collections/resources."""
    try:
        _engine(ctx).link(src, dst, type_)
    except EngineError as exc:
        _die(str(exc))
    typer.echo(f"linked {src} -[{type_}]-> {dst}")


@tags_app.callback(invoke_without_command=True)
def tags_main(ctx: typer.Context, json_out: bool = typer.Option(False, "--json")):
    """List the attribute vocabulary with usage counts."""
    if ctx.invoked_subcommand is not None:
        return
    try:
        entries = Engine(FsStore(ctx.obj)).tags_list()
    except EngineError as exc:
        _die(str(exc))
    if json_out:
        typer.echo(jsonlib.dumps({"tags": entries}, ensure_ascii=False))
    else:
        for entry in entries:
            synonyms = f" ({', '.join(entry['synonyms'])})" if entry["synonyms"] else ""
            typer.echo(f"{entry['name']}\t{entry['count']}\t{entry['description']}{synonyms}")


@tags_app.command()
def declare(
    ctx: typer.Context,
    name: str = typer.Argument(...),
    desc: str = typer.Option("", "--desc"),
    synonym: Optional[List[str]] = typer.Option(None, "--synonym"),
    force: bool = typer.Option(False, "--force", help="Declare even if a near-duplicate exists."),
):
    """Declare a new canonical tag — the explicit declaration `check` demands."""
    try:
        Engine(FsStore(ctx.obj)).declare_tag(
            name, description=desc, synonyms=synonym or [], force=force
        )
    except EngineError as exc:
        _die(str(exc))
    typer.echo(f"declared {name}")
