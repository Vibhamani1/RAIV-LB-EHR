# Phase 10D: Independent held-out validation

This package reuses the Phase 10B scheduler and experiment generator without altering selection or attack generation. The only benchmark code changes remove the development-seed restriction, require the **exact** held-out seed range 2000–2019, and correct the metadata caveat.

## Reproduce

Requires Python 3.10+ and numpy; `analyze.py` additionally requires pandas.

```bash
python -m unittest -q test_phase10b.py
python benchmark.py --seed-start 2000 --seeds 20 --windows 20 --records 60 --caps 3 5 8 10 --out heldout
python analyze.py
```

## Interpretation

The proposed age-aware method did **not** beat cyclic verification on the independent seeds. Bootstrap confidence intervals resample 20 seeds, with all three attack scenarios grouped within a seed; they are exploratory intervals and not multiplicity-adjusted. Signal conditions and attack scenarios are synthetic; no clinical data, validated real-world predictive signals, persistent authenticated checkpoints, rollback defense, or hard CPU-time guarantee. The access-only baseline performs the entire quota under this generator at cap 5, so it is **not** an informative reduced-check comparator. Timing depends on the machine and includes Python overhead; CPU and elapsed time are not cryptographic-operation-only measures. The baseline and age-aware method use equal quotas.

The held-out seeds have now been used. Any subsequent algorithm tuning would invalidate the claim that this same held-out set is independent for the tuned algorithm.
