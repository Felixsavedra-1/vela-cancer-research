"""data/cancers.json is the cancer browser's whole source of truth, so its shape,
its counts and its citations are checked here. Network-free."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

DATA = Path(__file__).resolve().parent.parent / "data"
CANCERS = DATA / "cancers.json"

pytestmark = pytest.mark.skipif(not CANCERS.exists(), reason="run scripts/build_cancers.py first")


@pytest.fixture(scope="module")
def payload():
    return json.loads(CANCERS.read_text())


@pytest.fixture(scope="module")
def types(payload):
    return [(r, t) for r in payload["regions"] for t in r["types"]]


def test_sources_are_named_and_linked(payload):
    for key in ("hotspot_source", "incidence_source"):
        src = payload[key]
        assert src["name"]
        assert src["url"].startswith("https://")
    assert "not population incidence" in payload["hotspot_source"]["note"]


def test_regions_are_populated(payload):
    assert len(payload["regions"]) >= 5
    for region in payload["regions"]:
        assert region["id"] and region["name"]
        assert region["types"], f"{region['id']} has no cancer types"


def test_ids_and_tissues_are_unique(types):
    type_ids = [t["id"] for _, t in types]
    tissues = [t["tissue"] for _, t in types]
    assert len(set(type_ids)) == len(type_ids)
    assert len(set(tissues)) == len(tissues)


def test_each_type_has_genes_and_a_blurb(types):
    for _, t in types:
        assert t["name"] and t["blurb"].endswith("."), t["id"]
        assert isinstance(t["mutations"], int) and t["mutations"] > 0, t["id"]
        assert t["genes"], t["id"]
        for g in t["genes"]:
            assert g["gene"].isupper(), (t["id"], g["gene"])
            assert isinstance(g["tumours"], int) and g["tumours"] > 0, (t["id"], g["gene"])
            assert 0 < g["share"] <= 1, (t["id"], g["gene"])
            assert g["residues"], (t["id"], g["gene"])
            assert isinstance(g["featured"], bool)


def test_gene_counts_are_ranked_and_within_the_type_total(types):
    for _, t in types:
        counts = [g["tumours"] for g in t["genes"]]
        assert counts == sorted(counts, reverse=True), t["id"]
        assert sum(counts) <= t["mutations"], t["id"]


def test_featured_genes_have_a_precomputed_file(types):
    for _, t in types:
        for g in t["genes"]:
            exists = (DATA / f"{g['gene']}.json").exists()
            assert g["featured"] == exists, (t["id"], g["gene"])


def test_most_listed_genes_are_precomputed(types):
    genes = {g["gene"]: g["featured"] for _, t in types for g in t["genes"]}
    featured = sum(genes.values())
    assert featured / len(genes) >= 0.9, (
        f"only {featured}/{len(genes)} listed genes are precomputed; "
        "run scripts/precompute.py for the rest"
    )


def test_incidence_figures_carry_a_citation(types):
    for _, t in types:
        gb = t.get("globocan")
        if gb is None:
            continue
        assert gb["site"], t["id"]
        assert isinstance(gb["cases"], int) and gb["cases"] > 0, t["id"]
        assert isinstance(gb["deaths"], int) and gb["deaths"] > 0, t["id"]
        assert gb["deaths"] <= gb["cases"], t["id"]
        assert gb["source"].startswith("https://gco.iarc.who.int/"), t["id"]
        if "components" in gb:
            assert len(gb["components"]) > 1, t["id"]


def test_the_big_cancers_are_reachable(payload):
    """A reader should be able to find lung, breast, bowel and leukemia."""
    ids = {t["id"] for r in payload["regions"] for t in r["types"]}
    assert {"lung", "breast", "colorectal", "leukemia"} <= ids


def test_known_biology_tops_the_right_tissues(payload):
    """Spot checks a clinician would expect: these come out of the data, not a table."""
    top = {t["id"]: t["genes"][0]["gene"] for r in payload["regions"] for t in r["types"]}
    assert top["lung"] == "TP53"
    assert top["pancreas"] == "KRAS"
    assert top["melanoma"] == "BRAF"
    assert top["breast"] == "PIK3CA"
    assert top["thyroid"] == "BRAF"
    assert top["kidney"] == "VHL"
