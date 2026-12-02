"""MkDocs hooks for the documentation site (mkdocs.yml).

The Markdown under docs/ and examples/ is written to read correctly on GitHub, with relative
links to the examples and the skills. The site publishes only docs/, so at build time:
- each examples/<name>/README.md becomes a page, examples/<name>/index.md, with its
  review.yaml shown at the end; examples/README.md becomes examples/index.md;
- a link to an example (its folder, README or review.yaml) points at that page;
- a link to anything else outside docs/ (the skills, the package's README) points at the
  file on GitHub.
Nothing on disk changes.
"""

from __future__ import annotations

import os
import posixpath
import re
from pathlib import Path

from mkdocs.structure.files import File

REPO = "https://github.com/neurostuff/ns-compose-skills"
ROOT = Path(__file__).resolve().parent
EXAMPLES = ROOT / "examples"
YAML_ANCHOR = "reviewyaml"          # the slug of the "`review.yaml`" heading added to each example

LINK = re.compile(r"\]\(([^)\s]+)\)")
FENCE = re.compile(r"(^```.*?^```)", re.S | re.M)

_docs = ROOT / "docs"
_sources: dict[str, Path] = {}      # src_uri of a generated page -> the file it comes from


def on_config(config):
    global _docs
    _docs = Path(config["docs_dir"]).resolve()
    return config


def _example_pages():
    yield "examples/index.md", EXAMPLES / "README.md", None
    for readme in sorted(EXAMPLES.glob("*/README.md")):
        yield f"examples/{readme.parent.name}/index.md", readme, readme.parent / "review.yaml"


def on_files(files, config):
    for uri, readme, spec in _example_pages():
        text = readme.read_text()
        if spec is not None and spec.exists():
            text = (text.rstrip() + "\n\n## `review.yaml`\n\n"
                    f"[Download]({REPO}/blob/main/{spec.relative_to(ROOT).as_posix()}) "
                    "or copy it from your clone of the package.\n\n"
                    "```yaml\n" + spec.read_text().rstrip() + "\n```\n")
        files.append(File.generated(config, uri, content=text))
        _sources[uri] = readme
    return files


def _page_for(path: Path):
    """The site page (src_uri, default anchor) a repository path is published as, or None."""
    try:
        return path.relative_to(_docs).as_posix(), ""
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
    def fix(m):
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


def on_page_markdown(markdown, page, config, files):
    uri = page.file.src_uri
    source = _sources.get(uri, _docs / uri)
    return _rewrite(markdown, source, posixpath.dirname(uri))
