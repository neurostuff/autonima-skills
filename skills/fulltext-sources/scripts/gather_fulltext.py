"""Gather full texts for a review from the sources listed in review.yaml, in order.

    python gather_fulltext.py REVIEW_DIR --pmids-file REVIEW_DIR/fulltext/needed.txt
    python gather_fulltext.py REVIEW_DIR --all          # every record in search/records.jsonl
    python gather_fulltext.py REVIEW_DIR --index-only   # just report what local sources hold

Sources (review.yaml, `fulltext.sources`), tried in the order listed. The first one
that yields a complete document wins; if none does, the longest incomplete one is
kept and marked incomplete.

    fulltext:
      sources:
        - type: pmc                      # PMC open-access JATS via E-utilities (no key)
        - type: local                    # any folder of pre-downloaded files
          name: elsevier_html
          path: /data/elsevier_html      # relative paths resolve against REVIEW_DIR
          pattern: "**/*.html"           # glob, default "**/*"
          id_from: filename              # filename | parent_dir | regex | sidecar
          id_kind: pmid                  # pmid | doi | pmcid (doi/pmcid map via search records)
          # regex: "PMID(?P<id>\\d+)"    # for id_from: regex, matched against the relative path
          # sidecar: identifiers.json    # for id_from: sidecar, a JSON file next to the article
          # sidecar_key: pmid
          format: auto                   # auto | html | jats | elsevier | text
        - type: neurostore               # NeuroStore's record of the study instead of the article:
                                         # each analysis with the features NeuroStore extracted.
                                         # Built by `neurostore.py records`; must come first.

With `type: neurostore` first, a study NeuroStore has a record for is judged from it, and a study
without one (no features, or no analyses) falls through to the sources after it: list none to
review only the studies with records, or PMC and local folders to read the others' articles.

Writes docs/<pmid>/ (see docnorm.py) and fulltext/index.jsonl, one line per PMID:
    {pmid, status: available|incomplete|unavailable, source, attempts: [...], ...}

A PMID with no usable text is recorded as unavailable with the reasons. That is a
retrieval outcome, not an eligibility decision, and the ledger never counts it as an
exclusion.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))
import docnorm  # noqa: E402

EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
TOOL = "neurosynth-synthesizer"
Http = Callable[[str, Dict[str, str]], bytes]


def _default_http(url: str, data: Dict[str, object]) -> bytes:
    req = urllib.request.Request(url, data=urllib.parse.urlencode(data, doseq=True).encode(),
                                 headers={"User-Agent": TOOL})
    with urllib.request.urlopen(req, timeout=90) as resp:
        return resp.read()


class PMCSource:
    name = "pmc"

    def __init__(self, review_dir: Path, records: Dict[str, dict], http: Optional[Http] = None,
                 api_key: Optional[str] = None, email: Optional[str] = None):
        self.cache = review_dir / "fulltext" / "raw" / "pmc"
        self.cache.mkdir(parents=True, exist_ok=True)
        self.records = records
        self.http = http or _default_http
        self.api_key = api_key
        self.email = email
        self.interval = 0.11 if api_key else 0.34
        self._last = 0.0

    def _call(self, endpoint: str, params: Dict[str, object]) -> bytes:
        params = dict(params, tool=TOOL)
        if self.email:
            params["email"] = self.email
        if self.api_key:
            params["api_key"] = self.api_key
        delay = 1.0
        for attempt in range(4):
            wait = self.interval - (time.monotonic() - self._last)
            if wait > 0:
                time.sleep(wait)
            self._last = time.monotonic()
            try:
                return self.http(f"{EUTILS}/{endpoint}.fcgi", params)
            except urllib.error.HTTPError as exc:
                if exc.code != 429 and exc.code < 500 or attempt == 3:
                    raise
            except (urllib.error.URLError, TimeoutError, ConnectionError):
                if attempt == 3:
                    raise
            time.sleep(delay)
            delay *= 2
        raise RuntimeError("unreachable")

    def prefetch_pmcids(self, pmids: List[str]) -> None:
        """Batch-resolve PMCIDs for PMIDs missing one in search records (200 per elink call).

        Passes repeated id= parameters (NCBI one-to-one mode) so each PMID gets its own linkset.
        Only caches PMIDs that explicitly appear as a single-ID linkset; any PMID omitted or
        returned in a grouped linkset stays uncached and falls back to per-PMID lookup."""
        missing = [p for p in pmids if not (self.records.get(p) or {}).get("pmcid")]
        if not hasattr(self, "_elink_cache"):
            self._elink_cache: Dict[str, Optional[str]] = {}
        missing = [p for p in missing if p not in self._elink_cache]
        for i in range(0, len(missing), 200):
            chunk = missing[i:i + 200]
            try:
                data = json.loads(self._call("elink", {"dbfrom": "pubmed", "db": "pmc", "id": chunk,
                                                       "linkname": "pubmed_pmc", "retmode": "json"}))
            except Exception:  # noqa: BLE001 -- fall back to per-PMID lookup inside fetch()
                continue
            for linkset in data.get("linksets", []):
                ids = linkset.get("ids") or []
                if len(ids) != 1:
                    continue
                src_pmid = str(ids[0])
                pmcid = None
                for db in linkset.get("linksetdbs", []):
                    if db.get("links"):
                        pmcid = f"PMC{db['links'][0]}"
                        break
                self._elink_cache[src_pmid] = pmcid

    def pmcid_for(self, pmid: str) -> Optional[str]:
        pmcid = (self.records.get(pmid) or {}).get("pmcid")
        if pmcid:
            return pmcid
        cache = getattr(self, "_elink_cache", None)
        if cache is not None and pmid in cache:
            return cache[pmid]
        data = json.loads(self._call("elink", {"dbfrom": "pubmed", "db": "pmc", "id": pmid,
                                               "linkname": "pubmed_pmc", "retmode": "json"}))
        for linkset in data.get("linksets", []):
            for db in linkset.get("linksetdbs", []):
                if db.get("links"):
                    return f"PMC{db['links'][0]}"
        return None

    def fetch(self, pmid: str) -> dict:
        pmcid = self.pmcid_for(pmid)
        if not pmcid:
            return {"result": "not_found", "reason": "no PMC record linked to this PMID"}
        path = self.cache / f"{pmcid}.xml"
        if not path.exists():
            raw = self._call("efetch", {"db": "pmc", "id": pmcid.replace("PMC", ""), "retmode": "xml"})
            if b"<" not in raw[:500]:
                raise ValueError(f"PMC efetch returned non-XML response for {pmcid}")
            tmp = path.with_suffix(".xml.tmp")
            tmp.write_bytes(raw)
            tmp.replace(path)
        raw = path.read_bytes()
        return {"result": "file", "raw": raw, "format": "jats", "origin": str(path), "pmcid": pmcid}


class LocalSource:
    def __init__(self, spec: dict, review_dir: Path, records: Dict[str, dict]):
        self.name = spec.get("name") or f"local:{spec['path']}"
        root = Path(spec["path"]).expanduser()
        self.root = root if root.is_absolute() else (review_dir / root)
        self.pattern = spec.get("pattern", "**/*")
        self.id_from = spec.get("id_from", "filename")
        self.id_kind = spec.get("id_kind", "pmid")
        self.regex = re.compile(spec["regex"]) if spec.get("regex") else None
        self.sidecar = spec.get("sidecar")
        self.sidecar_key = spec.get("sidecar_key", "pmid")
        self.format = spec.get("format", "auto")
        if self.id_from == "regex" and not self.regex:
            raise SystemExit(f"source {self.name}: id_from: regex needs a regex with a named group (?P<id>...)")
        if self.id_from == "sidecar" and not self.sidecar:
            raise SystemExit(f"source {self.name}: id_from: sidecar needs sidecar: <filename>")
        by_doi = {r["doi"].lower(): p for p, r in records.items() if r.get("doi")}
        by_pmcid = {r["pmcid"].upper(): p for p, r in records.items() if r.get("pmcid")}
        self.index: Dict[str, List[Path]] = {}
        self.unmapped: List[str] = []
        if not self.root.exists():
            raise SystemExit(f"source {self.name}: {self.root} does not exist")
        for path in sorted(self.root.glob(self.pattern)):
            if not path.is_file() or path.name == self.sidecar:
                continue
            raw_id = self._raw_id(path)
            pmid = self._to_pmid(raw_id, by_doi, by_pmcid) if raw_id else None
            if pmid:
                self.index.setdefault(pmid, []).append(path)
            else:
                self.unmapped.append(str(path.relative_to(self.root)))

    def _raw_id(self, path: Path) -> Optional[str]:
        rel = str(path.relative_to(self.root))
        if self.id_from == "filename":
            return path.stem
        if self.id_from == "parent_dir":
            return path.parent.name
        if self.id_from == "regex":
            m = self.regex.search(rel)
            return m.group("id") if m else None
        if self.id_from == "sidecar":
            side = path.parent / self.sidecar
            if side.exists():
                value = json.loads(side.read_text()).get(self.sidecar_key)
                return str(value) if value is not None else None
            return None
        raise SystemExit(f"source {self.name}: unknown id_from {self.id_from!r}")

    def _to_pmid(self, raw: str, by_doi: Dict[str, str], by_pmcid: Dict[str, str]) -> Optional[str]:
        raw = raw.strip()
        if self.id_kind == "pmid":
            digits = re.sub(r"\D", "", raw)
            return str(int(digits)) if digits else None
        if self.id_kind == "doi":
            base = urllib.parse.unquote(raw).lower()
            # Try unmodified DOI first (preserves underscores in suffixes), then first '_' as '/', then all '_'.
            return by_doi.get(base) or by_doi.get(base.replace("_", "/", 1)) or by_doi.get(base.replace("_", "/"))
        if self.id_kind == "pmcid":
            key = raw.upper() if raw.upper().startswith("PMC") else f"PMC{raw}"
            return by_pmcid.get(key)
        raise SystemExit(f"source {self.name}: unknown id_kind {self.id_kind!r}")

    def fetch(self, pmid: str) -> dict:
        paths = self.index.get(pmid)
        if not paths:
            return {"result": "not_found", "reason": f"no file for this PMID under {self.root}"}
        # Several files for one PMID (e.g. article.html and supplement.html): use the largest as primary,
        # and keep the rest so gather() can attach any supplementary tables without losing them.
        path = max(paths, key=lambda p: p.stat().st_size)
        raw = path.read_bytes()
        fmt = docnorm.detect_format(path, raw) if self.format == "auto" else self.format
        return {"result": "file", "raw": raw, "format": fmt, "origin": str(path),
                "other_files": [str(p) for p in paths if p != path]}


class NeuroStoreRecordSource:
    """NeuroStore's record of each study, as `neurostore.py records` wrote it. Always complete: a
    record is not an article, so docnorm's length check does not apply to it."""
    name = "neurostore"

    def __init__(self, review_dir: Path, reparse: Iterable[str] = ()):
        self.folder = review_dir / "neurostore"
        # Studies the user had reparsed from their article: their record is skipped, so the next
        # source (PMC, a local folder) supplies the article.
        self.reparse = {str(p) for p in reparse}
        index = self.folder / "text_records.json"
        if not index.exists():
            raise SystemExit("fulltext source neurostore: no records yet; run "
                             "`neurostore.py records REVIEW` before gathering full texts")
        self.studies = json.loads(index.read_text()).get("studies") or {}

    def fetch(self, pmid: str) -> dict:
        if pmid in self.reparse:
            return {"result": "not_found", "reason": "reparse requested: read from the article"}
        entry = self.studies.get(pmid)
        if entry is None:
            return {"result": "not_found", "reason": "not looked up by `neurostore.py records`; run it again"}
        if entry.get("status") != "ready":
            reason = entry.get("reason") or "no record"
            return {"result": "not_found",
                    "reason": f"no NeuroStore record: {reason}" + (f" ({entry['detail']})" if entry.get("detail") else "")}
        path = self.folder / "records" / f"{pmid}.md"
        return {"result": "file", "raw": path.read_bytes(), "format": "neurostore", "origin": str(path)}


def load_spec(review_dir: Path) -> dict:
    try:
        import yaml  # type: ignore
    except ImportError as exc:
        raise SystemExit("review.yaml needs PyYAML: pip install pyyaml") from exc
    return yaml.safe_load((review_dir / "review.yaml").read_text()) or {}


def load_records(review_dir: Path) -> Dict[str, dict]:
    path = review_dir / "search" / "records.jsonl"
    if not path.exists():
        return {}
    return {r["pmid"]: r for r in (json.loads(line) for line in path.read_text().splitlines() if line.strip())}


def build_sources(spec: dict, review_dir: Path, records: Dict[str, dict], http: Optional[Http] = None) -> list:
    import os
    source_specs = (spec.get("fulltext") or {}).get("sources") or [{"type": "pmc"}]
    sources = []
    for s in source_specs:
        if s.get("type") == "pmc":
            sources.append(PMCSource(review_dir, records, http=http, api_key=os.environ.get("NCBI_API_KEY"),
                                     email=(spec.get("search") or {}).get("email")))
        elif s.get("type") == "neurostore":
            ns = (spec.get("extraction") or {}).get("neurostore") or {}
            sources.append(NeuroStoreRecordSource(review_dir, ns.get("reparse") or []))
        elif s.get("type") == "local":
            if s.get("format") == "elsevier" and not docnorm.elsevier_available():
                raise SystemExit(f"source {s.get('name') or s['path']}: {docnorm.ELSEVIER_INSTALL}")
            sources.append(LocalSource(s, review_dir, records))
        else:
            raise SystemExit(f"unknown full-text source type {s.get('type')!r}; use pmc, local or neurostore")
    return sources


def _merge_supplements(parsed: dict, other_files: List[str], fmt_setting: str) -> None:
    """Attach tables parsed from supplementary files for the same PMID, de-duplicated."""
    if not other_files:
        return
    used_ids = {t["table_id"] for t in parsed["tables"]}
    extra_lines: List[str] = []
    for fpath in other_files:
        p = Path(fpath)
        try:
            raw = p.read_bytes()
            fmt = docnorm.detect_format(p, raw) if fmt_setting == "auto" else fmt_setting
            sup = docnorm.normalize(raw, fmt)
        except Exception:  # noqa: BLE001 -- never fail primary article on a supplemental parse error
            continue
        for t in sup.get("tables") or []:
            if not t.get("has_data"):
                continue
            tid = docnorm._unique_table_id(f"sup_{p.stem}_{t['table_id']}", used_ids)
            t = dict(t, table_id=tid, label=t.get("label") or f"Supplement ({p.name})", duplicate_of=None)
            parsed["tables"].append(t)
            extra_lines.append(f"[TABLE {t['table_id']}: {t['label']} {t['caption']}]".replace("  ", " "))
    if extra_lines:
        docnorm.mark_duplicates(parsed["tables"])
        parsed["text_md"] = parsed["text_md"].rstrip() + "\n\n## Supplementary tables\n\n" + "\n\n".join(extra_lines) + "\n"


def gather(review_dir: Path, pmids: List[str], sources: list) -> List[dict]:
    docs_root = review_dir / "docs"
    for src in sources:
        if isinstance(src, PMCSource) and len(pmids) > 1:
            src.prefetch_pmcids(pmids)
    entries = []
    for n, pmid in enumerate(pmids, 1):
        attempts, best = [], None
        for src in sources:
            try:
                got = src.fetch(pmid)
            except Exception as exc:  # noqa: BLE001 -- record every failure, never drop the PMID
                attempts.append({"source": src.name, "result": "error", "reason": f"{type(exc).__name__}: {exc}"})
                continue
            if got["result"] != "file":
                attempts.append({"source": src.name, "result": got["result"], "reason": got.get("reason")})
                continue
            try:
                parsed = docnorm.normalize(got["raw"], got["format"])
                if got.get("other_files"):
                    _merge_supplements(parsed, got["other_files"], getattr(src, "format", "auto"))
            except Exception as exc:  # noqa: BLE001
                attempts.append({"source": src.name, "result": "parse_error", "origin": got["origin"],
                                 "reason": f"{type(exc).__name__}: {exc}"})
                continue
            attempt = {"source": src.name, "result": "complete" if parsed["complete"] else "incomplete",
                       "origin": got["origin"], "reason": parsed["reason"], "chars": len(parsed["text_md"])}
            attempts.append(attempt)
            candidate = (src, got, parsed)
            if parsed["complete"]:
                best = candidate
                break
            if best is None or len(parsed["text_md"]) > len(best[2]["text_md"]):
                best = candidate
        entry = {"pmid": pmid, "attempts": attempts,
                 "gathered_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")}
        if best is None:
            entry.update(status="unavailable", source=None)
        else:
            src, got, parsed = best
            meta = docnorm.write_doc(docs_root, pmid, parsed, source=src.name, origin=got["origin"],
                                     raw=got["raw"], fmt=got["format"])
            entry.update(status="available" if parsed["complete"] else "incomplete", source=src.name,
                         text_sha256=meta["text_sha256"], n_tables=meta["n_tables"],
                         n_coordinate_candidates=meta["n_coordinate_candidates"])
        entries.append(entry)
        if n % 25 == 0 or n == len(pmids):
            print(f"  {n}/{len(pmids)} gathered", file=sys.stderr)
    return entries


def write_index(review_dir: Path, entries: List[dict]) -> Path:
    path = review_dir / "fulltext" / "index.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    existing = {}
    if path.exists():
        for line in path.read_text().splitlines():
            if line.strip():
                e = json.loads(line)
                existing[e["pmid"]] = e
    for e in entries:
        existing[e["pmid"]] = e
    tmp = path.with_suffix(".jsonl.tmp")
    with tmp.open("w") as fh:
        for pmid in sorted(existing, key=int):
            fh.write(json.dumps(existing[pmid]) + "\n")
    tmp.replace(path)
    return path


def main(argv: Optional[Iterable[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("review_dir", type=Path)
    group = ap.add_mutually_exclusive_group(required=True)
    group.add_argument("--pmids-file", type=Path)
    group.add_argument("--all", action="store_true")
    group.add_argument("--index-only", action="store_true")
    args = ap.parse_args(list(argv) if argv is not None else None)

    spec = load_spec(args.review_dir)
    records = load_records(args.review_dir)
    sources = build_sources(spec, args.review_dir, records)

    if args.index_only:
        for s in sources:
            if isinstance(s, LocalSource):
                in_search = sum(1 for p in s.index if p in records)
                print(json.dumps({"source": s.name, "files_mapped": sum(len(v) for v in s.index.values()),
                                  "pmids": len(s.index), "pmids_in_search": in_search,
                                  "unmapped_files": len(s.unmapped), "unmapped_examples": s.unmapped[:5]}))
        return 0

    if args.all:
        pmids = sorted(records, key=int)
    else:
        pmids = [str(int(line.strip())) for line in args.pmids_file.read_text().splitlines() if line.strip()]
    entries = gather(args.review_dir, pmids, sources)
    write_index(args.review_dir, entries)
    summary: Dict[str, int] = {}
    for e in entries:
        key = f"{e['status']}:{e['source']}" if e["source"] else e["status"]
        summary[key] = summary.get(key, 0) + 1
    print(json.dumps({"requested": len(pmids), "outcomes": summary}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
