# RAIV-LB-EHR: Risk-Adaptive Integrity Verification for Synthetic EHR Records

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24903030.svg)](https://doi.org/10.5281/zenodo.24903030)

Research reproducibility repository for a comparative study of risk-adaptive and periodic integrity verification in a synthetic electronic health record (EHR) setting.

**Authors:** Vibha Mani and Shruti Jaiswal  
**Affiliation:** Jaypee Institute of Information Technology, Noida, India  
**Corresponding author:** Vibha Mani (technovibha@gmail.com)

## What this study shows

The frozen Phase 10D evaluation compares cyclic (periodic), random, risk, hybrid, age-aware risk, and access-only verification policies under synthetic signal conditions and attack scenarios. At **five checks per window**, cyclic verification detected **37/45 attacks (82.2%)** in each signal condition, while age-aware risk verification detected **31/45 (68.9%)** under informative signals, **29/45 (64.4%)** under weak signals, and **33/45 (73.3%)** under misleading and neutral signals. These results **do not demonstrate superiority** of the age-aware policy. See [Phase10E_Results_Report.md](Phase10E_Results_Report.md) for the full results and statistical cautions.

## Repository contents

- `benchmark.py`: frozen held-out simulation runner; seeds 2000–2019.
- `phase3.py`, `lbehr_validated.py`: authenticated-record verification dependencies.
- `test_phase10b.py`: six scheduler and integrity unit tests.
- `episodes.csv`, `summary.csv`, `COMPLETE.json`: saved held-out simulation outputs.
- `analyze.py`, `paired_comparisons.csv`: paired comparison analysis and saved output.
- `heldout_paired_results.csv`, `cap5_summary.csv`: reported results tables.
- `figure1_detection_cap5.png`, `figure2_quota_sensitivity.png`: figures.
- `requirements.txt`: Python dependencies.
- `SOURCE_MANIFEST.sha256`: SHA-256 checksums regenerated for the flattened GitHub layout (excludes the mutable README and the manifest itself). Verify with `sha256sum -c SOURCE_MANIFEST.sha256` on systems with `sha256sum`.

## Install and test

Requires Python 3.10 or newer. In the repository directory:

```bash
python -m pip install -r requirements.txt
python -m unittest -q test_phase10b.py
```

## Re-run the held-out benchmark

The benchmark is frozen to the original held-out seeds 2000–2019. Run:

```bash
python benchmark.py --seed-start 2000 --seeds 20 --windows 20 --records 60 --caps 3 5 8 10 --out heldout
```

This generates `heldout/episodes.csv`, `heldout/summary.csv` and `heldout/COMPLETE.json`. Existing root-level CSV files are archived outputs from the earlier upload. **Do not overwrite or claim a matching rerun until the results have been compared.**

**Analysis path caveat:** `analyze.py` currently reads `heldout/episodes.csv`. To use it, run the benchmark command above first; then run `python analyze.py`. It writes `paired_comparisons.csv` in the repository root.

## Scope and limitations

All records, signals and attacks are synthetic. The simulator uses trusted in-memory integrity checkpoints, not a deployed blockchain or real hospital records. It does not demonstrate rollback resistance, clinical readiness, validated risk prediction or a hard CPU-time guarantee. Verification quotas are equal for cyclic and age-aware policies; the access-only baseline is not an equal-effort comparator in all settings. Exploratory bootstrap intervals are not adjusted for multiple comparisons. The held-out seeds have already been inspected and should not be treated as untouched evidence after algorithm tuning.

## Release and citation

**Published GitHub release:** [v1.0.1](https://github.com/Vibhamani1/RAIV-LB-EHR/releases/tag/v1.0.1)  
**Zenodo DOI (reported by repository owner):** [10.5281/zenodo.24903030](https://doi.org/10.5281/zenodo.24903030)  
**Software license:** [MIT](LICENSE). The dataset's reuse terms should be confirmed separately.

When citing this research artifact, use the authors, title, version, publication year, and DOI shown on the Zenodo record. Do not confuse the version-specific DOI with a concept DOI if Zenodo displays both.

**Suggested data/code availability statement:** The synthetic experimental code, saved benchmark outputs, and analysis materials associated with this study are publicly available in the RAIV-LB-EHR GitHub repository and archived on Zenodo at https://doi.org/10.5281/zenodo.24903030. No patient data were used.
