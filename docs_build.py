#!/usr/bin/env python3
"""Build or serve Synthesizer's Zensical documentation site.

Markdown under docs/ and examples/ is written to read cleanly on GitHub with relative links
to examples/ and skills/. Before invoking Zensical, this script stages docs/ and examples/
into a temporary or gitignored build directory (.docs-build/):
- docs/README.md becomes index.md;
- examples/README.md becomes examples/index.md;
- each examples/<name>/README.md becomes examples/<name>/index.md with its review.yaml appended;
- links leaving docs/ (to examples/ or skills/) are rewritten to site pages or GitHub URLs.

Usage:
    uv run --group docs python docs_build.py build [--strict] [--output DIR]
    uv run --group docs python docs_build.py serve [--dev-addr localhost:8000]
"""

from __future__ import annotations

import argparse
import os
import posixpath
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

REPO = "https://github.com/neurostuff/synthesizer"
ROOT = Path(__file__).resolve().parent
DOCS = ROOT / "docs"
EXAMPLES = ROOT / "examples"
FONTS = ROOT / "skills/cbma-review/assets/review_page/fonts"
STAGE = ROOT / ".docs-build"
CONFIG = ROOT / "zensical.toml"
YAML_ANCHOR = "reviewyaml"

LINK = re.compile(r"\]\(([^)\s]+)\)")
FENCE = re.compile(r"(^```.*?^```)", re.S | re.M)


def _page_for(path: Path) -> tuple[str, str] | None:
    """Return (staged_uri, default_anchor) for a repository path published on the site."""
    try:
        rel = path.relative_to(DOCS).as_posix()
        return ("index.md" if rel == "README.md" else rel), ""
    except ValueError:
        pass
    if path in (EXAMPLES, EXAMPLES / "README.md"):
        return "examples/index.md", ""
    if path.parent == EXAMPLES and path.is_dir():
        return f"examples/{path.name}/index.md", ""
    if path.parent.parent == EXAMPLES and path.name == "README.md":
        return f"examples/{path.parent.name}/index.md", ""
    if path.parent.parent == EXAMPLES and path.name == "review.yaml":
        return f"examples/{path.parent.name}/index.md", YAML_ANCHOR
    return None


def _rewrite(text: str, source: Path, page_dir: str) -> str:
    def fix(m: re.Match[str]) -> str:
        target = m.group(1)
        if target.startswith("#") or re.match(r"[a-z][a-z0-9+.-]*:", target):
            return m.group(0)
        file, _, anchor = target.partition("#")
        path = Path(os.path.normpath(source.parent / file))
        hit = _page_for(path)
        if hit:
            uri, default = hit
            anchor = anchor or default
            rel = posixpath.relpath(uri, page_dir or ".")
        else:
            rel = f"{REPO}/{'tree' if path.is_dir() else 'blob'}/main/{path.relative_to(ROOT).as_posix()}"
        return f"]({rel}{'#' + anchor if anchor else ''})"

    parts = FENCE.split(text)
    return "".join(p if p.startswith("```") else LINK.sub(fix, p) for p in parts)


def _write_if_changed(dest: Path, content: str) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.read_text() == content:
        return
    dest.write_text(content)


def stage_docs(stage_dir: Path = STAGE) -> None:
    """Stage docs/ and examples/ into stage_dir without touching source files."""
    stage_dir.mkdir(parents=True, exist_ok=True)
    expected: set[Path] = set()

    # 1. Markdown pages from docs/
    for src in sorted(DOCS.rglob("*.md")):
        rel = src.relative_to(DOCS).as_posix()
        uri = "index.md" if rel == "README.md" else rel
        dest = stage_dir / uri
        expected.add(dest)
        _write_if_changed(dest, _rewrite(src.read_text(), src, posixpath.dirname(uri)))

    # 2. Non-markdown assets from docs/ (images, stylesheets, etc.)
    for src in sorted(DOCS.rglob("*")):
        if src.is_dir() or src.suffix == ".md":
            continue
        dest = stage_dir / src.relative_to(DOCS)
        expected.add(dest)
        dest.parent.mkdir(parents=True, exist_ok=True)
        if not dest.exists() or dest.stat().st_mtime_ns != src.stat().st_mtime_ns or dest.stat().st_size != src.stat().st_size:
            shutil.copy2(src, dest)

    # 2b. Bundled editorial fonts (Source Serif 4 + IBM Plex Sans, SIL OFL) shared with review_page
    if FONTS.is_dir():
        for src in sorted(FONTS.glob("*.woff2")):
            dest = stage_dir / "stylesheets/fonts" / src.name
            expected.add(dest)
            dest.parent.mkdir(parents=True, exist_ok=True)
            if not dest.exists() or dest.stat().st_mtime_ns != src.stat().st_mtime_ns or dest.stat().st_size != src.stat().st_size:
                shutil.copy2(src, dest)

    # 3. Example pages from examples/ (with review.yaml appended)
    ex_index_src = EXAMPLES / "README.md"
    ex_index_dest = stage_dir / "examples/index.md"
    expected.add(ex_index_dest)
    _write_if_changed(ex_index_dest, _rewrite(ex_index_src.read_text(), ex_index_src, "examples"))

    for readme in sorted(EXAMPLES.glob("*/README.md")):
        name = readme.parent.name
        uri = f"examples/{name}/index.md"
        dest = stage_dir / uri
        expected.add(dest)
        text = readme.read_text()
        spec = readme.parent / "review.yaml"
        if spec.exists():
            text = (
                text.rstrip()
                + "\n\n## `review.yaml`\n\n"
                + f"[Download]({REPO}/blob/main/{spec.relative_to(ROOT).as_posix()}) "
                + "or copy it from your clone of the package.\n\n"
                + "```yaml\n"
                + spec.read_text().rstrip()
                + "\n```\n"
            )
        _write_if_changed(dest, _rewrite(text, readme, f"examples/{name}"))

    # Remove stale files left from deleted source pages
    for existing in sorted(stage_dir.rglob("*"), reverse=True):
        if existing.is_file() and existing not in expected:
            existing.unlink()
        elif existing.is_dir() and not any(existing.iterdir()):
            existing.rmdir()


def _zensical_cmd() -> list[str]:
    exe = shutil.which("zensical")
    if exe:
        return [exe]
    return [sys.executable, "-m", "zensical"]


def _watch_sources(stage_dir: Path, stop: threading.Event) -> None:
    def snapshot() -> dict[Path, int]:
        out: dict[Path, int] = {}
        for root in (DOCS, EXAMPLES):
            for p in root.rglob("*"):
                if p.is_file():
                    try:
                        out[p] = p.stat().st_mtime_ns
                    except OSError:
                        pass
        return out

    prev = snapshot()
    while not stop.wait(0.5):
        curr = snapshot()
        if curr != prev:
            stage_docs(stage_dir)
            prev = curr


def cmd_build(strict: bool = False, output: Path | None = None, clean: bool = True) -> int:
    if output is None:
        stage_docs(STAGE)
        cmd = [*_zensical_cmd(), "build", "-f", str(CONFIG)]
        if clean:
            cmd.append("--clean")
        if strict:
            cmd.append("--strict")
        return subprocess.run(cmd, cwd=ROOT).returncode

    # Build into a temp project root (Zensical requires docs_dir/site_dir inside project root),
    # then copy the built site to `output`.
    with tempfile.TemporaryDirectory(prefix="synthesizer_docs_") as td:
        td_path = Path(td)
        stage_dir = td_path / "docs"
        built_site = td_path / "site"
        stage_docs(stage_dir)
        cfg_text = CONFIG.read_text()
        cfg_text = re.sub(r'^docs_dir\s*=.*$', 'docs_dir = "docs"', cfg_text, flags=re.M)
        cfg_text = re.sub(r'^site_dir\s*=.*$', 'site_dir = "site"', cfg_text, flags=re.M)
        tmp_cfg = td_path / "zensical.toml"
        tmp_cfg.write_text(cfg_text)
        cmd = [*_zensical_cmd(), "build", "-f", str(tmp_cfg), "--clean"]
        if strict:
            cmd.append("--strict")
        rc = subprocess.run(cmd, cwd=td_path).returncode
        if rc != 0:
            return rc
        out = output.resolve()
        if out.exists():
            shutil.rmtree(out)
        shutil.copytree(built_site, out)
        return 0


def cmd_serve(dev_addr: str | None = None, open_browser: bool = False) -> int:
    stage_docs(STAGE)
    stop = threading.Event()
    watcher = threading.Thread(target=_watch_sources, args=(STAGE, stop), daemon=True)
    watcher.start()
    try:
        cmd = [*_zensical_cmd(), "serve", "-f", str(CONFIG)]
        if dev_addr:
            cmd += ["-a", dev_addr]
        if open_browser:
            cmd.append("--open")
        return subprocess.run(cmd, cwd=ROOT).returncode
    finally:
        stop.set()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Build or serve Synthesizer's Zensical documentation site.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    b = sub.add_parser("build", help="stage docs and build the static site")
    b.add_argument("--strict", "-s", action="store_true", help="fail on any build warning")
    b.add_argument("--output", "-o", type=Path, default=None, help="output directory (default: site/)")
    b.add_argument("--no-clean", action="store_true", help="keep Zensical cache")

    s = sub.add_parser("serve", help="stage docs, watch for edits, and serve with live reload")
    s.add_argument("--dev-addr", "-a", default=None, help="host:port (default: localhost:8000)")
    s.add_argument("--open", action="store_true", help="open preview in default browser")

    sub.add_parser("stage", help="stage docs/ and examples/ into .docs-build/ only")

    args = ap.parse_args(argv)
    if args.cmd == "stage":
        stage_docs(STAGE)
        return 0
    if args.cmd == "build":
        return cmd_build(strict=args.strict, output=args.output, clean=not args.no_clean)
    return cmd_serve(dev_addr=args.dev_addr, open_browser=args.open)


if __name__ == "__main__":
    raise SystemExit(main())
