# Release v1.0.0 — RAIV-LB-EHR

## Summary
First public research reproducibility release for the synthetic EHR integrity-verification study. Includes frozen Phase 10D held-out benchmark code, Phase 10E results, figures, test suite, dependency list and MIT software license.

## Validation
- 6/6 unit tests passed.
- Held-out simulation rerun: 20 seeds (2000–2019), 4 quotas (3, 5, 8, 10), 4 signal conditions, 3 attack scenarios, 6 policies = 5,760 policy evaluations.
- All non-timing fields in the saved results matched the rerun. CPU and elapsed timings are machine dependent.

## Main finding
At quota 5, cyclic verification detected 37/45 attacks (82.2%) in each signal condition. Age-aware risk verification detected 31/45 (68.9%) under informative, 29/45 (64.4%) under weak, and 33/45 (73.3%) under misleading and neutral signals. **No superiority claim is supported.**

## Reproduce
```bash
python -m pip install -r requirements.txt
python -m unittest -q test_phase10b.py
python benchmark.py --seed-start 2000 --seeds 20 --windows 20 --records 60 --caps 3 5 8 10 --out heldout
python analyze.py
```

## Limitations
Synthetic records and attacks only. Trusted in-memory checkpoint, no real clinical deployment, no persistent checkpoint or rollback protection, no validated real-world risk predictor, and no hard CPU-time guarantee. Bootstrap intervals are exploratory and not adjusted for multiple comparisons. The held-out seeds have already been inspected.

## Licensing and citation
Software: MIT License, copyright (c) 2026 Vibha Mani and Shruti Jaiswal. The dataset's reuse terms should be confirmed separately before assigning a data license. Zenodo DOI: **pending**. Do not cite a DOI until the archive is published.

## Release checklist
- [x] MIT LICENSE file committed
- [x] README with reproducibility instructions
- [x] Benchmark rerun and unit tests reported
- [x] SHA-256 manifest updated for flattened repository layout
- [ ] Confirm dataset reuse license and attribution
- [ ] Create GitHub release tag `v1.0.0` from `main` using this text
- [ ] Connect GitHub repository in Zenodo and archive the release
- [ ] Add actual Zenodo DOI to README and manuscript after publication
