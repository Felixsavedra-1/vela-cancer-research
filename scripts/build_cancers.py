#!/usr/bin/env python3
"""Build data/cancers.json: cancers grouped by body region, each with the genes
most often mutated in that tissue.

Two independent, separately labelled sources:

1. Gene counts come from cancerhotspots.org (``/api/hotspots/single``). Each
   hotspot record carries ``tumorTypeComposition``, a tissue-code to tumour-count
   dict. Summing it per tissue gives, for one tissue, how many tumours in that
   curated cohort carried a recurrent mutation in each gene. These are cohort
   counts, not population frequencies: the cohort is sequencing-study derived and
   solid-tumour weighted.

2. Incidence and mortality come from GLOBOCAN 2024 (IARC Global Cancer
   Observatory, world, both sexes, all ages). Those are population estimates and
   say nothing about which gene is mutated. They are stored verbatim from the
   published fact sheet, with its URL.

Run: python scripts/build_cancers.py
"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import requests  # noqa: E402

HOTSPOTS_URL = "https://www.cancerhotspots.org/api/hotspots/single"
DATA_DIR = ROOT / "data"
OUT = DATA_DIR / "cancers.json"

GLOBOCAN_SOURCE = {
    "name": "GLOBOCAN 2024, IARC Global Cancer Observatory",
    "scope": "World, both sexes, all ages, estimates for 2024",
    "url": "https://gco.iarc.who.int/media/globocan/factsheets/populations/900-world-fact-sheet.pdf",
    "released": "September 2026",
}

# Every figure below is transcribed from the fact sheet table above
# ("Incidence, Mortality and Prevalence by cancer site"). Sites the sheet does
# not list are left without a globocan block rather than estimated.
GLOBOCAN = {
    "lung": ("Lung", 2_637_005, 1_861_839, None),
    "colorectum": ("Colorectum", 2_041_007, 917_895, None),
    "breast": ("Breast", 2_434_087, 693_660, None),
    "prostate": ("Prostate", 1_546_112, 419_849, None),
    "stomach": ("Stomach", 980_286, 641_554, None),
    "thyroid": ("Thyroid", 959_281, 48_070, None),
    "liver": ("Liver", 843_045, 732_489, None),
    "bladder": ("Bladder", 635_264, 227_626, None),
    "cervix": ("Cervix uteri", 604_196, 279_583, None),
    "nhl": ("Non-Hodgkin lymphoma", 562_793, 234_903, None),
    "pancreas": ("Pancreas", 531_318, 490_786, None),
    "leukaemia": ("Leukaemia", 495_113, 292_234, None),
    "oesophagus": ("Oesophagus", 494_320, 441_994, None),
    "kidney": ("Kidney", 442_570, 144_871, None),
    "corpus_uteri": ("Corpus uteri", 434_620, 100_680, None),
    "melanoma": ("Melanoma of skin", 337_969, 58_398, None),
    "ovary": ("Ovary", 330_731, 203_850, None),
    "brain_cns": ("Brain and central nervous system", 324_095, 248_964, None),
    "gallbladder": ("Gallbladder", 126_384, 92_029, None),
    "testis": ("Testis", 70_714, 9_240, None),
    "vulva": ("Vulva", 48_894, 18_868, None),
    "penis": ("Penis", 34_765, 12_346, None),
    "mesothelioma": ("Mesothelioma", 27_350, 22_715, None),
    # Head and neck is not one row on the fact sheet; this is the sum of its
    # listed subsites, named so the arithmetic is checkable.
    "head_neck_sum": (
        "Head and neck (sum of listed subsites)",
        452_205 + 107_887 + 91_464 + 119_750 + 193_937 + 55_229,
        194_108 + 51_823 + 49_748 + 62_060 + 96_619 + 20_707,
        ["Lip, oral cavity", "Oropharynx", "Hypopharynx", "Nasopharynx", "Larynx", "Salivary glands"],
    ),
}

# region id, region name, then the cancer types inside it.
# tissue = the cancerhotspots tissue code; globocan = key in GLOBOCAN or None.
REGIONS = [
    ("thorax", "Chest and lungs", [
        ("lung", "Lung", "lung", "lung",
         "Cancer starting in the airways or lung tissue. The most diagnosed cancer in the world and the leading cause of cancer death."),
        ("mesothelioma", "Mesothelioma (lining of the lung)", "pleura", "mesothelioma",
         "Cancer of the pleura, the thin lining around the lungs. Strongly linked to asbestos exposure."),
    ]),
    ("digestive", "Digestive tract", [
        ("colorectal", "Colorectal (bowel)", "bowel", "colorectum",
         "Cancer of the colon or rectum. Often begins as a polyp, which is why screening catches it early."),
        ("stomach", "Stomach", "stomach", "stomach",
         "Cancer of the stomach lining. Chronic Helicobacter pylori infection is the largest risk factor worldwide."),
        ("pancreas", "Pancreatic", "pancreas", "pancreas",
         "Cancer of the pancreas, the organ behind the stomach that makes digestive enzymes and insulin. Usually found late."),
        ("liver", "Liver", "liver", "liver",
         "Cancer starting in liver cells, most often on a background of hepatitis infection or long-term liver damage."),
        ("biliary", "Bile duct and gallbladder", "biliary_tract", "gallbladder",
         "Cancer of the ducts that carry bile from the liver, or of the gallbladder itself."),
        ("esophagus", "Oesophageal", "esophagus", "oesophagus",
         "Cancer of the food pipe between throat and stomach."),
        ("ampulla", "Ampulla of Vater", "ampulla_of_vater", None,
         "A rare cancer where the bile and pancreatic ducts meet the small intestine."),
    ]),
    ("blood", "Blood, marrow and lymph", [
        ("leukemia", "Leukemia (blood and marrow)", "blood", "leukaemia",
         "Cancer of blood-forming cells in the bone marrow, which crowds out healthy blood cells."),
        ("lymphoma", "Lymphoma", "lymph", "nhl",
         "Cancer of lymphocytes, the immune cells that patrol the lymph nodes."),
        ("thymoma", "Thymoma", "thymus", None,
         "A rare tumour of the thymus, the small immune organ behind the breastbone."),
    ]),
    ("skin", "Skin", [
        ("melanoma", "Melanoma and skin", "skin", "melanoma",
         "Cancer of pigment-making skin cells. Most cases trace back to ultraviolet damage."),
    ]),
    ("neuro", "Brain and nervous system", [
        ("brain", "Brain and central nervous system", "brain", "brain_cns",
         "Tumours of the brain and spinal cord, including gliomas, which arise from the brain's support cells."),
        ("pns", "Peripheral nervous system", "pns", None,
         "Tumours of the nerves outside the brain and spinal cord."),
    ]),
    ("urinary", "Kidney and urinary tract", [
        ("bladder", "Bladder and urothelial", "bladder", "bladder",
         "Cancer of the bladder lining, strongly linked to smoking and some industrial chemicals."),
        ("kidney", "Kidney", "kidney", "kidney",
         "Cancer of the kidney, most often clear cell renal carcinoma."),
    ]),
    ("breast_gyn", "Breast and gynaecological", [
        ("breast", "Breast", "breast", "breast",
         "Cancer of the breast tissue. The most diagnosed cancer in women worldwide."),
        ("uterus", "Uterine (endometrial)", "uterus", "corpus_uteri",
         "Cancer of the lining of the womb."),
        ("ovary", "Ovarian", "ovary", "ovary",
         "Cancer of the ovaries, often diagnosed after it has spread because early symptoms are vague."),
        ("cervix", "Cervical", "cervix", "cervix",
         "Cancer of the neck of the womb, nearly always caused by persistent HPV infection and preventable by vaccination."),
        ("vulva", "Vulvar", "vulva", "vulva",
         "Cancer of the outer female genitals."),
    ]),
    ("head_neck", "Head, neck and thyroid", [
        ("head_neck", "Head and neck", "head_neck", "head_neck_sum",
         "Cancers of the mouth, throat, voice box and nearby structures. Tobacco, alcohol and HPV are the main drivers."),
        ("thyroid", "Thyroid", "thyroid", "thyroid",
         "Cancer of the thyroid, the hormone gland in the neck. Most types grow slowly and are highly treatable."),
    ]),
    ("male", "Male reproductive", [
        ("prostate", "Prostate", "prostate", "prostate",
         "Cancer of the prostate gland. Many cases grow slowly enough to be monitored rather than treated immediately."),
        ("testis", "Testicular", "testis", "testis",
         "Cancer of the testicle. Most common in younger men and usually curable."),
        ("penis", "Penile", "penis", "penis",
         "A rare cancer of the penis, often linked to HPV infection."),
    ]),
    ("other_sites", "Eye, bone, soft tissue and endocrine", [
        ("eye", "Eye (uveal melanoma)", "eye", None,
         "Melanoma arising inside the eye. It is genetically distinct from skin melanoma."),
        ("soft_tissue", "Soft tissue", "soft_tissue", None,
         "Sarcomas and related tumours of muscle, fat, nerve sheath and connective tissue, including GIST in the gut wall."),
        ("bone", "Bone", "bone", None,
         "Primary cancers of bone, which are rare and most often affect younger people."),
        ("adrenal", "Adrenal gland", "adrenal_gland", None,
         "Tumours of the adrenal glands, which sit above the kidneys and make stress and salt-balance hormones."),
    ]),
]

# Genes with no AlphaFold DB model, so there is nothing to show in 3D. Listing
# them anyway is honest (they really are mutated in these tumours) but the row
# has to say why it cannot be opened.
NO_STRUCTURE = {
    "APC": "AlphaFold DB has no model for APC (2,843 residues), so it cannot be shown in 3D.",
}

TOP_GENES = 8      # genes listed per cancer type
TOP_RESIDUES = 3   # signature residues shown per gene
MIN_RECORDS = 25   # a type needs this many cohort mutation records to be listed


def fetch_hotspots(cache: Path) -> list[dict]:
    """The full cancerhotspots single-residue set, cached on disk."""
    if cache.exists():
        print(f"  using cached {cache.relative_to(ROOT)}")
        return json.loads(cache.read_text())
    print(f"  fetching {HOTSPOTS_URL}")
    resp = requests.get(HOTSPOTS_URL, headers={"Accept": "application/json"}, timeout=120)
    resp.raise_for_status()
    data = resp.json()
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(data))
    return data


def pivot(hotspots: list[dict]) -> tuple[dict, dict]:
    """tissue -> gene -> tumours, and tissue -> gene -> [(residue, tumours)]."""
    per_tissue: dict[str, Counter] = defaultdict(Counter)
    residues: dict[tuple[str, str], list] = defaultdict(list)
    for entry in hotspots:
        gene = (entry.get("hugoSymbol") or "").upper()
        residue = entry.get("residue") or ""
        if not gene or not residue:
            continue
        for tissue, count in (entry.get("tumorTypeComposition") or {}).items():
            n = int(count)
            if n <= 0:
                continue
            per_tissue[tissue][gene] += n
            residues[(tissue, gene)].append((residue, n))
    return per_tissue, residues


def featured_genes() -> set[str]:
    return {p.stem.upper() for p in DATA_DIR.glob("*.json")
            if p.name not in ("index.json", "cancers.json")}


def build() -> dict:
    hotspots = fetch_hotspots(DATA_DIR / "cache" / "hotspots_single.json")
    per_tissue, residues = pivot(hotspots)
    have = featured_genes()

    regions, skipped = [], []
    for region_id, region_name, types in REGIONS:
        out_types = []
        for type_id, type_name, tissue, globocan_key, blurb in types:
            counts = per_tissue.get(tissue)
            # Summed across genes this counts mutation records, not distinct
            # tumours: one tumour with both a TP53 and a KRAS hotspot appears
            # twice. Per gene it is close to a tumour count, so the two are
            # named differently and labelled differently in the page.
            total = sum(counts.values()) if counts else 0
            if total < MIN_RECORDS:
                skipped.append(f"{type_id} ({tissue}, {total} tumours)")
                continue
            genes = []
            for gene, n in counts.most_common(TOP_GENES):
                top = sorted(residues[(tissue, gene)], key=lambda r: -r[1])[:TOP_RESIDUES]
                entry_gene = {
                    "gene": gene,
                    "tumours": n,
                    "share": round(n / total, 4),
                    "residues": [r for r, _ in top],
                    "featured": gene in have,
                }
                if gene in NO_STRUCTURE:
                    entry_gene["structure"] = False
                    entry_gene["note"] = NO_STRUCTURE[gene]
                genes.append(entry_gene)
            entry = {
                "id": type_id,
                "name": type_name,
                "tissue": tissue,
                "blurb": blurb,
                "mutations": total,
                "genes": genes,
            }
            if globocan_key:
                site, cases, deaths, parts = GLOBOCAN[globocan_key]
                entry["globocan"] = {
                    "site": site,
                    "cases": cases,
                    "deaths": deaths,
                    "source": GLOBOCAN_SOURCE["url"],
                    **({"components": parts} if parts else {}),
                }
            out_types.append(entry)
        out_types.sort(key=lambda t: -t["mutations"])
        if out_types:
            regions.append({"id": region_id, "name": region_name, "types": out_types})

    if skipped:
        print("  below the listing threshold: " + ", ".join(skipped))
    return {
        "generated": date.today().isoformat(),
        "hotspot_source": {
            "name": "cancerhotspots.org",
            "url": HOTSPOTS_URL,
            "note": ("Tumour counts are from the cancerhotspots curated cohort, not population "
                     "incidence. The cohort is sequencing-study derived and weighted toward solid tumours."),
            "hotspots": len(hotspots),
        },
        "incidence_source": GLOBOCAN_SOURCE,
        "regions": regions,
    }


def main() -> int:
    print("Building data/cancers.json")
    payload = build()
    DATA_DIR.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=2) + "\n")
    types = sum(len(r["types"]) for r in payload["regions"])
    genes = {g["gene"] for r in payload["regions"] for t in r["types"] for g in t["genes"]}
    missing = sorted(g for g in genes if g not in featured_genes() and g not in NO_STRUCTURE)
    print(f"  {len(payload['regions'])} regions, {types} cancer types, {len(genes)} genes")
    if missing:
        print(f"  not precomputed ({len(missing)}): {', '.join(missing)}")
    print(f"  wrote {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
