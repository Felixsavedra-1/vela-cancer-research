#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
import time
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import requests  # noqa: E402

from cancer_tool import pipeline  # noqa: E402

# Every gene the cancer browser can land on (the top genes per cancer type in
# data/cancers.json), plus the benchmark panel (benchmark/gold_standard.json).
# Keep in step with scripts/build_cancers.py: a gene listed there but missing
# here loads live in the page instead of fully precomputed.
FEATURED_GENES = [
    "TP53", "KRAS", "BRAF", "KIT", "FLT3", "IDH2", "PTEN", "EGFR", "NRAS", "PIK3CA",
    "HRAS", "IDH1", "AKT1", "CTNNB1", "FBXW7", "ERBB2", "GNAQ", "GNA11", "ESR1",
    "SF3B1", "MAP2K1", "RAC1", "SMAD4", "SPOP", "RHOA", "U2AF1", "POLE",
    "APC", "AR", "BCL2", "CARD11", "CASP8", "CDH1", "CDKN2A", "CIC", "CREBBP",
    "CYSLTR2", "DNMT3A", "EIF1AX", "EPAS1", "ERBB3", "ERCC2", "EZH2", "FGFR1",
    "FGFR3", "FOXA1", "FOXL2", "GNAS", "GTF2I", "INPPL1", "MED12", "MET", "MTOR",
    "MYD88", "NFE2L2", "PBRM1", "PDGFRA", "PIK3R1", "PIM1", "PPP2R1A", "PTPN11",
    "RB1", "RET", "RHEB", "SMARCA4", "SRSF2", "STAG2", "STK11", "VHL",
]

TOP_N = pipeline.DEFAULT_TOP_N
DATA_DIR = ROOT / "data"


class CachingSession(requests.Session):
    """A session that remembers GET bodies for the big shared datasets.

    cancerhotspots.org serves one ~2 MB file for every gene (per-gene paths
    404), so without this the run downloads it once per gene.
    """

    _SHARED = ("cancerhotspots.org",)

    def __init__(self) -> None:
        super().__init__()
        self._cache: dict[str, requests.Response] = {}

    def get(self, url, **kwargs):  # type: ignore[override]
        shared = any(host in url for host in self._SHARED)
        if shared and url in self._cache:
            return self._cache[url]
        resp = super().get(url, **kwargs)
        if shared and resp.ok:
            self._cache[url] = resp
        return resp


def build_gene(gene: str, session: requests.Session) -> dict | None:
    """Run the shared pipeline for a gene, noting missing records and numbering
    mismatches on the way."""
    payload = pipeline.analyze_gene(gene, session=session, top_n=TOP_N)
    if payload is None:
        print(f"  ! no UniProt record for {gene}")
        return None
    mismatches = [r["residue"] for r in payload["priority"] if r.get("numbering_ok") is False]
    if mismatches:
        print(f"  ! {gene}: {len(mismatches)} numbering mismatch(es): {', '.join(mismatches[:8])}")
    return payload


def main(argv: list[str]) -> int:
    args = [a for a in argv[1:] if not a.startswith("-")]
    flags = {a for a in argv[1:] if a.startswith("-")}
    genes = [g.upper() for g in args] or FEATURED_GENES
    DATA_DIR.mkdir(exist_ok=True)
    session = CachingSession()
    session.headers.update({"User-Agent": "cancer-protein-explorer-precompute"})

    index = []
    for gene in genes:
        print(f"• {gene} …", flush=True)
        start = time.time()
        try:
            payload = build_gene(gene, session)
        except requests.RequestException as exc:
            print(f"  ! network error for {gene}: {exc}")
            continue
        if not payload:
            continue
        pipeline.validate_payload(payload)
        out = DATA_DIR / f"{gene}.json"
        out.write_text(json.dumps(payload, indent=2))
        top_residue = payload["priority"][0]["residue"] if payload["priority"] else None
        index.append({"gene": gene, "name": payload["name"], "top": top_residue})
        print(
            f"  ✓ {gene}: {len(payload['priority'])} ranked residues "
            f"({time.time() - start:.1f}s) → {out.relative_to(ROOT)}"
        )

    index_path = DATA_DIR / "index.json"
    if len(genes) < len(FEATURED_GENES) and index_path.exists():
        # Partial run: keep the entries for genes that were not rebuilt.
        rebuilt = {e["gene"] for e in index}
        previous = json.loads(index_path.read_text()).get("genes", [])
        index = index + [e for e in previous if e["gene"] not in rebuilt]
        order = {g: i for i, g in enumerate(FEATURED_GENES)}
        index.sort(key=lambda e: order.get(e["gene"], len(order)))
    index_path.write_text(
        json.dumps({"genes": index, "generated": date.today().isoformat()}, indent=2)
    )
    print(f"\nWrote {len(index)} gene file(s) to {DATA_DIR.relative_to(ROOT)}/")

    if "--no-embed" in flags:
        print("Skipping the HTML embed (--no-embed); run scripts/embed_data.py when ready.")
        return 0

    # Mirror data/ into the self-contained HTML so `open cancer-explorer.html`
    # (file://, no server) gets the full precomputed experience.
    import embed_data  # noqa: E402  (local script, imported lazily)

    embed_data.main()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
