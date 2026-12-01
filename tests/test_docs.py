"""The documentation stays true to the package.

- Every example review.yaml, and every complete review.yaml shown in the docs, passes `ledger.py init`.
- Every `--flag` the docs give a script exists in that script's help.
- Every relative link resolves, anchors included.
"""

import contextlib
import functools
import importlib.util
import io
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"
DOCS = sorted([ROOT / "README.md", *(ROOT / "docs").rglob("*.md"), *(ROOT / "examples").rglob("*.md")])
EXAMPLES = sorted((ROOT / "examples").glob("*/review.yaml"))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


ledger = load("ledger", SKILLS / "cbma-review/scripts/ledger.py")


def init(review_dir: Path) -> int:
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        return ledger.main(["init", str(review_dir)])


# --------------------------------------------------------------------------- #
# review.yaml files
# --------------------------------------------------------------------------- #

def test_there_are_examples():
    assert len(EXAMPLES) >= 3
    for path in EXAMPLES:
        assert (path.parent / "README.md").exists(), f"{path.parent.name} has no README.md"


@pytest.mark.parametrize("path", EXAMPLES, ids=lambda p: p.parent.name)
def test_example_passes_init(path, tmp_path):
    review = tmp_path / path.parent.name
    review.mkdir()
    shutil.copy(path, review / "review.yaml")
    assert init(review) == 0
    assert (review / "results" / "criteria.json").exists()


def test_the_default_example_is_the_records_route():
    spec = yaml.safe_load((ROOT / "examples/emotion-regulation/review.yaml").read_text())
    assert "neurostore" in spec["search"]
    assert spec["fulltext"]["sources"][0]["type"] == "neurostore"
    assert "neurostore" in spec["extraction"]
    assert spec["screening"]["fulltext"]["select_analyses"] is True


def _yaml_blocks():
    for doc in DOCS:
        for n, block in enumerate(re.findall(r"```yaml\n(.*?)```", doc.read_text(), re.S)):
            data = yaml.safe_load(block)
            if isinstance(data, dict) and "objective" in data:
                yield pytest.param(block, id=f"{doc.relative_to(ROOT)}#{n}")


@pytest.mark.parametrize("block", list(_yaml_blocks()))
def test_complete_reviews_in_the_docs_pass_init(block, tmp_path):
    (tmp_path / "review.yaml").write_text(block)
    assert init(tmp_path) == 0


# --------------------------------------------------------------------------- #
# Script flags
# --------------------------------------------------------------------------- #

SCRIPTS = {p.name: p for p in SKILLS.glob("*/scripts/*.py")}
SCRIPT_RE = re.compile(r"\b(" + "|".join(re.escape(n) for n in SCRIPTS) + r")\b")
FLAG_RE = re.compile(r"(?<![\w-])(--[a-z][a-z0-9-]*)")
HEADING_RE = re.compile(r"^(#+)\s+(.*)$")


@functools.lru_cache(maxsize=None)
def script_flags(name: str) -> frozenset:
    """Every long option the script's help, or any of its subcommands' help, lists."""
    path = SCRIPTS[name]

    def help_text(*args):
        out = subprocess.run([sys.executable, str(path), *args, "-h"], capture_output=True, text=True, timeout=120)
        assert out.returncode == 0, f"{name} {' '.join(args)} -h failed:\n{out.stderr}"
        return out.stdout

    main = help_text()
    texts = [main]
    choices = re.search(r"\{([a-z,-]+)\}", main.split("\n\n")[0])
    if choices:
        for sub in choices.group(1).split(","):
            out = subprocess.run([sys.executable, str(path), sub, "-h"], capture_output=True, text=True, timeout=120)
            if out.returncode == 0:
                texts.append(out.stdout)
    return frozenset(FLAG_RE.findall("\n".join(texts)))


def _flag_uses():
    """(doc, line number, scripts, flag) for every flag on a line that names a script, or in a
    section whose heading names one."""
    for doc in DOCS:
        heading_scripts = []
        for n, line in enumerate(doc.read_text().splitlines(), 1):
            m = HEADING_RE.match(line)
            if m:
                heading_scripts = SCRIPT_RE.findall(m.group(2))
                continue
            scripts = SCRIPT_RE.findall(line) or heading_scripts
            for flag in FLAG_RE.findall(line) if scripts else []:
                yield doc, n, tuple(sorted(set(scripts))), flag


def test_documented_flags_exist():
    uses = list(_flag_uses())
    assert len(uses) > 30, "the flag check found almost nothing to check"
    missing = [f"{doc.relative_to(ROOT)}:{n}: {flag} is not an option of {' or '.join(scripts)}"
               for doc, n, scripts, flag in uses
               if not any(flag in script_flags(s) for s in scripts)]
    assert not missing, "\n".join(missing)


# --------------------------------------------------------------------------- #
# Links
# --------------------------------------------------------------------------- #

LINK_RE = re.compile(r"\]\(([^)\s]+)\)")


def slug(heading: str) -> str:
    """GitHub's anchor for a heading."""
    text = re.sub(r"[`*_]|\[|\]\([^)]*\)", "", heading.strip().lower())
    text = re.sub(r"[^\w\- ]", "", text)
    return text.replace(" ", "-")


@functools.lru_cache(maxsize=None)
def anchors(path: Path) -> frozenset:
    text = re.sub(r"```.*?```", "", path.read_text(), flags=re.S)
    return frozenset(slug(m.group(2)) for m in map(HEADING_RE.match, text.splitlines()) if m)


def test_links_resolve():
    broken = []
    for doc in DOCS + [SKILLS / "cbma-review/references/review-spec.md"]:
        text = re.sub(r"```.*?```", "", doc.read_text(), flags=re.S)
        for target in LINK_RE.findall(text):
            if re.match(r"[a-z]+:", target):
                continue
            file, _, anchor = target.partition("#")
            dest = (doc.parent / file).resolve() if file else doc
            if not dest.exists():
                broken.append(f"{doc.relative_to(ROOT)}: {target} does not exist")
            elif anchor and dest.suffix == ".md" and anchor not in anchors(dest):
                broken.append(f"{doc.relative_to(ROOT)}: {target} has no heading #{anchor}")
    assert not broken, "\n".join(broken)


def test_every_doc_page_is_linked_from_the_index():
    index = (ROOT / "docs/README.md").read_text()
    pages = [p.relative_to(ROOT / "docs").as_posix() for p in (ROOT / "docs").rglob("*.md") if p.name != "README.md"]
    assert pages
    assert not [p for p in pages if f"]({p}" not in index], "pages missing from docs/README.md"


def test_the_orchestrators_starting_point_is_the_default_example():
    """The agent drafts from the skill's copy, and the docs show examples/: they must not drift apart."""
    ref = yaml.safe_load((SKILLS / "cbma-review/references/example-review.yaml").read_text())
    assert ref == yaml.safe_load((ROOT / "examples/emotion-regulation/review.yaml").read_text())


# --------------------------------------------------------------------------- #
# The documentation site (mkdocs.yml)
# --------------------------------------------------------------------------- #

def _nav_pages(items):
    for item in items:
        value = next(iter(item.values())) if isinstance(item, dict) else item
        if isinstance(value, list):
            yield from _nav_pages(value)
        else:
            yield value


def test_every_doc_page_and_example_is_in_the_site_nav():
    nav = set(_nav_pages(yaml.safe_load((ROOT / "mkdocs.yml").read_text())["nav"]))
    pages = {p.relative_to(ROOT / "docs").as_posix() for p in (ROOT / "docs").rglob("*.md")}
    examples = {"examples/index.md"} | {f"examples/{p.parent.name}/index.md" for p in EXAMPLES}
    assert pages | examples == nav


def test_the_site_builds_strictly(tmp_path):
    """Broken links or anchors on the site, after the hook rewrites them, fail the build."""
    pytest.importorskip("mkdocs")
    pytest.importorskip("material")
    out = subprocess.run([sys.executable, "-m", "mkdocs", "build", "--strict", "-q", "-d", str(tmp_path / "site")],
                         cwd=ROOT, capture_output=True, text=True, timeout=300,
                         env={**os.environ, "NO_MKDOCS_2_WARNING": "1"})
    assert out.returncode == 0, out.stderr
    page = (tmp_path / "site/examples/emotion-regulation/index.html").read_text()
    assert 'id="reviewyaml"' in page and "claude-sonnet-5-5" in page
