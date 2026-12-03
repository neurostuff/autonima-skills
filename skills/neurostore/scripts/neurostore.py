"""NeuroStore as a review's search index and its source of coordinates. Standard library plus PyYAML.

    python neurostore.py search  REVIEW    # search.neurostore     -> search/neurostore_pmids.txt
    python neurostore.py records REVIEW    # extraction.neurostore -> neurostore/records/<pmid>.analyses.json
    python neurostore.py count   REVIEW    # how many studies the query finds, in titles and abstracts and in full text

`search` runs the review's NeuroStore query (titles and abstracts, or full text), checks that
every result was retrieved, and writes the PMIDs. The query is search.neurostore.query as written,
or the review's PubMed query (search.query) translated exactly as autonima translates it
(translate.py). In a full-text search, a translated query's top-level NOT clauses are kept to
titles and abstracts, as PubMed scoped them. The PubMed script then fetches their records,
so every later stage reads the same records as a PubMed search would give it. With
`search.neurostore.snapshot`, the PMIDs come from an earlier search's log instead, which must
have run the same query: a frozen search for comparisons.

`records` takes, for each study that passed abstract screening, the analyses of one NeuroStore
version: the first, in `sources` order, that has coordinates, keeping analyses whose role is in
`roles`. They are written in the records format that `ledger.py import-analyses` reads. What each
study used is frozen in neurostore/analyses.json and reused on later runs, because NeuroStore
updates its parses in place. With `extraction.neurostore.snapshot`, records come from a frozen
snapshot (this script's, or autonima's outputs/neurostore_analyses.json) and nothing is fetched.

When the review reads NeuroStore's records instead of full text (a `type: neurostore` entry in
`fulltext.sources`), `records` also fetches the features NeuroStore extracted for those analyses
(the analysis query), frozen in neurostore/features.json, and writes each study's record,
neurostore/records/<pmid>.md: its title and abstract, then each analysis, named by the id
selection uses, with its features. Each analysis's own block also goes into the records file as
its `document`, which import-analyses makes the analysis's description, so selection judges read
the features too. neurostore/text_records.json says which studies have a record and why the
others have none. With the source's `snapshot`, features come from a frozen file (this script's
neurostore/features.json, or autonima's outputs/neurostore_features.json).
"""

from __future__ import annotations

import argparse
import concurrent.futures as cf
import csv
import datetime as dt
import hashlib
import json
import math
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from collections import Counter
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import features as features_mod  # noqa: E402
import translate  # noqa: E402

API = "https://neurostore.org/api"
# Compose's current parse first, then earlier extractions by how closely they recovered
# NeuroMetaBench's expert-curated peaks, then the database sources (as in autonima).
SOURCES = ("study_schema", "nuextract-v21", "llm", "neurostore", "pubget", "nuextract-v19", "neuroquery",
           "neurosynth")
ROLES = ("result", "anchor", "localization", "reference", "other")
VALUE_KINDS = {"z": "z-statistic", "t": "t-statistic", "f": "f-statistic", "r": "correlation", "p": "p-value",
               "beta": "beta"}
SNAPSHOT_SCHEMA = 1

# Imaging-method words. NeuroStore indexes neuroimaging studies only, and data_type: coordinate
# already requires coordinates, so a clause of these mostly drops studies whose abstract names the
# method differently ("BOLD", "magnetic resonance imaging") or not at all. In the cue-reactivity
# pilot it cost 15 of 38 missed benchmark studies.
IMAGING_TERMS = re.compile(
    r"\b(f?MRI|functional magnetic resonance|magnetic resonance|functional MRI|(?-i:PET)|positron emission"
    r"|neuroimaging|BOLD|fNIRS|SPECT|imaging)\b", re.I)


def imaging_terms(query: str) -> List[str]:
    """The imaging-method words in a NeuroStore query, as written, de-duplicated in order."""
    seen: List[str] = []
    for m in IMAGING_TERMS.finditer(query or ""):
        if m.group(0).lower() not in [x.lower() for x in seen]:
            seen.append(m.group(0))
    return seen


class NeuroStoreError(Exception):
    pass


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


class Client:
    """GET-only, with retries on server errors and rate limits. A 404 is None, not an error."""

    def __init__(self, base_url: str = API, timeout: float = 60, retries: int = 4, delay: float = 2.0):
        self.base_url, self.timeout, self.retries, self.delay = base_url.rstrip("/"), timeout, retries, delay
        self.n_requests = 0

    def _open(self, url: str, body: Optional[bytes] = None) -> bytes:
        headers = {"Accept": "application/json", "User-Agent": "neurosynth-synthesizer"}
        if body is not None:
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=body, headers=headers)
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            return resp.read()

    def get(self, path: str, params: Optional[dict] = None) -> Optional[dict]:
        url = f"{self.base_url}/{path.lstrip('/')}" + (f"?{urllib.parse.urlencode(params)}" if params else "")
        return self._request(url)

    def post(self, path: str, body: dict) -> Optional[dict]:
        return self._request(f"{self.base_url}/{path.lstrip('/')}", json.dumps(body).encode())

    def analysis_features(self, base_study_ids: List[str]) -> List[dict]:
        """Every analysis with features that these papers have: an empty analysis query restricted to
        the papers, listed in one response. Each result is {study, base_study, analyses: [{id, name,
        features}]}; a paper without features is absent. Checked against the count NeuroStore reports."""
        if not base_study_ids:
            return []
        data = self.post("analysis-queries/", {"query": {}, "base_study_ids": sorted(set(base_study_ids)),
                                                "paginate": False, "detail": "features"})
        if data is None:
            raise NeuroStoreError("analysis-queries returned 404")
        results = data.get("results") or []
        reported = (data.get("metadata") or {}).get("total_count")
        if reported is not None and reported != len(results):
            raise NeuroStoreError(f"the analysis query listed {len(results)} studies but reported {reported}")
        return results

    def _request(self, url: str, body: Optional[bytes] = None) -> Optional[dict]:
        last = None
        for attempt in range(self.retries):
            self.n_requests += 1
            try:
                return json.loads(self._open(url) if body is None else self._open(url, body))
            except urllib.error.HTTPError as exc:
                if exc.code == 404:
                    return None
                if exc.code < 500 and exc.code != 429:
                    raise NeuroStoreError(f"{'POST' if body else 'GET'} {url} returned {exc.code}") from exc
                last = exc
            except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
                last = exc
            if attempt + 1 < self.retries:
                time.sleep(self.delay * (attempt + 1))
        raise NeuroStoreError(f"{'POST' if body else 'GET'} {url} failed after {self.retries} attempts: {last}")

    def count(self, query: str, full_text: bool, data_type: Optional[str], year_min: Optional[int],
              year_max: Optional[int]) -> Optional[int]:
        """The total NeuroStore reports for a search, from one one-result page."""
        params = {"search": query, "search_full_text": str(bool(full_text)).lower(), "flat": "true",
                  "page_size": 1, "page": 1}
        params.update({k: v for k, v in (("data_type", data_type), ("year_min", year_min),
                                         ("year_max", year_max)) if v is not None})
        data = self.get("base-studies/", params)
        if data is None:
            raise NeuroStoreError("the base-studies search returned 404")
        return (data.get("metadata") or {}).get("total_count")

    def search(self, query: str, full_text: bool, data_type: Optional[str], year_min: Optional[int],
               year_max: Optional[int], page_size: int = 1000) -> tuple:
        """Every matching base study, and the total NeuroStore reported. Fails rather than return a
        partial set: the total must hold while paging, and the count retrieved must equal it."""
        params = {"search": query, "search_full_text": str(bool(full_text)).lower(), "flat": "true",
                  "page_size": page_size}
        params.update({k: v for k, v in (("data_type", data_type), ("year_min", year_min),
                                         ("year_max", year_max)) if v is not None})
        results, total, page = [], None, 1
        while True:
            data = self.get("base-studies/", {**params, "page": page})
            if data is None:
                raise NeuroStoreError("the base-studies search returned 404")
            reported = (data.get("metadata") or {}).get("total_count")
            if total is None:
                total = reported
            elif reported != total:
                raise NeuroStoreError(f"the total changed while paging ({total} -> {reported}); search again")
            batch = data.get("results") or []
            results += batch
            if not batch or len(results) >= (total or 0):
                break
            page += 1
        if total is not None and len(results) != total:
            raise NeuroStoreError(f"retrieved {len(results)} base studies but NeuroStore reported {total}")
        return results, total


# --------------------------------------------------------------------------- #
# review.yaml
# --------------------------------------------------------------------------- #

def load_spec(review: Path) -> dict:
    try:
        import yaml  # type: ignore
    except ImportError as exc:
        raise SystemExit("neurostore.py needs PyYAML: pip install pyyaml") from exc
    return yaml.safe_load((review / "review.yaml").read_text()) or {}


def _resolve(review: Path, value: str) -> Path:
    path = Path(value).expanduser()
    return path if path.is_absolute() else review / path


def _year(date: Optional[str]) -> Optional[int]:
    return int(str(date)[:4]) if date else None


def clean_pmid(value) -> Optional[str]:
    """A PMID as the rest of the review keys it: digits only. NeuroStore carries the odd other value,
    such as "29083990-DUPLICATE" on a duplicate base study, which is not guessed into a PMID."""
    text = str(value or "").strip()
    return text if text.isdigit() else None


# --------------------------------------------------------------------------- #
# search
# --------------------------------------------------------------------------- #

def resolve_query(spec: dict) -> Tuple[str, Optional["translate.Translation"]]:
    """The NeuroStore query to send, and the translation it came from, if any: search.neurostore.query
    as written, or search.query, a PubMed query, translated."""
    search = spec.get("search") or {}
    cfg = search.get("neurostore") or {}
    if cfg.get("query"):
        return cfg["query"], None
    if not search.get("query"):
        raise NeuroStoreError("search.neurostore needs a query: search.query (PubMed, translated) or "
                              "search.neurostore.query (NeuroStore's syntax)")
    try:
        translation = translate.translate_pubmed_query(search["query"])
    except translate.QueryTranslationError as exc:
        raise NeuroStoreError(f"search.query cannot be translated for NeuroStore: {exc}") from exc
    return translation.query, translation


def search_params(spec: dict, query: str) -> dict:
    """What defines the search; a snapshot must have been made with the same."""
    search = spec.get("search") or {}
    cfg = search.get("neurostore") or {}
    return {"query": query, "search_full_text": bool(cfg.get("search_full_text", False)),
            "data_type": cfg.get("data_type", "coordinate"), "year_min": _year(search.get("date_from")),
            "year_max": _year(search.get("date_to"))}


def cmd_search(review: Path, client: Optional[Client] = None) -> dict:
    spec = load_spec(review)
    if "neurostore" not in (spec.get("search") or {}):
        raise NeuroStoreError("review.yaml sets no search.neurostore")
    cfg = spec["search"]["neurostore"] or {}
    query, translation = resolve_query(spec)
    params = search_params(spec, query)
    translated = None if translation is None else {
        "pubmed_query": spec["search"]["query"], "dropped": translation.dropped,
        "approximated": translation.approximated, "include": translation.include, "exclude": translation.exclude}
    if cfg.get("snapshot"):
        source = _resolve(review, cfg["snapshot"])
        frozen = json.loads(source.read_text())
        if frozen.get("params") != params:
            raise NeuroStoreError(f"{source} was searched with {frozen.get('params')}, not this review's "
                                  f"{params}; use a snapshot of the same search")
        log = dict(frozen, snapshot={"path": str(source), "sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                                     "searched_at": frozen.get("searched_at")}, loaded_at=now())
    else:
        client = client or Client(cfg.get("base_url", API))
        filters = (params["data_type"], params["year_min"], params["year_max"])
        if params["search_full_text"] and translation is not None and translation.exclude:
            # NeuroStore applies NOT to every field it searches, so PubMed's `NOT review[tiab]` sent as
            # written would drop every paper whose text mentions a review. Search the rest in full
            # text, and remove what a title-and-abstract search of each NOT clause finds.
            results, total = client.search(translation.include, True, *filters)
            excluded = set()
            for clause in translation.exclude:
                excluded |= {r.get("id") for r in client.search(clause, False, *filters)[0]}
            translated.update(exclude_scope="title_abstract", matched_before_exclusion=len(results),
                              removed_by_exclusion=sum(r.get("id") in excluded for r in results))
            results = [r for r in results if r.get("id") not in excluded]
        else:
            results, total = client.search(params["query"], params["search_full_text"], *filters)
        pmids = sorted({p for p in (clean_pmid(r.get("pmid")) for r in results) if p}, key=int)
        pmid_set = set(pmids)
        # Logged, not carried and not repaired: whether its number is also a result says if it was a
        # duplicate of a study that is in anyway.
        malformed = [{"id": r.get("id"), "pmid": r.get("pmid"), "name": r.get("name"), "doi": r.get("doi"),
                      "number_also_found": next(iter(re.findall(r"\d+", str(r["pmid"]))), None) in pmid_set}
                     for r in results if r.get("pmid") and not clean_pmid(r.get("pmid"))]
        log = {"params": params, "translation": translated, "base_url": client.base_url, "searched_at": now(),
               "reported_total": total, "base_studies": len(results), "pmids": pmids, "malformed_pmid": malformed,
               # The rest of the review is keyed on PMIDs, so these cannot be carried.
               "without_pmid": [{"id": r.get("id"), "name": r.get("name"), "doi": r.get("doi")}
                                for r in results if not r.get("pmid")],
               "requests": client.n_requests}
    out = review / "search"
    out.mkdir(parents=True, exist_ok=True)
    (out / "neurostore_search_log.json").write_text(json.dumps(log, indent=1))
    (out / "neurostore_pmids.txt").write_text("".join(f"{p}\n" for p in log["pmids"]))
    report = {"pmids": len(log["pmids"]), "without_pmid": len(log.get("without_pmid", [])),
              "malformed_pmid": [m["pmid"] for m in log.get("malformed_pmid", [])],
              "frozen": bool(cfg.get("snapshot")), "written": str(out / "neurostore_pmids.txt")}
    if translation is not None:
        # The agent shows these to the user: what the PubMed query lost on the way to NeuroStore.
        report.update(neurostore_query=query, dropped=translation.dropped, approximated=translation.approximated)
    terms = imaging_terms(query)
    if terms:
        report["imaging_terms"] = terms
        report["warning"] = IMAGING_WARNING
    return report


IMAGING_WARNING = ("the query names imaging methods. NeuroStore indexes neuroimaging studies only, and the "
                   "coordinate filter already requires coordinates, so this clause mostly drops studies whose "
                   "abstract names the method differently or not at all. Leave imaging terms out of a "
                   "NeuroStore query.")


def cmd_count(review: Path, client: Optional[Client] = None) -> dict:
    """What the search would find, without writing anything: in titles and abstracts, and in full
    text. Planning shows both, so the user weighs full-text search against its cost in records."""
    spec = load_spec(review)
    if "neurostore" not in (spec.get("search") or {}):
        raise NeuroStoreError("review.yaml sets no search.neurostore")
    cfg = spec["search"]["neurostore"] or {}
    query, translation = resolve_query(spec)
    params = search_params(spec, query)
    client = client or Client(cfg.get("base_url", API))
    filters = (params["data_type"], params["year_min"], params["year_max"])
    title_abstract = client.count(params["query"], False, *filters)
    # Full text: the translated query's NOT clauses are applied to titles and abstracts by `search`,
    # so the count here, of the query sent as is, is an upper bound for a query with NOT.
    full_text = client.count(translation.include if translation is not None and translation.exclude
                             else params["query"], True, *filters)
    report = {"neurostore_query": query, "title_abstract": title_abstract, "full_text": full_text,
              "full_text_ratio": round(full_text / title_abstract, 2) if title_abstract else None,
              "searching": "full_text" if params["search_full_text"] else "title_abstract"}
    if translation is not None and translation.exclude:
        report["full_text_note"] = "before the NOT clauses, which `search` applies to titles and abstracts"
    terms = imaging_terms(query)
    if terms:
        report.update(imaging_terms=terms, warning=IMAGING_WARNING)
    return report


# --------------------------------------------------------------------------- #
# records
# --------------------------------------------------------------------------- #

def record_options(spec: dict) -> dict:
    cfg = (spec.get("extraction") or {}).get("neurostore") or {}
    return {"sources": list(cfg.get("sources") or SOURCES), "roles": list(cfg.get("roles") or ["result"]),
            "snapshot": cfg.get("snapshot")}


def _space(value) -> Optional[str]:
    v = re.sub(r"[^A-Z]", "", str(value or "").upper())
    if v.startswith("MNI"):
        return "MNI"
    if v.startswith("TAL"):
        return "TAL"
    return None


def _valid_xyz(coords) -> bool:
    return (isinstance(coords, list) and len(coords) == 3
            and all(type(c) in (int, float) and math.isfinite(c) and abs(c) <= 200 for c in coords))


def _atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{uuid.uuid4().hex}.tmp")
    try:
        tmp.write_text(text)
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def record_from_version(pmid: str, base_study: dict, version: dict, roles: List[str]) -> dict:
    """One study's record: the version used and its analyses with a kept role and points.
    An analysis with no role predates roles and counts as a result."""
    analyses = []
    for a in sorted(version.get("analyses") or [], key=lambda a: (a.get("order") is None, a.get("order") or 0)):
        if (a.get("role") or "result") not in roles:
            continue
        points = [{"coordinates": [float(c) for c in p["coordinates"]], "space": _space(p.get("space")),
                   "values": [{"value": v.get("value"),
                               "kind": VALUE_KINDS.get(str(v.get("kind") or "").lower(), "other")}
                              for v in p.get("values") or [] if v.get("kind")]}
                  for p in a.get("points") or [] if _valid_xyz(p.get("coordinates"))]
        if not points:
            continue
        meta = a.get("metadata") if isinstance(a.get("metadata"), dict) else {}
        table = a.get("table_id") if a.get("table_id") not in (None, "None") else None
        analyses.append({"neurostore_id": a.get("id"), "name": a.get("name"), "description": a.get("description"),
                         "role": a.get("role"), "table_id": table,
                         "table_label": str(meta["table_id"]) if meta.get("table_id") else None, "points": points})
    return {"pmid": str(pmid), "base_study_id": base_study.get("id"), "version_id": version.get("id"),
            "source": version.get("source"), "version_updated_at": version.get("updated_at") or version.get("created_at"),
            "fetched_at": now(), "analyses": analyses}


def fetch_record(client: Client, pmid: str, sources: List[str], roles: List[str]) -> dict:
    """One study's analyses from the live API, or a record of why there are none."""
    listing = client.get("base-studies/", {"pmid": pmid, "info": "true"}) or {}
    matches = [r for r in listing.get("results") or [] if str(r.get("pmid")) == pmid]
    if not matches:
        return {"pmid": pmid, "unavailable": "not_in_neurostore", "fetched_at": now()}
    base = matches[0]
    versions: Dict[str, List[dict]] = {}
    for v in base.get("versions") or []:
        if isinstance(v, dict) and v.get("has_coordinates"):
            versions.setdefault(v.get("source"), []).append(v)
    tried = False
    for source in sources:
        # Several versions from one source: the most recently updated is its current one.
        for listed in sorted(versions.get(source, []), key=lambda v: v.get("updated_at") or "", reverse=True):
            version = client.get(f"studies/{listed['id']}", {"nested": "true"})
            if version:
                tried = True
                record = record_from_version(pmid, base, version, roles)
                if record["analyses"]:
                    return record
    # no_kept_analyses: a configured source has coordinates, but no analysis with a kept role has points.
    reason = ("no_kept_analyses" if tried else "no_coordinates_from_configured_sources" if versions
              else "no_coordinates")
    return {"pmid": pmid, "base_study_id": base.get("id"), "fetched_at": now(), "unavailable": reason,
            "sources_seen": sorted(s for s in versions if s)}


def to_records_file(record: dict, documents: Optional[Dict[str, str]] = None) -> dict:
    """The records format `ledger.py import-analyses` reads. The key is NeuroStore's analysis id, so
    every imported analysis can be traced, and later pushed, back to it. `documents`, by key, are the
    analyses' blocks from the study's NeuroStore record; only reviews that read records pass them, so
    every other review's records file, and its analyses, stay as they were."""
    analyses = []
    for i, a in enumerate(record.get("analyses") or []):
        key = a.get("neurostore_id") or f"a{i + 1}"
        entry = {"key": key, "name": a.get("name"), "description": a.get("description"),
                 "table_id": a.get("table_label") or a.get("table_id"), "points": a["points"]}
        if documents and documents.get(str(key)):
            entry["document"] = documents[str(key)]
        analyses.append(entry)
    return {"neurostore": {k: record.get(k) for k in ("base_study_id", "version_id", "source", "version_updated_at")},
            "analyses": analyses}


def text_records_source(spec: dict) -> Optional[dict]:
    """The `fulltext.sources` entry that makes judges read NeuroStore's records, or None."""
    for source in (spec.get("fulltext") or {}).get("sources") or []:
        if isinstance(source, dict) and source.get("type") == "neurostore":
            return source
    return None


TEXT_RECORDS_FILE = "text_records.json"


def build_text_records(review: Path, spec: dict, pmids: List[str], studies: Dict[str, dict],
                       client: Optional[Client]) -> Tuple[Dict[str, Dict[str, str]], dict]:
    """Each study's NeuroStore record, neurostore/records/<pmid>.md, and its analyses' blocks by key.

    A study has a record when it has analyses and NeuroStore has features for at least one of them;
    every other study is listed in text_records.json with the reason, and the full-text source
    `neurostore` reports it as not found, so the next source in fulltext.sources (if any) is tried.
    """
    source = text_records_source(spec) or {}
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "cbma-review" / "scripts"))
    import ledger  # noqa: E402
    meta = {p: r for p, r in ledger.Review(review).records.items()}
    folder = review / "neurostore"
    if source.get("snapshot"):
        snap = features_mod.FeatureSnapshot.frozen(_resolve(review, source["snapshot"]))
        fetch = None
    else:
        snap = features_mod.FeatureSnapshot(folder / "features.json", (client.base_url if client else API))
        fetch = snap.ensure
    papers = {r["base_study_id"] for r in (studies.get(p) for p in pmids)
              if r and r.get("analyses") and r.get("base_study_id")}
    stats = {"fetched": 0, "reused": len(papers), "failed": 0, "errors": []}
    if fetch is not None:
        client = client or Client()
        stats = fetch(client.analysis_features, papers)
    records = folder / "records"
    status: Dict[str, dict] = {}
    documents: Dict[str, Dict[str, str]] = {}
    for p in pmids:
        target = records / f"{p}.md"
        rec = studies.get(p)
        reason = detail = None
        if not rec or not rec.get("analyses"):
            reason = (rec or {}).get("unavailable", "fetch_failed")
            detail = "no NeuroStore analyses with coordinates"
        elif not snap.fetched(rec.get("base_study_id")):
            reason = "not_in_features_snapshot" if fetch is None else "features_fetch_failed"
        else:
            by_analysis = snap.for_study(rec["base_study_id"], rec["version_id"])
            if not any(str(a.get("neurostore_id")) in by_analysis for a in rec["analyses"]):
                others = snap.other_studies(rec["base_study_id"], rec["version_id"])
                reason = "features_for_other_version" if others else "no_features"
                if others:
                    detail = f"coordinates from {rec.get('source')} version {rec['version_id']}; features for {', '.join(others)}"
        if reason:
            target.unlink(missing_ok=True)
            status[p] = {"status": "unavailable", "reason": reason, **({"detail": detail} if detail else {})}
            continue
        rendered, blocks = [], {}
        for a in rec["analyses"]:
            key = str(a.get("neurostore_id"))
            found = by_analysis.get(key)
            table = f"Table {a['table_label']}" if a.get("table_label") else None
            lines = features_mod.analysis_lines(found.get("features") if found else None, len(a["points"]), table)
            name = a.get("name") or (found or {}).get("name")
            rendered.append((f"{p}-{key}", name, lines))
            blocks[key] = features_mod.analysis_block(f"{p}-{key}", name, lines)
        r = meta.get(p) or {}
        text = features_mod.render_record(r.get("title"), r.get("abstract"), rendered)
        records.mkdir(parents=True, exist_ok=True)
        data = text.encode("utf-8")
        if not (target.exists() and target.read_bytes() == data):
            target.write_bytes(data)
        documents[p] = blocks
        status[p] = {"status": "ready", "sha256": hashlib.sha256(data).hexdigest(),
                     "analyses_with_features": sum(str(a.get("neurostore_id")) in by_analysis for a in rec["analyses"]),
                     "analyses": len(rec["analyses"])}
    (folder / TEXT_RECORDS_FILE).write_text(json.dumps({
        "record_format": features_mod.RECORD_FORMAT,
        "features": {"snapshot": source.get("snapshot"), "base_url": snap.base_url},
        "studies": status}, indent=1))
    if stats.get("failed"):
        print(f"WARNING: features for {stats['failed']} papers could not be fetched; their studies have no "
              f"record yet; run again. First: {stats['errors'][0]}", file=sys.stderr)
    report = {"ready": sum(s["status"] == "ready" for s in status.values()),
              "unavailable": dict(Counter(s["reason"] for s in status.values() if s["status"] != "ready")),
              "features": {k: v for k, v in stats.items() if k != "errors"},
              "records": str(records)}
    return documents, report


def needed_pmids(review: Path) -> List[str]:
    """Studies that passed abstract screening: the ones full-text screening and extraction reach."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "cbma-review" / "scripts"))
    import ledger  # noqa: E402
    return ledger.Review(review).abstract_passed()


def cmd_records(review: Path, client: Optional[Client] = None, pmids: Optional[Iterable[str]] = None,
                workers: int = 8) -> dict:
    spec = load_spec(review)
    if "neurostore" not in (spec.get("extraction") or {}):
        raise NeuroStoreError("review.yaml sets no extraction.neurostore")
    opts = record_options(spec)
    pmids = [str(p) for p in (pmids if pmids is not None else needed_pmids(review))]
    folder = review / "neurostore"
    snap_path = folder / "analyses.json"
    options = {"sources": opts["sources"], "roles": opts["roles"], "snapshot": opts["snapshot"]}
    studies: Dict[str, dict] = {}
    if snap_path.exists():
        data = json.loads(snap_path.read_text())
        if data.get("options") == options:
            studies = data.get("studies") or {}        # frozen: what this review already used
    missing = [p for p in pmids if p not in studies]
    if opts["snapshot"]:
        frozen = json.loads(_resolve(review, opts["snapshot"]).read_text())
        frozen_studies = frozen.get("studies") or {}
        for p in missing:
            studies[p] = frozen_studies.get(p) or {"pmid": p, "unavailable": "not_in_snapshot"}
    elif missing:
        client = client or Client()
        with cf.ThreadPoolExecutor(max_workers=workers) as pool:
            futures = {pool.submit(fetch_record, client, p, opts["sources"], opts["roles"]): p for p in missing}
            failed = []
            for fut in cf.as_completed(futures):
                try:
                    studies[futures[fut]] = fut.result()
                except NeuroStoreError as exc:
                    failed.append(f"{futures[fut]}: {exc}")    # not frozen: fetched again next run
        if failed:
            print(f"WARNING: {len(failed)} studies could not be fetched and stay without records; run again. "
                  f"First: {failed[0]}", file=sys.stderr)
    folder.mkdir(parents=True, exist_ok=True)
    _atomic_write(snap_path, json.dumps({"schema": SNAPSHOT_SCHEMA, "options": options, "studies": studies}, indent=1))
    records = folder / "records"
    records.mkdir(exist_ok=True)
    documents, text_report = {}, None
    if text_records_source(spec) is not None:
        documents, text_report = build_text_records(review, spec, pmids, studies, client)
    by_source, unavailable = Counter(), Counter()
    with (folder / "unavailable.csv").open("w", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["pmid", "reason", "sources_seen"])
        for p in pmids:
            rec = studies.get(p)
            target = records / f"{p}.analyses.json"
            if rec and rec.get("analyses"):
                _atomic_write(target, json.dumps(to_records_file(rec, documents.get(p)), indent=1))
                by_source[rec.get("source")] += 1
            else:
                target.unlink(missing_ok=True)
                reason = (rec or {}).get("unavailable", "fetch_failed")
                unavailable[reason] += 1
                writer.writerow([p, reason, ";".join((rec or {}).get("sources_seen") or [])])
    report = {"studies": len(pmids), "with_analyses": sum(by_source.values()), "by_source": dict(by_source),
              "unavailable": dict(unavailable), "frozen_from": opts["snapshot"], "records": str(records)}
    if text_report is not None:
        report["text_records"] = text_report
    return report


def main(argv: Optional[Iterable[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["search", "records", "count"])
    ap.add_argument("review_dir", type=Path)
    args = ap.parse_args(list(argv) if argv is not None else None)
    review = args.review_dir.resolve()
    try:
        report = {"search": cmd_search, "records": cmd_records, "count": cmd_count}[args.command](review)
    except NeuroStoreError as exc:
        print(f"NEUROSTORE ERROR: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(report, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
