# Phase 10E: Held-out results and statistical interpretation

## Scope and provenance
This report analyzes the **frozen Phase 10D held-out dataset**, seeds 2000–2019, 20 windows per episode, 60 synthetic records, and quotas 3, 5, 8, 10. There are 5,760 policy evaluations. This is synthetic simulation evidence, not hospital deployment evidence. The same 20 seeds are reused across arms and policies; the 45 attack episodes per arm at each quota must not be treated as 45 independent seeds.

## Primary comparison (five checks per window)

| Synthetic signal condition | Periodic detected / attacks | Age-aware detected / attacks | Difference (percentage points) | Exploratory seed-bootstrap 95% interval |
|---|---:|---:|---:|---:|
| Informative | 37/45 (82.2%) | 31/45 (68.9%) | -13.33 | [-23.33, +7.50] |
| Weak | 37/45 (82.2%) | 29/45 (64.4%) | -17.78 | [-29.17, -1.67] |
| Misleading | 37/45 (82.2%) | 33/45 (73.3%) | -8.89 | [-16.67, +10.83] |
| Neutral | 37/45 (82.2%) | 33/45 (73.3%) | -8.89 | [-18.33, +4.17] |

**Interpretation:** The age-aware hybrid does not outperform periodic verification at quota five in any of the four signal conditions. Only the weak-signal exploratory bootstrap interval excludes zero, in favor of periodic verification. Intervals are not multiplicity-adjusted and do not establish a formal equivalence or noninferiority result.

## Quota sensitivity
At quota three, both methods detect 25/45 attacks (55.6%) in each condition. At quota eight, periodic detects 42/45 (93.3%) and age-aware detects 40–41/45 (88.9–91.1%). At quota ten, both methods detect 42–44 of 45 attacks depending on signal condition, with small mixed differences. See `heldout_paired_results.csv` for all comparisons.

## Coverage and verification effort
- cyclic: mean unique records in first ten windows 50.00/60; over all 20 windows 60.00/60; mean total checks 100.00; mean recorded CPU time 2.332 ms per episode.
- age_risk: mean unique records in first ten windows 47.58/60; over all 20 windows 60.00/60; mean total checks 100.00; mean recorded CPU time 2.648 ms per episode.

The periodic policy's systematic coverage is a plausible explanation for its advantage, but these observations do not establish a causal mechanism without controlled ablations. CPU timings are machine- and implementation-dependent; do not claim hard real-time guarantees. The access-only baseline has unequal or uninformative effort under this simulator and is excluded from equal-budget claims.

## Integrity alerts and limitations
Across the complete held-out file, the recorded false integrity alert count is **0**. This reflects the trusted in-memory cryptographic reference in the simulator; it is not an anomaly-detector false-positive estimate.

Other limitations: no clinical EHR data, no independently validated risk predictor, no persistent authenticated checkpoint, no rollback defense, no guaranteed CPU-time budget, and limited attack models. The held-out set has now been inspected and must not be reused as untouched evidence after any tuning.

## Manuscript-ready results paragraph
On an independent synthetic evaluation comprising 20 reserved random seeds (2000–2019), 60 records, and 20 verification windows per episode, periodic verification consistently matched or exceeded the age-aware risk-adaptive scheduler at a quota of five checks per window. Across informative, weak, misleading, and neutral signal conditions, periodic verification detected 37/45 attacks (82.2%) per condition, whereas the age-aware scheduler detected 31/45 (68.9%), 29/45 (64.4%), 33/45 (73.3%), and 33/45 (73.3%), respectively. The corresponding paired differences were −13.33, −17.78, −8.89, and −8.89 percentage points. Exploratory seed-cluster bootstrap intervals did not exclude zero except under weak signals, where the interval favored periodic verification. These findings do not support superiority of the proposed scheduler; rather, they underscore the importance of systematic coverage when observable risk signals are uncertain. Results are limited to the specified synthetic simulator and trusted in-memory integrity checkpoints.

## Decision for Phase 10F
Do not tune further on these held-out results. Draft the paper as a **careful comparative/negative-results study**, with a candid novelty and journal-scope assessment before submission. If a journal demands a superior novel algorithm, this evidence is insufficient.
