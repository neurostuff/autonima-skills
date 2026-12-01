"""The neurostore skill: NeuroStore search and NeuroStore coordinates, against a fake API."""

import contextlib
import importlib.util
import io
import json
import sys
import urllib.parse
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"
FIX = Path(__file__).parent / "fixtures"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


pubmed = load("pubmed_search", SKILLS / "pubmed-search/scripts/pubmed_search.py")
ledger = load("ledger", SKILLS / "cbma-review/scripts/ledger.py")
ns = load("neurostore", SKILLS / "neurostore/scripts/neurostore.py")

PMIDS = ["11111111", "22222222", "33333333"]          # the PubMed fixture's records

REVIEW_YAML = """\
objective: test
search:
  date_from: 2000/01/01
  date_to: 2019/12/31
  neurostore:
    query: '"emotion regulation" AND fMRI'
screening:
  abstract: {inclusion: [Human participants]}
  fulltext: {inclusion: [Whole brain]}
extraction:
  neurostore: {}
"""


def version(vid, source, analyses):
    return {"id": vid, "source": source, "updated_at": "2026-11-01", "analyses": analyses}


def analysis(aid, role="result", points=((1, 2, 3),), order=0, table=None):
    return {"id": aid, "name": f"contrast {aid}", "description": f"about {aid}", "role": role, "order": order,
            "metadata": {"table_id": table} if table else {},
            "points": [{"coordinates": list(c), "space": "MNI", "values": [{"kind": "z", "value": 3.1}]}
                       for c in points]}


class FakeAPI:
    """NeuroStore's base-studies search and per-PMID lookups, and the studies they point to."""

    def __init__(self):
        self.calls = []
        self.search_results = [{"id": f"bs{p}", "pmid": p} for p in PMIDS] + [{"id": "bsx", "pmid": None,
                                                                             "name": "no pmid"}]
        self.total = len(self.search_results)
        # 11111111: an llm parse and a Compose parse, which wins; 22222222: only non-result
        # analyses; 33333333: not in NeuroStore.
        self.base = {
            "11111111": {"id": "bs1", "pmid": "11111111", "versions": [
                {"id": "v-llm", "source": "llm", "has_coordinates": True, "updated_at": "2026-10-01"},
                {"id": "v-ss", "source": "study_schema", "has_coordinates": True, "updated_at": "2026-11-01"}]},
            "22222222": {"id": "bs2", "pmid": "22222222", "versions": [
                {"id": "v-anchor", "source": "study_schema", "has_coordinates": True}]},
        }
        self.studies = {
            "v-ss": version("v-ss", "study_schema", [
                analysis("a2", order=2, table="T2"), analysis("a1", order=1, points=((1, 2, 3), (4, 5, 6))),
                analysis("seed", role="anchor")]),
            "v-llm": version("v-llm", "llm", [analysis("old")]),
            "v-anchor": version("v-anchor", "study_schema", [analysis("s", role="anchor")]),
        }

    def __call__(self, url):
        parsed = urllib.parse.urlparse(url)
        q = dict(urllib.parse.parse_qsl(parsed.query))
        self.calls.append((parsed.path, q))
        if parsed.path.endswith("/base-studies/") and "search" in q:
            size, page = int(q["page_size"]), int(q["page"])
            rows = self.search_results[(page - 1) * size: page * size]
            return json.dumps({"metadata": {"total_count": self.total}, "results": rows}).encode()
        if parsed.path.endswith("/base-studies/"):
            hit = self.base.get(q["pmid"])
            return json.dumps({"results": [hit] if hit else []}).encode()
        vid = parsed.path.rsplit("/", 1)[-1]
        return json.dumps(self.studies[vid]).encode()


@pytest.fixture
def api(monkeypatch):
    fake = FakeAPI()
    monkeypatch.setattr(ns.Client, "_open", lambda self, url: fake(url))
    return fake


@pytest.fixture
def review(tmp_path):
    rv = tmp_path / "review"
    rv.mkdir()
    (rv / "review.yaml").write_text(REVIEW_YAML)
    return rv


def quiet(fn, *args):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        return fn(*args)


def test_search_writes_every_pmid_and_logs_the_rest(review, api):
    out = ns.cmd_search(review, ns.Client())
    assert out == {"pmids": 3, "without_pmid": 1, "malformed_pmid": [], "frozen": False,
                   "written": str(review / "search" / "neurostore_pmids.txt"),
                   "imaging_terms": ["fMRI"], "warning": ns.IMAGING_WARNING}
    assert (review / "search" / "neurostore_pmids.txt").read_text().split() == PMIDS
    log = json.loads((review / "search" / "neurostore_search_log.json").read_text())
    assert log["params"] == {"query": '"emotion regulation" AND fMRI', "search_full_text": False,
                             "data_type": "coordinate", "year_min": 2000, "year_max": 2019}
    assert log["reported_total"] == 4 and log["without_pmid"][0]["id"] == "bsx"
    [(path, q)] = api.calls
    assert q["year_min"] == "2000" and q["year_max"] == "2019" and q["search_full_text"] == "false"


def test_search_refuses_a_partial_result_set(review, api):
    api.total = 10                                         # reports more than it returns
    with pytest.raises(ns.NeuroStoreError, match="retrieved 4 base studies but NeuroStore reported 10"):
        ns.cmd_search(review, ns.Client())


def test_a_frozen_search_must_be_the_same_search(review, api):
    ns.cmd_search(review, ns.Client())
    frozen = review.parent / "frozen_search.json"
    (review / "search" / "neurostore_search_log.json").rename(frozen)
    (review / "review.yaml").write_text(REVIEW_YAML.replace("    query:", "    snapshot: ../frozen_search.json\n    query:"))
    api.calls.clear()
    out = ns.cmd_search(review)
    assert out["frozen"] and out["pmids"] == 3 and not api.calls                    # nothing fetched
    (review / "review.yaml").write_text(REVIEW_YAML.replace("    query:", "    snapshot: ../frozen_search.json\n"
                                                            "    search_full_text: true\n    query:"))
    with pytest.raises(ns.NeuroStoreError, match="was searched with"):
        ns.cmd_search(review)


def test_the_pubmed_script_fetches_records_for_neurostores_candidates(review, api, monkeypatch):
    ns.cmd_search(review, ns.Client())
    seen = {}

    def fake_run(review_dir, query, pmids, date_from, date_to, email, client=None, neurostore_pmids=None):
        seen.update(query=query, pmids=pmids, neurostore_pmids=neurostore_pmids)
        return {"missing_from_efetch": []}
    monkeypatch.setattr(pubmed, "run", fake_run)
    assert quiet(pubmed.main, [str(review)]) == 0
    assert seen == {"query": None, "pmids": [], "neurostore_pmids": PMIDS}


def test_records_take_one_version_per_study_and_only_its_results(review, api):
    out = ns.cmd_records(review, ns.Client(), pmids=PMIDS)
    assert out["with_analyses"] == 1 and out["by_source"] == {"study_schema": 1}
    assert out["unavailable"] == {"no_kept_analyses": 1, "not_in_neurostore": 1}
    rec = json.loads((review / "neurostore" / "records" / "11111111.analyses.json").read_text())
    assert rec["neurostore"]["source"] == "study_schema" and rec["neurostore"]["version_id"] == "v-ss"
    # Compose's parse, in the paper's order; the anchor (a seed region) is not a finding.
    assert [a["key"] for a in rec["analyses"]] == ["a1", "a2"]
    assert rec["analyses"][1]["table_id"] == "T2"
    assert rec["analyses"][0]["points"][0] == {"coordinates": [1.0, 2.0, 3.0], "space": "MNI",
                                              "values": [{"value": 3.1, "kind": "z-statistic"}]}
    assert not (review / "neurostore" / "records" / "22222222.analyses.json").exists()
    rows = (review / "neurostore" / "unavailable.csv").read_text().splitlines()
    assert rows[1:] == ["22222222,no_kept_analyses,study_schema",
                        "33333333,not_in_neurostore,"]


def test_records_are_frozen_once_fetched(review, api):
    ns.cmd_records(review, ns.Client(), pmids=PMIDS)
    api.studies["v-ss"]["analyses"].append(analysis("a3", order=3))                # NeuroStore re-parses
    api.calls.clear()
    ns.cmd_records(review, ns.Client(), pmids=PMIDS)
    assert not api.calls                                                          # read from the snapshot
    rec = json.loads((review / "neurostore" / "records" / "11111111.analyses.json").read_text())
    assert [a["key"] for a in rec["analyses"]] == ["a1", "a2"]


def test_records_from_autonimas_snapshot_fetch_nothing(review, api):
    """A frozen comparison: the same coordinates autonima's NeuroStore run used."""
    snap = {"schema": 1, "options": {"sources": list(ns.SOURCES), "roles": ["result"], "base_url": ns.API},
            "studies": {"11111111": {"pmid": "11111111", "base_study_id": "bs1", "version_id": "v9",
                                     "source": "nuextract-v21", "analyses": [
                                         {"neurostore_id": "z1", "name": "n", "description": None, "role": "result",
                                          "table_id": None, "table_label": None,
                                          "points": [{"coordinates": [1.0, 2.0, 3.0], "space": "TAL",
                                                      "values": [{"value": 4.0, "kind": "t-statistic"}]}]}]},
                        "22222222": {"pmid": "22222222", "unavailable": "no_coordinates"}}}
    (review.parent / "autonima_snapshot.json").write_text(json.dumps(snap))
    (review / "review.yaml").write_text(REVIEW_YAML.replace("  neurostore: {}", "  neurostore:\n"
                                                            "    snapshot: ../autonima_snapshot.json"))
    out = ns.cmd_records(review, pmids=PMIDS)
    assert not api.calls and out["by_source"] == {"nuextract-v21": 1}
    assert out["unavailable"] == {"no_coordinates": 1, "not_in_snapshot": 1}


def test_the_ledger_imports_neurostore_records(review, api):
    """End to end: search, abstract decisions, records, import; analyses keep NeuroStore's ids."""
    (review / "search").mkdir()
    recs = pubmed.parse_pubmed_xml((FIX / "pubmed_efetch.xml").read_bytes())
    (review / "search" / "records.jsonl").write_text("".join(json.dumps(r) + "\n" for r in recs))
    assert quiet(ledger.main, ["register", str(review)]) == 0
    rv = ledger.Review(review)
    assert rv.criteria["extraction"]["payload"]["neurostore"] == {}
    (review / "decisions").mkdir()
    rows = [{"stage": "abstract", "pmid": p, "decision": "include", "criteria": {"I1": "met"}, "reason": "x",
             "criteria_hash": rv.criteria["abstract"]["hash"], "input_hash": rv.input_hash("abstract", p),
             "protocol_version": 1} for p in PMIDS]
    (review / "decisions" / "abstract.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    assert ns.cmd_records(review, ns.Client())["studies"] == 3          # the studies that passed abstracts
    rows = [{"stage": "fulltext", "pmid": "11111111", "decision": "include", "criteria": {"I1": "met"},
             "reason": "x", "criteria_hash": rv.criteria["fulltext"]["hash"],
             "input_hash": rv.input_hash("fulltext", "11111111"), "protocol_version": 1}]
    (review / "decisions" / "fulltext.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    report = ledger.cmd_import_analyses(ledger.Review(review), "neurostore")
    assert report["imported"] == 1 and report["analyses"] == 2 and report["points"] == 3
    a = json.loads((review / "analyses" / "11111111.json").read_text())
    assert [x["analysis_id"] for x in a["analyses"]] == ["11111111-a1", "11111111-a2"]
    assert a["agent"] == "neurostore" and a["protocol_version"] == 1
    assert {p["verification"] for x in a["analyses"] for p in x["points"]} == {"source"}


@pytest.mark.parametrize("change, message", [
    ("search:\n  query: q\n  neurostore: {query: x}", "not both or neither"),
    ("search:\n  neurostore: {}", "not both or neither"),
    ("search:\n  neurostore: {query: x, full_text: true}", "unknown key"),
    ("search: {query: q}\nextraction:\n  records: r\n  neurostore: {}", "keep one"),
    ("search: {query: q}\nextraction:\n  neurostore: {sources: [study_schema, pubmed]}", "unknown ['pubmed']"),
])
def test_the_ledger_rejects_unclear_neurostore_settings(tmp_path, change, message):
    rv = tmp_path / "review"
    rv.mkdir()
    (rv / "review.yaml").write_text("objective: t\n" + change + "\nscreening:\n  abstract: {inclusion: [H]}\n"
                                    "  fulltext: {inclusion: [W]}\n")
    with pytest.raises(ledger.LedgerError, match=message.replace("[", r"\[").replace("]", r"\]")):
        ledger.Review(rv)


TRANSLATED_YAML = REVIEW_YAML.replace("""  neurostore:
    query: '"emotion regulation" AND fMRI'""", """  query: '("emotion regulation"[tiab] OR reappraisal*[tiab]) AND Humans[mh] NOT review[tiab]'
  neurostore: {}""")


class QueryAPI(FakeAPI):
    """Answers each search by its query and scope, to check what was sent."""

    def __init__(self, answers):
        super().__init__()
        self.answers = answers

    def __call__(self, url):
        parsed = urllib.parse.urlparse(url)
        q = dict(urllib.parse.parse_qsl(parsed.query))
        self.calls.append((parsed.path, q))
        rows = [{"id": f"bs{p}", "pmid": p} for p in self.answers[(q["search"], q["search_full_text"])]]
        return json.dumps({"metadata": {"total_count": len(rows)}, "results": rows}).encode()


def test_a_pubmed_query_is_translated_as_autonima_translates_it(review, monkeypatch):
    sent = '("emotion regulation" OR (reappraisal OR reappraisale OR reappraisaly OR reappraisalion OR ' \
           'reappraisality OR reappraisalsis OR reappraisalic)) NOT review'
    api = QueryAPI({(sent, "false"): PMIDS[:2]})
    monkeypatch.setattr(ns.Client, "_open", lambda self, url: api(url))
    (review / "review.yaml").write_text(TRANSLATED_YAML)
    out = ns.cmd_search(review, ns.Client())
    assert out["pmids"] == 2 and out["neurostore_query"] == sent
    assert out["dropped"] == ["Humans[mh]"] and out["approximated"] == ["reappraisal*[tiab]"]
    log = json.loads((review / "search" / "neurostore_search_log.json").read_text())
    assert log["params"]["query"] == sent and log["translation"]["exclude"] == ["review"]


def test_full_text_keeps_not_clauses_to_titles_and_abstracts(review, monkeypatch):
    """NeuroStore applies NOT to the whole text, which would drop every paper that cites a review."""
    include = '"emotion regulation" OR (reappraisal OR reappraisale OR reappraisaly OR reappraisalion OR ' \
              'reappraisality OR reappraisalsis OR reappraisalic)'
    api = QueryAPI({(include, "true"): PMIDS, ("review", "false"): ["22222222"]})
    monkeypatch.setattr(ns.Client, "_open", lambda self, url: api(url))
    (review / "review.yaml").write_text(TRANSLATED_YAML.replace("  neurostore: {}",
                                                                "  neurostore: {search_full_text: true}"))
    out = ns.cmd_search(review, ns.Client())
    assert (review / "search" / "neurostore_pmids.txt").read_text().split() == ["11111111", "33333333"]
    log = json.loads((review / "search" / "neurostore_search_log.json").read_text())["translation"]
    assert log["exclude_scope"] == "title_abstract" and log["removed_by_exclusion"] == 1
    assert {(q["search"], q["search_full_text"]) for _, q in api.calls} == {(include, "true"), ("review", "false")}
    assert out["pmids"] == 2


def test_the_pubmed_script_never_runs_a_translated_query_on_pubmed(review, monkeypatch):
    (review / "review.yaml").write_text(TRANSLATED_YAML)
    (review / "search").mkdir()
    (review / "search" / "neurostore_pmids.txt").write_text("11111111\n")
    seen = {}

    def fake_run(review_dir, query, pmids, date_from, date_to, email, client=None, neurostore_pmids=None):
        seen.update(query=query, neurostore_pmids=neurostore_pmids)
        return {"missing_from_efetch": []}
    monkeypatch.setattr(pubmed, "run", fake_run)
    assert quiet(pubmed.main, [str(review)]) == 0
    assert seen == {"query": None, "neurostore_pmids": ["11111111"]}


def test_a_malformed_pmid_is_logged_not_carried(review, api):
    """NeuroStore returned "29083990-DUPLICATE" for a duplicate base study; sorting PMIDs as
    numbers crashed the search."""
    api.search_results.append({"id": "bsdup", "pmid": "11111111-DUPLICATE", "name": "dup"})
    api.search_results.append({"id": "bsodd", "pmid": "PMC123", "name": "odd"})
    api.total = len(api.search_results)
    out = ns.cmd_search(review, ns.Client())
    assert out["pmids"] == 3 and out["malformed_pmid"] == ["11111111-DUPLICATE", "PMC123"]
    assert (review / "search" / "neurostore_pmids.txt").read_text().split() == PMIDS
    log = json.loads((review / "search" / "neurostore_search_log.json").read_text())
    assert [(m["pmid"], m["number_also_found"]) for m in log["malformed_pmid"]] == [
        ("11111111-DUPLICATE", True), ("PMC123", False)]


def test_imaging_terms_are_flagged_in_a_neurostore_query():
    q = '("cue reactivity" OR craving) AND (fMRI OR "functional magnetic resonance" OR "functional MRI" OR PET)'
    assert ns.imaging_terms(q) == ["fMRI", "functional magnetic resonance", "functional MRI", "PET"]
    assert ns.imaging_terms('"cue reactivity" OR craving OR "pet ownership"') == []


def test_search_and_count_warn_about_an_imaging_clause(review, monkeypatch):
    sent = '"emotion regulation" AND fMRI'
    api = QueryAPI({(sent, "false"): PMIDS[:2], (sent, "true"): PMIDS})
    monkeypatch.setattr(ns.Client, "_open", lambda self, url: api(url))
    out = ns.cmd_search(review, ns.Client())
    assert out["imaging_terms"] == ["fMRI"] and "Leave imaging terms out" in out["warning"]
    count = ns.cmd_count(review, ns.Client())
    assert count["title_abstract"] == 2 and count["full_text"] == 3 and count["full_text_ratio"] == 1.5
    assert count["searching"] == "title_abstract" and count["imaging_terms"] == ["fMRI"]
    assert all(q["page_size"] == "1" for _, q in api.calls[-2:])


def test_the_ledger_check_reports_imaging_terms_without_failing(review, monkeypatch):
    monkeypatch.setattr("shutil.which", lambda cli: None)       # no judge CLI needed here
    out = ledger.cmd_check(ledger.Review(review))
    row = next(c for c in out["checks"] if c["check"] == "neurostore_query")
    assert not row["ok"] and not row["required"] and "['fMRI']" in row["detail"]


def _hybrid_review(review, fallback):
    """Three studies through full text; NeuroStore has analyses for one of them only."""
    yaml = REVIEW_YAML.replace("  neurostore: {}", f"  neurostore: {{fallback: {fallback}}}") if fallback \
        else REVIEW_YAML
    (review / "review.yaml").write_text(yaml)
    (review / "search").mkdir()
    recs = pubmed.parse_pubmed_xml((FIX / "pubmed_efetch.xml").read_bytes())
    (review / "search" / "records.jsonl").write_text("".join(json.dumps(r) + "\n" for r in recs))
    for p in PMIDS[1:]:                                   # papers with a coordinate table
        d = review / "docs" / p
        (d / "tables").mkdir(parents=True)
        (d / "text.md").write_text("# Paper\nMethods. Results in Table 1.")
        (d / "meta.json").write_text(json.dumps({"text_sha256": p, "source": "pmc", "complete": True}))
        (d / "tables" / "t1.json").write_text(json.dumps({
            "table_id": "t1", "label": "Table 1", "caption": "Peaks", "coordinate_candidate": True,
            "duplicate_of": None, "has_data": True, "content_sha256": p, "grid": [["x", "y", "z"], ["1", "2", "3"]]}))
    assert quiet(ledger.main, ["register", str(review)]) == 0
    rv = ledger.Review(review)
    (review / "decisions").mkdir()
    for stage in ("abstract", "fulltext"):
        rows = [{"stage": stage, "pmid": p, "decision": "include", "criteria": {"I1": "met"}, "reason": "x",
                 "criteria_hash": rv.criteria[stage]["hash"], "input_hash": rv.input_hash(stage, p),
                 "protocol_version": 1} for p in PMIDS]
        (review / "decisions" / f"{stage}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))


def test_records_mode_refuses_judged_extraction_without_the_fallback(review, api):
    _hybrid_review(review, None)
    ns.cmd_records(review, ns.Client())
    ledger.cmd_import_analyses(ledger.Review(review), "neurostore")
    with pytest.raises(ledger.LedgerError, match="fallback: judged"):
        ledger.cmd_batches(ledger.Review(review), "extraction", 1, None, False)
    ext = ledger.cmd_status(ledger.Review(review))["extraction"]
    assert ext["pending"] == 2 and ext["pending_without_record"] == 2 and ext["fallback"] == "none"


def test_the_hybrid_fallback_hands_judges_only_what_neurostore_lacks(review, api):
    _hybrid_review(review, "judged")
    rv = ledger.Review(review)
    assert rv.criteria["extraction"]["payload"]["neurostore"] == {"fallback": "judged"}
    # Before records has looked anything up, nothing is judged: NeuroStore comes first.
    assert ledger.cmd_batches(rv, "extraction", 1, None, False) == []
    ns.cmd_records(review, ns.Client())
    report = ledger.cmd_import_analyses(ledger.Review(review), "neurostore")
    assert report["imported"] == 1 and sorted(report["no_record"]) == PMIDS[1:]
    paths = ledger.cmd_batches(ledger.Review(review), "extraction", 1, None, False)
    batched = sorted(json.loads(p.read_text())["items"][0]["pmid"] for p in paths)
    assert batched == PMIDS[1:]                      # no_kept_analyses and not_in_neurostore
    ext = ledger.cmd_status(ledger.Review(review))["extraction"]
    assert ext["fallback"] == "judged" and ext["pending_without_record"] == 2


@pytest.mark.parametrize("change, message", [
    ("search: {query: q}\nextraction:\n  neurostore: {fallback: maybe}", "fallback must be none"),
    ("search: {query: q}\nextraction:\n  neurostore: {fallback: judged}\nscreening:\n  abstract: {inclusion: [H]}\n"
     "  fulltext: {inclusion: [W], select_analyses: true}", "cannot be combined"),
])
def test_the_ledger_rejects_unclear_fallbacks(tmp_path, change, message):
    rv = tmp_path / "review"
    rv.mkdir()
    body = "objective: t\n" + change
    if "screening:" not in change:
        body += "\nscreening:\n  abstract: {inclusion: [H]}\n  fulltext: {inclusion: [W]}\n"
    (rv / "review.yaml").write_text(body + "\n")
    with pytest.raises(ledger.LedgerError, match=message):
        ledger.Review(rv)


# --------------------------------------------------------------------------- #
# NeuroStore records instead of full text (fulltext.sources: [{type: neurostore}])
# --------------------------------------------------------------------------- #

gather = load("gather_fulltext", SKILLS / "fulltext-sources/scripts/gather_fulltext.py")
single = load("single_response", SKILLS / "cbma-review/scripts/single_response.py")

RECORDS_YAML = REVIEW_YAML + "fulltext:\n  sources:\n    - type: neurostore\n"
WHOLE_BRAIN = {"spatial_scope": "whole_brain", "n": 24, "has_patients": False, "has_healthy": True,
               "contrast": {"kind": "contrast", "positive": {"name": ["Reappraise"]}, "negative": {"name": ["Look"]}},
               "task": {"text": ["Emotion Regulation Task"]}, "coordinate_space": "MNI"}


class FeatureAPI(FakeAPI):
    """FakeAPI plus the analysis query: features for paper bs1's Compose parse, analysis a1 only."""

    def __init__(self):
        super().__init__()
        self.features = {"bs1": {"study": "v-ss", "base_study": "bs1", "analyses": [
            {"id": "a1", "name": "contrast a1", "features": WHOLE_BRAIN}]}}
        self.posts = []

    def handle(self, url, body=None):
        if body is None:
            return self(url)
        query = json.loads(body)
        self.posts.append(query)
        assert url.endswith("/analysis-queries/") and query["paginate"] is False and query["detail"] == "features"
        rows = [self.features[b] for b in query["base_study_ids"] if b in self.features]
        return json.dumps({"metadata": {"total_count": len(rows)}, "results": rows}).encode()


@pytest.fixture
def fapi(monkeypatch):
    fake = FeatureAPI()
    monkeypatch.setattr(ns.Client, "_open", lambda self, url, body=None: fake.handle(url, body))
    return fake


def _records_review(review, sources_yaml="    - type: neurostore\n"):
    (review / "review.yaml").write_text(REVIEW_YAML + "fulltext:\n  sources:\n" + sources_yaml)
    (review / "search").mkdir(exist_ok=True)
    recs = pubmed.parse_pubmed_xml((FIX / "pubmed_efetch.xml").read_bytes())
    (review / "search" / "records.jsonl").write_text("".join(json.dumps(r) + "\n" for r in recs))
    return {r["pmid"]: r for r in recs}


def test_records_write_each_studys_neurostore_record(review, fapi):
    meta = _records_review(review)
    out = ns.cmd_records(review, ns.Client(), pmids=PMIDS)
    assert out["text_records"]["ready"] == 1
    assert out["text_records"]["unavailable"] == {"no_kept_analyses": 1, "not_in_neurostore": 1}
    [post] = fapi.posts
    assert post["base_study_ids"] == ["bs1"] and post["query"] == {}
    text = (review / "neurostore" / "records" / "11111111.md").read_text()
    assert text.startswith("NEUROSTORE RECORD") and f"Title: {meta['11111111']['title']}" in text
    # Named by the analysis id selection uses; a1 has features, a2 none.
    assert "Analysis 11111111-a1: contrast a1" in text and "Model fit over: whole brain" in text
    assert "Contrast: Reappraise > Look [contrast]" in text
    assert "Analysis 11111111-a2: contrast a2\n  No features were extracted for this analysis." in text
    status = json.loads((review / "neurostore" / "text_records.json").read_text())
    assert status["record_format"] == "neurostore-record-v4"
    assert status["studies"]["11111111"]["status"] == "ready"
    assert status["studies"]["11111111"]["analyses_with_features"] == 1
    assert status["studies"]["33333333"] == {"status": "unavailable", "reason": "not_in_neurostore",
                                             "detail": "no NeuroStore analyses with coordinates"}
    # Each analysis's block becomes its description at import, for selection.
    rec = json.loads((review / "neurostore" / "records" / "11111111.analyses.json").read_text())
    assert rec["analyses"][0]["document"].startswith("Analysis 11111111-a1: contrast a1\n  Contrast:")


def test_a_review_that_reads_articles_keeps_its_records_file(review, fapi):
    ns.cmd_records(review, ns.Client(), pmids=PMIDS)
    rec = json.loads((review / "neurostore" / "records" / "11111111.analyses.json").read_text())
    assert all("document" not in a for a in rec["analyses"])
    assert not fapi.posts and not (review / "neurostore" / "text_records.json").exists()


def test_a_study_without_features_has_no_record(review, fapi):
    _records_review(review)
    fapi.features = {}
    out = ns.cmd_records(review, ns.Client(), pmids=PMIDS)
    assert out["text_records"]["unavailable"]["no_features"] == 1
    assert not (review / "neurostore" / "records" / "11111111.md").exists()
    fapi.features = {"bs1": {"study": "v-other", "base_study": "bs1", "analyses": [{"id": "x", "features": {}}]}}
    (review / "neurostore" / "features.json").unlink()
    out = ns.cmd_records(review, ns.Client(), pmids=PMIDS)
    assert out["text_records"]["unavailable"]["features_for_other_version"] == 1


def test_features_are_frozen_once_fetched(review, fapi):
    _records_review(review)
    ns.cmd_records(review, ns.Client(), pmids=PMIDS)
    before = (review / "neurostore" / "records" / "11111111.md").read_bytes()
    fapi.features["bs1"]["analyses"][0]["features"] = {"spatial_scope": "roi"}       # NeuroStore re-extracts
    fapi.posts.clear()
    ns.cmd_records(review, ns.Client(), pmids=PMIDS)
    assert not fapi.posts and (review / "neurostore" / "records" / "11111111.md").read_bytes() == before


def test_features_from_autonimas_snapshot_fetch_nothing(review, fapi):
    snap = {"schema": 1, "base_url": "https://neurostore.org/api", "papers": {
        "bs1": {"fetched_at": "2026-11-11", "studies": {"v-ss": {"a2": {"name": "contrast a2",
                                                                       "features": {"spatial_scope": "roi"}}}}}}}
    (review.parent / "autonima_features.json").write_text(json.dumps(snap))
    _records_review(review, "    - type: neurostore\n      snapshot: ../autonima_features.json\n")
    out = ns.cmd_records(review, ns.Client(), pmids=PMIDS)
    assert not fapi.posts and out["text_records"]["ready"] == 1
    text = (review / "neurostore" / "records" / "11111111.md").read_text()
    assert "Model fit over: region of interest" in text


def test_gathering_reads_the_record_and_falls_back_only_where_there_is_none(review, fapi, tmp_path):
    records = _records_review(review)
    ns.cmd_records(review, ns.Client(), pmids=PMIDS)
    entries = gather.gather(review, PMIDS, gather.build_sources(ns.load_spec(review), review, records))
    by = {e["pmid"]: e for e in entries}
    assert by["11111111"]["status"] == "available" and by["11111111"]["source"] == "neurostore"
    meta = json.loads((review / "docs" / "11111111" / "meta.json").read_text())
    assert meta["complete"] and meta["format"] == "neurostore" and meta["n_tables"] == 0
    assert by["22222222"]["status"] == "unavailable"
    assert by["22222222"]["attempts"][0]["reason"].startswith("no NeuroStore record: no_kept_analyses")
    # With a folder after it, a study NeuroStore has no record of is read from its article.
    folder = tmp_path / "articles"
    folder.mkdir()
    (folder / "22222222.txt").write_text("Methods. " * 500)
    _records_review(review, f"    - type: neurostore\n    - type: local\n      path: {folder}\n      format: text\n")
    entries = gather.gather(review, PMIDS, gather.build_sources(ns.load_spec(review), review, records))
    by = {e["pmid"]: e for e in entries}
    assert by["11111111"]["source"] == "neurostore" and by["22222222"]["source"].startswith("local")


def test_gathering_before_records_is_refused(review):
    records = _records_review(review)
    with pytest.raises(SystemExit, match="neurostore.py records"):
        gather.build_sources(ns.load_spec(review), review, records)


@pytest.mark.parametrize("sources, message", [
    ("    - type: pmc\n    - type: neurostore\n", "first"),
    ("    - type: neurostore\n      roles: [result]\n", "unknown key"),
])
def test_the_ledger_rejects_unclear_record_sources(review, sources, message):
    _records_review(review, sources)
    with pytest.raises(ledger.LedgerError, match=message):
        ledger.Review(review)


def test_records_need_neurostores_analyses(review):
    (review / "review.yaml").write_text(REVIEW_YAML.replace("extraction:\n  neurostore: {}\n", "")
                                        + "fulltext:\n  sources:\n    - type: neurostore\n")
    with pytest.raises(ledger.LedgerError, match="needs extraction.neurostore"):
        ledger.Review(review)


def test_reading_records_moves_only_the_full_text_and_selection_hashes(review):
    _records_review(review, "    - type: pmc\n")
    articles = ledger.Review(review).criteria
    _records_review(review)
    records = ledger.Review(review).criteria
    for stage in ("abstract", "extraction"):
        assert records[stage]["hash"] == articles[stage]["hash"]
    for stage in ("fulltext", "selection"):
        assert records[stage]["hash"] != articles[stage]["hash"]
        assert records[stage]["payload"]["record_guidance"] == ledger.record_guidance_hash()
        assert "record_guidance" not in articles[stage]["payload"]


def test_full_text_judges_get_the_record_guidance(review, fapi):
    records = _records_review(review)
    assert quiet(ledger.main, ["register", str(review)]) == 0
    rv = ledger.Review(review)
    (review / "decisions").mkdir()
    rows = [{"stage": "abstract", "pmid": p, "decision": "include", "criteria": {"I1": "met"}, "reason": "x",
             "criteria_hash": rv.criteria["abstract"]["hash"], "input_hash": rv.input_hash("abstract", p),
             "protocol_version": 1} for p in PMIDS]
    (review / "decisions" / "abstract.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    ns.cmd_records(review, ns.Client())
    gather.write_index(review, gather.gather(review, PMIDS, gather.build_sources(ns.load_spec(review), review, records)))
    [path] = ledger.cmd_batches(ledger.Review(review), "fulltext", 10, None, False)
    batch = json.loads(path.read_text())
    assert batch["record_guidance"] == ledger.RECORD_GUIDANCE
    assert [(i["pmid"], i["source"]) for i in batch["items"]] == [("11111111", "neurostore")]
    prepared = single.prepare(path, SKILLS)
    assert "## Scientific skill supplement: reading NeuroStore records" in prepared["system"]
    assert "Silence is not failure" in prepared["system"]
    assert "record_guidance" not in prepared["prompt"]
    status = ledger.cmd_status(ledger.Review(review))["fulltext_retrieval"]
    assert status["by_source"] == {"neurostore": 1}
    assert status["without_neurostore_record"] == {"no_kept_analyses": 1, "not_in_neurostore": 1}


def test_combined_mode_reads_the_record_and_each_analysis_by_its_features(review, fapi):
    records = _records_review(review)
    (review / "review.yaml").write_text((review / "review.yaml").read_text().replace(
        "fulltext: {inclusion: [Whole brain]}", "fulltext: {inclusion: [Whole brain], select_analyses: true}")
        + "selection:\n  targets:\n    - {name: regulate, inclusion: [Regulation contrast]}\n")
    assert quiet(ledger.main, ["register", str(review)]) == 0
    rv = ledger.Review(review)
    (review / "decisions").mkdir()
    rows = [{"stage": "abstract", "pmid": p, "decision": "include", "criteria": {"I1": "met"}, "reason": "x",
             "criteria_hash": rv.criteria["abstract"]["hash"], "input_hash": rv.input_hash("abstract", p),
             "protocol_version": 1} for p in PMIDS]
    (review / "decisions" / "abstract.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    ns.cmd_records(review, ns.Client())
    gather.write_index(review, gather.gather(review, PMIDS, gather.build_sources(ns.load_spec(review), review, records)))
    assert ledger.cmd_import_analyses(ledger.Review(review), "neurostore")["imported"] == 1
    [path] = ledger.cmd_batches(ledger.Review(review), "fulltext", 10, None, False)
    batch = json.loads(path.read_text())
    assert batch["skill"] == "screen-and-select" and batch["record_guidance"] == ledger.RECORD_GUIDANCE
    [item] = batch["items"]
    a1, a2 = item["analyses"]
    assert a1["analysis_id"] == "11111111-a1" and "Model fit over: whole brain" in a1["description"]
    assert "No features were extracted" in a2["description"]


def _reparse_review(review, fapi, tmp_path, reparse=True, sources="    - type: neurostore\n    - type: local\n"):
    """A records review, combined mode, with study 11111111's NeuroStore parse sent back to its article."""
    folder = tmp_path / "articles"
    folder.mkdir(exist_ok=True)
    (folder / "11111111.html").write_text("<html><body>" + "<p>Methods. Reappraise versus look.</p>" * 200
                                          + "<table><caption>Table 1. Peaks</caption><tr><th>x</th><th>y</th><th>z</th></tr>"
                                            "<tr><td>1</td><td>2</td><td>3</td></tr></table></body></html>")
    records = _records_review(review, sources + (f"      path: {folder}\n" if "local" in sources else ""))
    yaml = (review / "review.yaml").read_text().replace(
        "fulltext: {inclusion: [Whole brain]}", "fulltext: {inclusion: [Whole brain], select_analyses: true}")
    if reparse:
        yaml = yaml.replace("extraction:\n  neurostore: {}", 'extraction:\n  neurostore: {reparse: ["11111111"]}')
    (review / "review.yaml").write_text(yaml + "selection:\n  targets:\n    - {name: regulate, inclusion: [Regulation contrast]}\n")
    return records


def _through_retrieval(review, records):
    assert quiet(ledger.main, ["register", str(review)]) == 0
    rv = ledger.Review(review)
    (review / "decisions").mkdir(exist_ok=True)
    rows = [{"stage": "abstract", "pmid": p, "decision": "include", "criteria": {"I1": "met"}, "reason": "x",
             "criteria_hash": rv.criteria["abstract"]["hash"], "input_hash": rv.input_hash("abstract", p),
             "protocol_version": 1} for p in PMIDS]
    (review / "decisions" / "abstract.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    ns.cmd_records(review, ns.Client())
    gather.write_index(review, gather.gather(review, PMIDS, gather.build_sources(ns.load_spec(review), review, records)))


def test_a_reparsed_study_is_read_from_its_article_and_extracted_by_judges(review, fapi, tmp_path):
    records = _reparse_review(review, fapi, tmp_path)
    _through_retrieval(review, records)
    index = {e["pmid"]: e for e in ledger.read_jsonl(review / "fulltext" / "index.jsonl")}
    assert index["11111111"]["source"].startswith("local")
    assert index["11111111"]["attempts"][0]["reason"] == "reparse requested: read from the article"
    rv = ledger.Review(review)
    report = ledger.cmd_import_analyses(rv, "neurostore")
    assert report["reparse"] == ["11111111"] and report["imported"] == 0
    # Combined mode: the judges extract it after retrieval, before full-text screening.
    assert ledger.Review(review).pending("fulltext") == []
    paths = ledger.cmd_batches(ledger.Review(review), "extraction", 1, None, False)
    assert [json.loads(p.read_text())["items"][0]["pmid"] for p in paths] == ["11111111"]
    ext = ledger.cmd_status(ledger.Review(review))["extraction"]
    assert ext["reparse"] == {"studies": 1, "pending": 1, "without_text": 0}


def test_a_reparse_moves_only_that_studys_hashes(review, fapi, tmp_path):
    records = _reparse_review(review, fapi, tmp_path, reparse=False)
    _through_retrieval(review, records)
    before = ledger.Review(review)
    hashes = {s: before.criteria[s]["hash"] for s in ledger.STAGES}
    inputs = {p: before.input_hash("extraction", p) for p in PMIDS}
    yaml = (review / "review.yaml").read_text().replace(
        "extraction:\n  neurostore: {}", 'extraction:\n  neurostore: {reparse: ["22222222"]}')
    (review / "review.yaml").write_text(yaml)
    after = ledger.Review(review)
    assert {s: after.criteria[s]["hash"] for s in ledger.STAGES} == hashes
    changed = {p for p in PMIDS if after.input_hash("extraction", p) != inputs[p]}
    assert changed <= {"22222222"}


def test_a_reparse_needs_somewhere_to_read_the_article(review, fapi, tmp_path):
    _reparse_review(review, fapi, tmp_path, sources="    - type: neurostore\n")
    with pytest.raises(ledger.LedgerError, match="nothing after neurostore"):
        ledger.Review(review)
