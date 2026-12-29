# Vela Cancer Research

<p align="center">
  <img src="docs/demo.webp" width="100%" alt="The VELA dashboard with a turning 3D protein. Choosing pancreatic cancer lists its most mutated genes. KRAS opens in 3D, the camera closes in on the G12 mutation, and its priority score of 88.2 is broken down">
</p>

<p align="center">
  <a href="https://github.com/Felixsavedra-1/vela-cancer-research/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/Felixsavedra-1/vela-cancer-research/ci.yml?branch=master&style=flat-square&label=tests&labelColor=0A0A0B" alt="Test status"></a>
  <a href="pyproject.toml"><img src="https://img.shields.io/badge/Python_3.11+-0A0A0B?style=flat-square&logo=python" alt="Python 3.11 or newer"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-0A0A0B?style=flat-square&labelColor=0A0A0B" alt="MIT license"></a>
</p>

<p align="center">
  <a href="https://felixsavedra-1.github.io/vela-cancer-research/cancer-explorer.html"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/launch.webp"><img src="docs/launch-light.webp" width="71" alt="Launch the live page"></picture><br>
  <picture><source media="(prefers-color-scheme: dark)" srcset="docs/launch-text.svg"><img src="docs/launch-text-light.svg" width="187" alt="click to launch"></picture></a><br>
  <sub>for research and education only</sub>
</p>

- **Browse:** choose a body region and a cancer type to see its most mutated genes, with real tumour counts.
- **Explore:** open any of those proteins in 3D, using structures predicted by Google DeepMind's AlphaFold.
- **Explain:** mutated spots are ranked as possible drug targets, and every score is broken down in plain English.

## Quick start

Open the [live page](https://felixsavedra-1.github.io/vela-cancer-research/cancer-explorer.html), or run it yourself:

```bash
git clone https://github.com/Felixsavedra-1/vela-cancer-research.git
cd vela-cancer-research

open cancer-explorer.html    # nothing to install, needs an internet connection
```

New here? Click **Stories**, then **How to read Vela**, for a one-minute tour.

## Details

<details>
<summary><b>Using Vela</b></summary>

<br>

| Control | Action |
|---|---|
| Body region, cancer type | List the most mutated genes, across 26 cancer types |
| Gene box | Open any human gene |
| Hover / click the protein | Identify a spot / explain it |
| Drag / scroll / right-drag | Rotate / zoom / move |
| Confidence, Damage, Flexibility, Priority | Change what the colours show |
| Pockets | Show where a drug could bind |
| What if? | Change the weights and re-rank the list |
| CSV, JSON | Export the ranking |

**Stories** are short guided tours of p53, KRAS G12, BRAF V600E, EGFR and FLT3. The page address updates as you go, so any view can be shared.

</details>

<details>
<summary><b>Methods</b></summary>

<br>

| Question | Measure | Weight | Method |
|---|---|---|---|
| How often is it mutated in tumours? | Recurrence | 35% | Counts from cancerhotspots.org |
| How damaging is a change here? | Pathogenicity | 41% | DeepMind AlphaMissense |
| Could a drug bind here? | Druggability | 24% | Pocket scan of the AlphaFold structure |
| How does the protein move? | Flexibility | Not scored | Elastic network model |

Together these give each mutated spot a score from 0 to 100. The top spots match known biology, such as R273 in TP53, G12 in KRAS and V600 in BRAF.

In a benchmark of 27 genes, the score separated known cancer drivers from other mutated spots with an AUROC of 0.83. Recurrence alone reached 0.87, partly because the known drivers were themselves found by recurrence. The weights were not tuned to this result.

Details are in [`docs/METHODS.md`](docs/METHODS.md) and [`benchmark/REPORT.md`](benchmark/REPORT.md).

</details>

<details>
<summary><b>Python engine and code</b></summary>

<br>

The page works without Python. The engine computes its saved data and can analyse any other gene:

```bash
pip install ".[api]"
uvicorn api.main:app --port 8100    # or: docker compose up
python3 -m http.server              # in a second terminal
```

Then open `http://localhost:8000/cancer-explorer.html?api=http://localhost:8100`.

| Part | Role |
|---|---|
| `cancer-explorer.html` | Vela itself, one page with its data built in |
| `cancer_tool/` | The engine: structures, mutations, pockets, dynamics and scoring |
| `api/`, `app.py` | Live analysis service, and a Streamlit development app |
| `data/` | Saved results for 68 genes |
| `scripts/` | To refresh the data, run `precompute.py`, `build_cancers.py`, then `embed_data.py` |

Run the tests with `pytest`, after installing `requirements.txt`. They need no network.

</details>

<details>
<summary><b>Data and limits</b></summary>

<br>

| Data | Source |
|---|---|
| Genes and proteins | [UniProt](https://www.uniprot.org) |
| 3D structures, predicted damage | [AlphaFold DB](https://alphafold.ebi.ac.uk), with AlphaMissense |
| Mutations in tumours | [cancerhotspots.org](https://www.cancerhotspots.org) |
| Cases and deaths worldwide | [GLOBOCAN 2024](https://gco.iarc.who.int), IARC |
| Drug and disease links | [Open Targets](https://platform.opentargets.org) |

- **Not clinically validated.** The weights were set by judgement. This is not medical advice.
- Compare scores within one protein, not between proteins.
- Tumour counts come from sequencing studies. They do not show how common a cancer is; the GLOBOCAN estimates do.
- Structures are predictions of a single protein chain.
- Pockets are found by shape alone. A pocket does not mean a drug will bind.
- Genes outside the saved set need the engine for ranking, pockets and flexibility.

</details>

---

<p align="center">
  <img src="VRcompany.png" width="250" alt="Vedra Research">
</p>
