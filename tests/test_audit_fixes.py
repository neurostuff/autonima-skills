"""Regression tests covering scientific accuracy, token efficiency, reliability, and governance fixes."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import math
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"


def _load(name: str, relpath: str):
    spec = importlib.util.spec_from_file_location(name, SKILLS / relpath)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


ledger = _load("ledger", "cbma-review/scripts/ledger.py")
trim = _load("trim", "cbma-review/scripts/trim.py")
transport = _load("single_response", "cbma-review/scripts/single_response.py")
run_stage = _load("run_stage", "cbma-review/scripts/run_stage.py")
review_page = _load("review_page", "cbma-review/scripts/review_page.py")
run_meta = _load("run_meta", "cbma-nimare/scripts/run_meta.py")
docnorm = _load("docnorm", "fulltext-sources/scripts/docnorm.py")
gather_ft = _load("gather_fulltext", "fulltext-sources/scripts/gather_fulltext.py")
neurostore = _load("neurostore", "neurostore/scripts/neurostore.py")
translate = _load("translate", "neurostore/scripts/translate.py")
pubmed_search = _load("pubmed_search", "pubmed-search/scripts/pubmed_search.py")


# --------------------------------------------------------------------------- #
# 1. NeuroStore, translation, and search
# --------------------------------------------------------------------------- #

def test_neurostore_space_normalization_and_xyz_validation():
    assert neurostore._space("Talairach") == "TAL"
    assert neurostore._space("TALAIRACH") == "TAL"
    assert neurostore._space("tal") == "TAL"
    assert neurostore._space("MNI152") == "MNI"
    assert neurostore._space("MNI_ICBM152") == "MNI"
    assert neurostore._space("unknown") is None
    assert neurostore._valid_xyz([-42, 18.5, 30]) is True
    assert neurostore._valid_xyz([True, 0, 0]) is False
    assert neurostore._valid_xyz([250, 0, 0]) is False
    assert neurostore._valid_xyz([float("nan"), 0, 0]) is False
    assert neurostore._valid_xyz([float("inf"), 0, 0]) is False


def test_translate_reports_mid_phrase_wildcard_as_approximated():
    res = translate.translate_pubmed_query('"work* memory"[tiab]')
    assert res.approximated == ['"work* memory"[tiab]']


def test_pubmed_search_allows_zero_hit_neurostore_candidates(tmp_path):
    rv = tmp_path / "rev"
    (rv / "search").mkdir(parents=True)
    (rv / "review.yaml").write_text(
        "objective: t\nsearch:\n  query: foo\n  neurostore: {}\n"
        "screening:\n  abstract: {inclusion: [a]}\n  fulltext: {inclusion: [a]}\n"
    )
    (rv / "search" / "neurostore_pmids.txt").write_text("")
    rc = pubmed_search.main([str(rv)])
    assert rc == 0
    assert (rv / "search" / "records.jsonl").read_text() == ""


# --------------------------------------------------------------------------- #
# 2. Full-text normalization & local retrieval
# --------------------------------------------------------------------------- #

def test_docnorm_handles_namespaced_jats_and_single_cell_coords():
    jats = """<?xml version="1.0" encoding="UTF-8"?>
    <article xmlns="http://jats.nlm.nih.gov/ns/archiving/1.3">
      <front><article-meta><title-group><article-title>NS Paper</article-title></title-group></article-meta></front>
      <body><sec><title>Results</title>
        <table-wrap id="t1">
          <label>Table 1</label>
          <caption><p>Whole-brain peaks in MNI space</p></caption>
          <table>
            <thead><tr><th>Region</th><th>Foci (x, y, z)</th></tr></thead>
            <tbody><tr><td>Insula</td><td>-34, 20, -4</td></tr></tbody>
          </table>
          <table-wrap-foot><p>p &lt; 0.05 FWE corrected</p></table-wrap-foot>
        </table-wrap>
      </sec></body>
    </article>"""
    doc = docnorm.parse_jats(jats)
    assert len(doc["tables"]) == 1
    t = doc["tables"][0]
    assert t["label"] == "Table 1"
    assert "Whole-brain peaks" in t["caption"]
    assert "FWE corrected" in t["footer"]
    assert t["coordinate_candidate"] is True


def test_docnorm_html_nested_tables_and_duplicate_parent_ids(tmp_path):
    html = """<html><body>
      <h1 class="article-title">Main Article Title</h1>
      <div id="sec-res">
        <table><tr><th>Region</th><th>x</th><th>y</th><th>z</th></tr>
               <tr><td>Amygdala<table><tr><td>nested</td></tr></table></td><td>-22</td><td>-4</td><td>-16</td></tr></table>
        <table><tr><th>Region</th><th>x</th><th>y</th><th>z</th></tr>
               <tr><td>Insula</td><td>34</td><td>22</td><td>2</td></tr></table>
      </div>
    </body></html>"""
    doc = docnorm.parse_html(html.encode("utf-8"))
    assert len(doc["tables"]) == 2
    assert len({t["table_id"] for t in doc["tables"]}) == 2
    assert all("Main Article Title" not in (t["caption"] or "") for t in doc["tables"])
    # Nested table cell must not turn into a separate outer row
    assert len(doc["tables"][0]["grid"]) == 2
    out_dir = tmp_path / "docs"
    docnorm.write_doc(out_dir, "111", doc, source="local", origin="a.html", raw=html.encode("utf-8"), fmt="html")
    assert len(list((out_dir / "111" / "tables").glob("*.json"))) == 2


def test_local_source_preserves_underscore_doi_and_merges_supplements(tmp_path):
    local_dir = tmp_path / "html"
    local_dir.mkdir()
    main_html = local_dir / "10.1000_abc_123.html"
    supp_html = local_dir / "10.1000_abc_123_supp.html"
    main_html.write_text(
        "<html><body><h1>Title</h1><h2>Methods</h2><p>" + "word " * 120 + "</p>"
        "<h2>Results</h2><table><tr><th>Region</th><th>x</th><th>y</th><th>z</th></tr>"
        "<tr><td>VMPFC</td><td>2</td><td>44</td><td>-8</td></tr></table></body></html>"
    )
    supp_html.write_text(
        "<html><body><h2>Supplementary Table</h2>"
        "<table><tr><th>Region</th><th>x</th><th>y</th><th>z</th></tr>"
        "<tr><td>DLPFC</td><td>-42</td><td>24</td><td>30</td></tr></table></body></html>"
    )
    records = {"99999999": {"pmid": "99999999", "doi": "10.1000/abc_123"}}
    src = gather_ft.LocalSource({"path": str(local_dir), "id_from": "filename", "id_kind": "doi"}, tmp_path, records)
    assert src._to_pmid("10.1000_abc_123", {"10.1000/abc_123": "99999999"}, {}) == "99999999"

    doc = docnorm.parse_html(main_html.read_bytes())
    gather_ft._merge_supplements(doc, [supp_html], "html")
    assert len(doc["tables"]) == 2


# --------------------------------------------------------------------------- #
# 3. Trimming & selection text view
# --------------------------------------------------------------------------- #

def test_trim_handles_fmri_results_intro_patients_and_selection_text(tmp_path):
    paper = (
        "# Cue reactivity study\n\n"
        "## Abstract\n\nCue study in 30 adults.\n\n"
        "## Introduction\n\n" + "Background text. " * 40 + "\n\n"
        "### Patients\n\nHistorical patient overview in intro.\n\n"
        "## Methods\n\n" + "Thirty adults underwent whole-brain 3T fMRI scanning. " * 25 + "\n\n"
        "## fMRI Results\n\nFirst results paragraph.\n\nSecond results paragraph with Table 1 details.\n\n"
        "## Discussion\n\n" + "Discussion text. " * 50 + "\n"
    )
    tdir = tmp_path / "tables"
    tdir.mkdir()
    (tdir / "t1.json").write_text(json.dumps({
        "table_id": "t1", "label": "Table 1", "caption": "Cue > Neutral whole-brain",
        "footer": "p < 0.05 cluster-corrected; no SVC", "duplicate_of": None,
        "grid": [["Region", "x", "y", "z"], ["Insula", "-34", "20", "-4"]],
        "tsv": "Region\tx\ty\tz\nInsula\t-34\t20\t-4",
    }))
    trimmed, info = trim.trim(paper, tdir)
    assert info["view"] == "trimmed"
    assert "Historical patient overview in intro." not in trimmed
    assert "Thirty adults underwent whole-brain" in trimmed
    assert "First results paragraph." in trimmed
    assert "Second results paragraph" not in trimmed
    assert "full_text_file" not in trimmed

    sel, sel_info = trim.selection_text(paper, tdir)
    assert sel_info["view"] == "focused"
    assert "Thirty adults underwent whole-brain" in sel
    assert "Second results paragraph with Table 1 details." in sel
    assert "p < 0.05 cluster-corrected; no SVC" in sel
    assert "Discussion text." not in sel
    assert "Background text." not in sel


# --------------------------------------------------------------------------- #
# 4. Ledger governance, verification, partial selection & grounding
# --------------------------------------------------------------------------- #

def test_find_workspace_walks_up_nested_review_dir_and_skips_home(tmp_path, monkeypatch):
    ws = tmp_path / "ws"
    (ws / ".claude" / "agents").mkdir(parents=True)
    (ws / ".claude" / "agents" / "cbma-selector.md").write_text("---\neffort: medium\n---\n")
    rv = ws / "reviews" / "my_review"
    rv.mkdir(parents=True)
    assert ledger.find_workspace(rv) == ws

    # Never land on $HOME/.claude/agents when no .autonima-skills.lock exists there
    fake_home = tmp_path / "home"
    (fake_home / ".claude" / "agents").mkdir(parents=True)
    (fake_home / ".claude" / "agents" / "cbma-selector.md").write_text("---\neffort: medium\n---\n")
    rv_home = fake_home / "reviews" / "r1"
    rv_home.mkdir(parents=True)
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: fake_home))
    assert ledger.find_workspace(rv_home) == rv_home.parent


def test_verify_point_handles_detached_sign_without_breaking_ranges():
    grid = [
        ["Region", "x", "y", "z", "Age", "WideRange"],
        ["Insula", "- 42", "= -18", "30", "23 - 36", "23  - 36"],
    ]
    assert ledger.verify_point([-42, -18, 30], grid) == "row"
    assert ledger.verify_point([23, -36, 30], grid) == "unverified"


def test_fulltext_screening_requires_evidence_for_include_but_allows_absence_exclude():
    base = {"pmid": "111", "criteria": {"I1": "met", "E1": "not_met"}, "reason": "ok"}
    errs, _ = ledger.validate_screening(dict(base, decision="include", evidence=[]), "fulltext", ["I1", "E1"], text="some text")
    assert any("evidence quote(s) required" in e for e in errs)
    # Absence-based exclusion (e.g. paper reports no coordinates) may have empty evidence
    errs_exc, _ = ledger.validate_screening(
        {"pmid": "111", "decision": "exclude", "criteria": {"I1": "not_met", "E1": "unclear"},
         "reason": "No coordinates reported anywhere in the paper (I1 not met).", "evidence": []},
        "fulltext", ["I1", "E1"], text="some text"
    )
    assert errs_exc == []
    errs_inc, _ = ledger.validate_screening(
        {"pmid": "111", "decision": "incomplete", "criteria": {"I1": "unclear", "E1": "unclear"}, "reason": "abstract only", "evidence": []},
        "fulltext", ["I1", "E1"], text="some text"
    )
    assert errs_inc == []


def test_partial_selection_ingest_saves_valid_analyses_and_rebatches_missing(tmp_path):
    rv_dir = tmp_path / "rv"
    rv_dir.mkdir()
    (rv_dir / "review.yaml").write_text("""
objective: test
judges: {harness: claude, model: claude-sonnet-5-5}
search: {query: q}
screening:
  abstract: {inclusion: [Human]}
  fulltext: {inclusion: [Adults]}
selection:
  global: {inclusion: [Whole-brain]}
  targets:
    - {name: t1, inclusion: [A > B]}
""")
    (rv_dir / "search").mkdir()
    (rv_dir / "search" / "records.jsonl").write_text(json.dumps({"pmid": "111", "title": "Paper", "abstract": "Abs"}) + "\n")
    d = rv_dir / "docs" / "111"
    (d / "tables").mkdir(parents=True)
    (d / "text.md").write_text("# Paper\n\n## Methods\nWhole-brain A > B contrast.\n\n## Results\nPeaks in Table 1.\n")
    (d / "meta.json").write_text(json.dumps({"text_sha256": "abc", "source": "pmc", "complete": True}))
    (rv_dir / "fulltext").mkdir()
    (rv_dir / "fulltext" / "index.jsonl").write_text(json.dumps({"pmid": "111", "status": "available", "source": "pmc"}) + "\n")
    rv = ledger.Review(rv_dir)
    ledger.cmd_register(rv, None)
    # Record abstract + fulltext + 2 analyses
    (rv_dir / "decisions").mkdir()
    (rv_dir / "decisions" / "abstract.jsonl").write_text(json.dumps({
        "stage": "abstract", "pmid": "111", "decision": "include", "criteria": {"I1": "met"}, "reason": "ok",
        "criteria_hash": rv.criteria["abstract"]["hash"], "input_hash": rv.input_hash("abstract", "111"), "protocol_version": 1,
    }) + "\n")
    (rv_dir / "decisions" / "fulltext.jsonl").write_text(json.dumps({
        "stage": "fulltext", "pmid": "111", "decision": "include", "criteria": {"I1": "met"}, "reason": "ok",
        "evidence": [{"criterion": "I1", "quote": "Whole-brain A > B contrast"}],
        "criteria_hash": rv.criteria["fulltext"]["hash"], "input_hash": rv.input_hash("fulltext", "111"), "protocol_version": 1,
    }) + "\n")
    (rv_dir / "analyses").mkdir()
    (rv_dir / "analyses" / "111.json").write_text(json.dumps({
        "pmid": "111", "tables": [], "criteria_hash": rv.criteria["extraction"]["hash"],
        "input_hash": rv.input_hash("extraction", "111"),
        "analyses": [
            {"analysis_id": "111-a1", "table_id": "record", "name": "A > B", "n_points": 2, "points": [{"xyz": [1, 2, 3], "space": "MNI", "values": [], "verification": "source"}]},
            {"analysis_id": "111-a2", "table_id": "record", "name": "B > A", "n_points": 2, "points": [{"xyz": [4, 5, 6], "space": "MNI", "values": [], "verification": "source"}]},
        ],
    }))
    rv = ledger.Review(rv_dir)
    focused_hash = rv.input_hash("selection", "111")
    batches = ledger.cmd_batches(rv, "selection", 1, None, False)
    assert len(batches) == 1
    batch_path = Path(batches[0])
    out_path = batch_path.with_suffix(".out.jsonl")
    # Write only a1 (valid, with grounded evidence) and omit a2
    out_path.write_text(json.dumps({
        "pmid": "111", "analysis_id": "111-a1", "target": "t1", "include": True,
        "criteria": {"GI1": "met", "I1": "met"}, "reason": "Whole-brain A > B",
        "evidence": "Whole-brain A > B contrast",
    }) + "\n")
    ing = ledger.cmd_ingest(rv, "selection", "claude-code/claude-sonnet-5-5/effort-medium/single-response-v3")
    assert ing["accepted"] == 0 and ing["rejected"] == 1
    saved = [json.loads(line) for line in (rv_dir / "decisions" / "selection.jsonl").read_text().splitlines()]
    assert len(saved) == 1 and saved[0]["analysis_id"] == "111-a1" and saved[0]["evidence_match"] == "exact"
    assert saved[0]["text_view"] in ("focused", "full") and saved[0]["selection_text_version"] == trim.SELECTION_TEXT_VERSION

    # Re-batching now sends ONLY missing analysis a2!
    rv2 = ledger.Review(rv_dir)
    assert rv2.pending("selection") == ["111"]
    batches2 = ledger.cmd_batches(rv2, "selection", 1, None, True)
    batch2 = json.loads(Path(batches2[0]).read_text())
    assert [a["analysis_id"] for a in batch2["items"][0]["analyses"]] == ["111-a2"]

    # Switching selection.text to full changes input_hash so old focused decisions never silently mix
    (rv_dir / "review.yaml").write_text((rv_dir / "review.yaml").read_text().replace("selection:\n", "selection:\n  text: full\n"))
    assert ledger.Review(rv_dir).input_hash("selection", "111") != focused_hash


def test_run_stage_enforces_registered_judges_and_distinct_exit_codes(tmp_path, capsys, monkeypatch):
    ws = tmp_path / "ws"
    rv = ws / "review"
    (ws / ".claude" / "agents").mkdir(parents=True)
    (rv / "search").mkdir(parents=True)
    (rv / "review.yaml").write_text("""
objective: test
judges:
  harness: claude
  model: claude-sonnet-5-5
search: {query: q}
screening:
  abstract: {inclusion: [Human]}
  fulltext: {inclusion: [Adults]}
""")
    (rv / "search" / "records.jsonl").write_text(json.dumps({"pmid": "111", "title": "T", "abstract": "A"}) + "\n")
    ledger.cmd_register(ledger.Review(rv), None)

    # Mismatched model is rejected with exit 1
    rc = run_stage.main([str(rv), "--stage", "abstract", "--model", "claude-opus-4"])
    out = json.loads(capsys.readouterr().out)
    assert rc == 1 and "review.yaml registers judges.model" in out["ledger_error"]

    # Fake claude CLI that emits a benign stderr warning + usage limit in stdout JSON result -> exit code 5
    fake_block = tmp_path / "fake_block.py"
    fake_block.write_text(
        "import json, sys\n"
        "sys.stderr.write('DeprecationWarning: minor cli notice\\n')\n"
        "print(json.dumps({'is_error': True, 'result': \"You've hit your session limit · resets 3pm\"}))\n"
        "sys.exit(1)\n"
    )
    monkeypatch.chdir(ws)
    rc_block = run_stage.main([str(rv), "--stage", "abstract", "--cli", f"{sys.executable} {fake_block}"])
    out_block = json.loads(capsys.readouterr().out)
    assert rc_block == 5 and out_block["provider_blocked"] is True
    # Attempts were refunded on provider block
    state = json.loads((rv / "work" / "abstract" / "claude_runner" / "state.json").read_text())
    assert all(v == 0 for v in state["attempts"].values())

    # Fake claude CLI that always fails with a non-limit error until max_attempts=1 -> exit code 6
    fake_fail = tmp_path / "fake_fail.py"
    fake_fail.write_text("import sys; sys.stderr.write('unexpected crash\\n'); sys.exit(1)\n")
    rc_exh = run_stage.main([str(rv), "--stage", "abstract", "--max-attempts", "1", "--cli", f"{sys.executable} {fake_fail}"])
    out_exh = json.loads(capsys.readouterr().out)
    assert rc_exh == 6 and out_exh["retry_exhausted"] == ["111"]


def test_single_response_strips_file_io_and_avoids_double_tables_in_trimmed_fulltext(tmp_path):
    doc = tmp_path / "doc"
    (doc / "tables").mkdir(parents=True)
    (doc / "text.trimmed.md").write_text("[Trimmed]\n\n# Paper\n\n## Tables\n\n#### TABLE t1\ncaption: C\n")
    (doc / "tables" / "t1.json").write_text(json.dumps({
        "table_id": "t1", "label": "Table 1", "caption": "C", "footer": "", "duplicate_of": None,
        "coordinate_candidate": True, "grid": [["x", "y", "z"], ["1", "2", "3"]], "tsv": "x\ty\tz\n1\t2\t3",
    }))
    ft_dir = tmp_path / "fulltext"
    ft_dir.mkdir()
    batch_path = ft_dir / "batch_0001.json"
    batch_path.write_text(json.dumps({
        "stage": "fulltext", "skill": "screen-studies", "objective": "test",
        "criteria": {"I1": "Human"}, "output": str(ft_dir / "batch_0001.out.jsonl"),
        "items": [{"pmid": "111", "text_view": "trimmed", "text_file": str(doc / "text.trimmed.md"),
                   "tables_dir": str(doc / "tables")}],
    }))
    prep = transport.prepare(batch_path, SKILLS)
    assert "Write the file once" not in prep["system"]
    assert "Reply with only the number" not in prep["system"]
    # Trimmed view already embeds tables; prepare() must not attach a second "tables" array
    payload_line = prep["prompt"].splitlines()[1]
    assert "tables" not in json.loads(payload_line)["items"][0]
    # Lenient cli_schema covers screen-and-select too
    comb_batch = {
        "stage": "fulltext", "skill": "screen-and-select",
        "criteria": {"I1": "Adults"}, "selection_criteria": {"GI1": "Whole-brain"},
        "targets": {"t1": {"criteria": {"I1": "A > B"}}, "t2": {"criteria": {"I1": "B > A", "E1": "Med"}}},
    }
    comb_cli = transport.cli_schema(comb_batch)
    assert "anyOf" not in json.dumps(comb_cli) and comb_cli["required"] == ["items"]


# --------------------------------------------------------------------------- #
# 5. Meta-analysis helpers (run_meta.py)
# --------------------------------------------------------------------------- #

def test_run_meta_mixed_space_stats_and_summary_merge(tmp_path):
    ss = {"studies": [
        {"id": "s1", "analyses": [
            {"id": "s1-a1", "points": [
                {"id": "p0", "coordinates": [10, 20, 30], "space": "MNI"},
                {"id": "p1", "coordinates": [-10, -20, 10], "space": "TAL"},
            ]},
            {"id": "s1-a2", "points": [{"id": "p2", "coordinates": [4, 5, 6], "space": "TAL"}]},
        ]},
        {"id": "s2", "analyses": [
            {"id": "s2-a1", "points": [{"id": "p3", "coordinates": [0, 0, 0], "space": "MNI"}]},
        ]},
    ]}
    stats = run_meta.target_stats(ss, ["s1-a1", "s1-a2", "s2-a1"])
    assert stats["studies"] == 2 and stats["max_analyses_per_study"] == 2
    assert stats["spaces"] == {"mixed": 1, "TAL": 1, "MNI": 1}

    norm_ss, converted = run_meta.normalize_mixed_spaces(
        ss, ["s1-a1", "s1-a2", "s2-a1"], lambda coords: [[x + 1, y + 2, z + 3] for x, y, z in coords]
    )
    assert converted == 1
    a1_pts = norm_ss["studies"][0]["analyses"][0]["points"]
    a2_pts = norm_ss["studies"][0]["analyses"][1]["points"]
    assert [p["space"] for p in a1_pts] == ["MNI", "MNI"]
    assert a1_pts[1]["coordinates"] == [-9.0, -18.0, 13.0]
    assert [p["space"] for p in a2_pts] == ["TAL"]  # pure TAL left for NiMARE

    meta_root = tmp_path / "meta"
    run_meta.merge_summary(meta_root, {"t1": {"studies": 12}, "t2": {"studies": 15}}, partial=False)
    merged = run_meta.merge_summary(meta_root, {"t1": {"studies": 14}}, partial=True)
    assert merged == {"t1": {"studies": 14}, "t2": {"studies": 15}}


# --------------------------------------------------------------------------- #
# 6. Review page & install.sh write-deny guard
# --------------------------------------------------------------------------- #

def test_review_page_close_calls_read_only_and_exhausted_pilot_detection(tmp_path):
    assert review_page.close_cell({"include": True, "criteria": {"GI1": "met", "GE1": "unclear", "I1": "met"}}) is False
    assert review_page.close_cell({"include": True, "criteria": {"GI1": "unclear", "I1": "met"}}) is True

    rv_dir = tmp_path / "rv"
    rv_dir.mkdir()
    (rv_dir / "review.yaml").write_text("""
objective: test
search: {query: q}
screening:
  abstract: {inclusion: [Human], exclusion: [Review]}
  fulltext: {inclusion: [Adults], exclusion: [ROI]}
selection:
  global: {inclusion: [Whole-brain]}
  targets:
    - {name: t1, inclusion: [A > B]}
""")
    (rv_dir / "search").mkdir()
    (rv_dir / "search" / "records.jsonl").write_text(
        json.dumps({"pmid": "1001", "title": "P1", "abstract": "A1"}) + "\n"
        + json.dumps({"pmid": "1002", "title": "P2", "abstract": "A2"}) + "\n"
    )
    rv = ledger.Review(rv_dir)
    (rv_dir / "decisions").mkdir()
    (rv_dir / "decisions" / "abstract.jsonl").write_text(json.dumps({
        "stage": "abstract", "pmid": "1001", "decision": "include",
        "criteria": {"I1": "met", "E1": "unclear"}, "reason": "ok",
        "criteria_hash": rv.criteria["abstract"]["hash"], "input_hash": rv.input_hash("abstract", "1001"),
        "protocol_version": 1,
    }) + "\n")
    # Mark 1002 as retry-exhausted in claude_runner/state.json
    state_dir = rv_dir / "work" / "abstract" / "claude_runner"
    state_dir.mkdir(parents=True)
    key = hashlib.sha256(json.dumps([rv.criteria["abstract"]["hash"], "1002", rv.input_hash("abstract", "1002"), None]).encode()).hexdigest()
    (state_dir / "state.json").write_text(json.dumps({"attempts": {key: 3}, "max_attempts": 3, "pilots": {}}))

    snap = review_page.Snapshot(rv_dir)
    # Loading snapshot must NOT write results/prisma.json
    assert not (rv_dir / "results" / "prisma.json").exists()
    # Include with E1=unclear must NOT be flagged as a close call
    ab_item = snap.items("abstract")[0]
    assert ab_item["close"] == [] and ab_item["lane"] == "included"
    # Complete run with only an exhausted abstract left is NOT a pilot
    assert snap.overview()["pilot"] is False


def test_install_sh_writes_both_edit_and_write_deny_rules(tmp_path):
    ws = tmp_path / "ws"
    ws.mkdir()
    res = subprocess.run(["bash", str(ROOT / "install.sh"), str(ws), "--no-env"], capture_output=True, text=True, check=True)
    settings = json.loads((ws / ".claude" / "settings.json").read_text())
    deny = settings["permissions"]["deny"]
    assert any(r.startswith("Edit(") for r in deny)
    assert any(r.startswith("Write(") for r in deny)
    assert "Write(.claude/skills/**)" in deny and "Write(.agents/skills/**)" in deny


def test_repeated_context_needed_does_not_loop_or_refund_infinitely(tmp_path):
    ext_dir = tmp_path / "work" / "extraction"
    ext_dir.mkdir(parents=True)
    doc = tmp_path / "docs" / "111"
    (doc / "tables").mkdir(parents=True)
    (doc / "text.md").write_text("# Paper\n\n## Methods\nMNI space.\n")
    (doc / "tables" / "t1.json").write_text(json.dumps({
        "table_id": "t1", "label": "Table 1", "caption": "Peaks", "footer": "", "duplicate_of": None,
        "coordinate_candidate": True, "has_data": True, "grid": [["x", "y", "z"], ["1", "2", "3"]],
        "tsv": "x\ty\tz\n1\t2\t3",
    }))
    ctx_file = doc / "context.md"
    ctx_file.write_text("MNI space.\n")
    batch_path = ext_dir / "batch_0001.json"
    batch_path.write_text(json.dumps({
        "stage": "extraction", "skill": "extract-coordinates", "objective": "test",
        "criteria": {}, "input_view": "tables_space_context",
        "output": str(ext_dir / "batch_0001.out"),
        "_criteria_hash": "ch", "_input_hashes": {"111": "ih"},
        "items": [{"pmid": "111", "title": "P", "coordinate_space_context_file": str(ctx_file),
                   "tables": [{"table_id": "t1", "file": str(doc / "tables" / "t1.json"), "label": "Table 1",
                               "caption": "Peaks", "coordinate_candidate": True, "duplicate_of": None}],
                   "must_report": ["t1"]}],
    }))
    prep1 = transport.prepare(batch_path, SKILLS)
    req_reply = {"items": [], "unresolved": [{"pmid": "111", "reason": "need Methods", "context_needed": True}]}
    rec1 = transport.save(prep1, req_reply)
    assert rec1["context_requests"] == ["111"]  # First request schedules expansion -> refund allowed once
    # Second request (after expansion already requested/used) must NOT report context_requests
    prep2 = transport.prepare(batch_path, SKILLS)
    assert [e["pmid"] for e in prep2["expanded_context"]] == ["111"]
    rec2 = transport.save(prep2, req_reply)
    assert rec2["context_requests"] == []       # No infinite attempt refund!


def test_pmc_prefetch_uses_repeated_ids_and_never_falsely_marks_grouped_pmids_missing(tmp_path):
    calls = []

    def fake_http(url, params):
        calls.append((url, params))
        ids = params["id"]
        if isinstance(ids, list):
            # Simulate a grouped response for 222+333 (should NOT be cached as None) and a single linkset for 111
            return json.dumps({"linksets": [
                {"ids": ["111"], "linksetdbs": [{"links": ["999001"]}]},
                {"ids": ["222", "333"], "linksetdbs": [{"links": ["999002"]}]},
            ]}).encode()
        if ids == "222":
            return json.dumps({"linksets": [{"ids": ["222"], "linksetdbs": [{"links": ["999002"]}]}]}).encode()
        return json.dumps({"linksets": [{"ids": [ids], "linksetdbs": []}]}).encode()

    src = gather_ft.PMCSource(tmp_path, {"111": {}, "222": {}, "333": {}}, http=fake_http)
    src.prefetch_pmcids(["111", "222", "333"])
    assert calls[0][1]["id"] == ["111", "222", "333"]
    assert src.pmcid_for("111") == "PMC999001"
    # 222 was in a grouped linkset so it was NOT poisoned to None; per-PMID fallback finds it!
    assert src.pmcid_for("222") == "PMC999002"
    assert src.pmcid_for("333") is None


def test_stripped_skills_keep_precedence_and_global_criteria_rules(tmp_path):
    # Screen-studies keeps instructions precedence
    ab_dir = tmp_path / "abstract"
    ab_dir.mkdir()
    ab_batch = ab_dir / "batch_0001.json"
    ab_batch.write_text(json.dumps({
        "stage": "abstract", "skill": "screen-studies", "objective": "test",
        "criteria": {"I1": "Human"}, "output": str(ab_dir / "batch_0001.out.jsonl"),
        "items": [{"pmid": "111", "title": "T", "abstract": "A"}],
    }))
    prep_ab = transport.prepare(ab_batch, SKILLS)
    ab_sys = " ".join(prep_ab["system"].split())
    assert "take precedence over the general guidance" in ab_sys
    assert "Write the file once" not in ab_sys

    # Select-analyses keeps global criteria gate + instructions precedence
    sel_dir = tmp_path / "selection"
    sel_dir.mkdir()
    sel_batch = sel_dir / "batch_0001.json"
    sel_batch.write_text(json.dumps({
        "stage": "selection", "skill": "select-analyses", "objective": "test",
        "criteria": {"GI1": "Whole-brain"}, "targets": {"t1": {"criteria": {"I1": "A > B"}}},
        "selection_format": "compact", "output": str(sel_dir / "batch_0001.out.jsonl"),
        "items": [{"pmid": "111", "title": "T", "abstract": "A", "analyses": [{"analysis_id": "111-a1", "name": "A > B"}]}],
    }))
    prep_sel = transport.prepare(sel_batch, SKILLS)
    sel_sys = " ".join(prep_sel["system"].split())
    assert "apply to every target" in sel_sys
    assert "takes precedence over the general guidance" in sel_sys
    assert "Reply with only the number" not in sel_sys


def test_toml_string_handles_emojis_and_control_chars():
    import tomllib
    sample = 'Criteria: "Brain 🧠 ≥ 18" \\ line2\n\tDEL:\x7f'
    encoded = transport._toml_string(sample)
    parsed = tomllib.loads(f"developer_instructions = {encoded}")
    assert parsed["developer_instructions"] == sample



def test_combined_mode_selection_hash_ignores_the_focused_selection_view(tmp_path, monkeypatch):
    """Combined judges read the full-text view, so the focused selection view (and its version)
    must not enter their selection input hash; the standalone stage still hashes it."""
    def review(combined: bool) -> Path:
        rv_dir = tmp_path / ("combined" if combined else "standalone")
        rv_dir.mkdir()
        (rv_dir / "records").mkdir()
        fulltext = "{inclusion: [Adults], select_analyses: true}" if combined else "{inclusion: [Adults]}"
        (rv_dir / "review.yaml").write_text(f"""
objective: test
search: {{query: q}}
screening:
  abstract: {{inclusion: [Human]}}
  fulltext: {fulltext}
extraction: {{records: records}}
selection:
  targets:
    - {{name: t1, inclusion: [A > B]}}
""")
        d = rv_dir / "docs" / "111"
        (d / "tables").mkdir(parents=True)
        (d / "text.md").write_text("# Paper\n\n## Methods\nA > B.\n\n## Results\nPeaks.\n")
        (d / "meta.json").write_text(json.dumps({"text_sha256": "abc", "source": "pmc", "complete": True}))
        (rv_dir / "analyses").mkdir()
        (rv_dir / "analyses" / "111.json").write_text(json.dumps({"pmid": "111", "tables": [], "analyses": [
            {"analysis_id": "111-a1", "table_id": "record", "name": "A > B", "n_points": 1, "points": []}]}))
        return rv_dir

    combined, standalone = ledger.Review(review(True)), ledger.Review(review(False))
    assert combined.combined and not standalone.combined
    analyses_only = ledger.sha((combined.root / "analyses" / "111.json").read_bytes())
    before = (combined.input_hash("selection", "111"), standalone.input_hash("selection", "111"))
    assert before[0] == analyses_only and before[1] != analyses_only
    monkeypatch.setattr(ledger.trim, "SELECTION_TEXT_VERSION", "99")
    assert combined.input_hash("selection", "111") == before[0]          # a new selection view re-opens nothing
    assert standalone.input_hash("selection", "111") != before[1]        # the standalone stage still follows it
    # The combined batch builder takes only the analyses and writes no selection view.
    item = ledger._selection_item(combined, "111", pending_only=False, with_view=False)
    assert [a["analysis_id"] for a in item["analyses"]] == ["111-a1"]
    assert not (combined.root / "docs" / "111" / "text.selection.md").exists()
