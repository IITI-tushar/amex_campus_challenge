# Amex Campus Challenge R1 — EDA Progress

**Date Started:** 2026-07-05  
**Date Completed:** 2026-07-05  
**Phase:** Exploratory Data Analysis (Step 1)  
**Status:** ✅ Complete

---

## ✅ Completed: Exploratory Data Analysis (2026-07-05)

### Summary

Comprehensive EDA on `data_cleaned.csv` (500,000 rows × 29 columns) across six dimensions:

1. **Per-feature distributions** — mean, median, std, min/max, percentiles (1/25/50/75/99), skewness, kurtosis
2. **Transformation guidance** — identified 11 features with `recommend_log1p=True` (skew > 1.5)
3. **Correlation analysis** — full 23×23 Pearson matrix + focused heatmap on spend/revolve/risk/rewards/benefits/churn block
4. **Outlier / capping analysis** — identified 15/23 features as **top-coded/censored** (1–9% of rows at hard max), NOT organic outliers
5. **Feature relationships** — scatter plots: spend vs risk, revolve vs spend, rewards vs spend (all nearly uncorrelated, r ≤ 0.12)
6. **Segment discovery** — KMeans(k=4) on [revolve-to-limit, log-spend, risk] does NOT find natural transactor/revolver/dormant clusters; split is dominated by spend magnitude

### Key Deliverables

- **FEATURE_REPORT.md** — human-readable per-feature summaries, 9 headline findings, outlier decision framework
- **DERIVED_FEATURES.md** — candidate ratios/composites to build in next phase (utilization, spend structure, rewards economics, risk-adjusted, engagement, capping flags)
- **eda_outputs/** — 10 files:
  - `feature_profile.csv` — per-feature stats table (23 rows × 18 columns)
  - `correlation_matrix.csv` — full 23×23 Pearson correlation
  - `outlier_percentiles.csv` — p75/p99/p99.5/p99.9/max per feature
  - `segment_clusters.csv` — KMeans cluster summary
  - `correlation_focus.png` — focused heatmap (spend/revolve/risk/rewards/benefits block)
  - `histograms_log1p_monetary.png` — 11 monetary features in log1p scale
  - `histograms_other.png` — counts/flags/engagement features in raw scale
  - `boxplots_monetary.png` — 6 key monetary features (log1p)
  - `scatter_relationships.png` — three key bivariate relationships
  - `segment_scatter.png` — KMeans cluster visualization (spend vs revolve-to-limit)
- **scripts/eda.py** — reusable analysis script (run: `.venv/bin/python scripts/eda.py`)

---

## 🔍 Headline Findings (implications for formula building)

### Finding 1: Top-coding, not organic outliers
- **p99 = p99.5 = p99.9 = max** for 15/23 features (f1, f4, f6, f8, f9, f11, f17, f18, f21, f23, etc.)
- 1–9% of rows sit exactly at the hard ceiling (e.g., f4 caps at 697,899.35, f21 at 365,166.15, f1 at 17,967.73)
- **Action:** Don't winsorize further. Add per-feature `_is_capped` binary flags so the formula/model knows "hit the ceiling = true value unknown, at least this large."

### Finding 2: Spend-risk independence
- Spend (f5) vs risk (f11): r = −0.05 (essentially uncorrelated)
- Spend (f5) vs revolve (f1): r = 0.03
- Spend (f5) vs rewards (f4): r = 0.12
- **Implication:** Interchange revenue (spend-driven) and credit-risk cost (revolve/risk-driven) are largely orthogonal. Additive Revenue − Cost structure is sound; won't double-count.

### Finding 3: Risk-distress coupling
- Risk score (f11) vs collection calls (f3): r = 0.58 (strongest relationship in focused block)
- **Implication:** If using both f11 and f3 as cost drivers, weight f3 as a smaller *incremental* penalty, not an equally-weighted independent term (avoids double-counting distress signal).

### Finding 4: Benefit-churn relationship
- Entertainment credit (f16) vs cancellation calls (f2): r = −0.51
- Benefit users churn less — benefits are a retention cost buying value, not pure waste
- **Implication:** Formula shouldn't treat all benefit cost as loss without crediting retention.

### Finding 5: No natural segment clusters
- KMeans(k=4) dominated by spend magnitude (near-vertical split at log-spend ≈ 4.5)
- Revolve-to-limit is a continuum, not multi-modal
- **Implication:** Define transactor/revolver/dormant segments by business-rule thresholds for sanity checks (Step 3/4 roadmap), not by unsupervised clustering.

### Finding 6: f6–f10 intercorrelation is real
- Median imputation on 115,698 co-missing rows creates visible spike in histograms
- BUT correlations (0.5–0.72) hold even on non-imputed-only subset (384,302 rows)
- Genuine "wallet size" effect: customers who spend more in one category spend more in most
- **Action:** Imputation artifact (spike) is documented; inter-category correlations are real business signal.

### Finding 7: Skew distribution
- 11 features need log1p transform: f1, f4, f6, f8, f9, f10, f11, f12, f13, f17, f18, f21, f23
- 12 features are close-to-symmetric or bounded/discrete: f2, f3, f5, f7, f14, f15, f16, f19, f20, f22

### Finding 8: Negative spend (f7)
- f7 (Other Spend) has 22,451 negative values (~5.8% of non-missing)
- Likely refunds/reversals — kept as legitimate signed spend, not removed

### Finding 9: Sparse engagement
- f23 (emails clicked, 6m) is 87.8% zero/missing
- f22 (emails opened, 6m) is 18.9% missing
- f23 only defined when f22 > 0
- **Action:** Fold f23 into a composite engagement score with f12/f22 rather than weighting alone.

---

## 📊 Per-Feature Snapshot

| Feature | Type | % Zero | % Missing (before) | Skew | log1p? | Top-coded? | Key Insight |
|---|---|---|---|---|---|---|---|
| f1 | Revolve | 53.2% | 0% | 2.23 | Yes | Yes (2.6%) | Transactors are 53% of book |
| f2 | Churn flag | 82.6% | 0% | 1.72 | Yes | No (binary) | Binary, not count |
| f3 | Collections flag | 89.1% | 0% | 2.52 | Yes | No (binary) | Correlates with f11 (r=0.58) |
| f4 | Rewards balance | 51.4% | 51.4% | 3.14 | Yes | Yes (1.2%) | Co-missing with f21 |
| f5 | Total spend | 6.5% | 1.3% | 1.39 | No | Yes (2.6%) | Least skewed monetary |
| f6–f10 | Category spend | 7–28% | 23.1% | 2.0–2.6 | Yes | Yes (2%) | Median-imputed, correlate 0.5–0.72 |
| f11 | Risk score | 33.0% | 0.5% | 2.77 | Yes | Yes (2.6%) | Range 0–0.326; most important cost |
| f12 | Logins | 0.1% | 5% | 1.52 | Yes | Yes (2.9%) | Top-coded at 116 |
| f13–f16 | Benefits | 2.7–73.7% | 2.7% | 0.5–1.9 | Mixed | Some | f16 left-skewed (unusual) |
| f17–f18 | Lend line | 58.5% | 58–62% | 1.6–1.7 | Yes | Yes (1.1%) | r=0.957 (near-duplicate); 58% missing |
| f19–f20 | Accounts | 0% | ~0% | 1.0–1.6 | No | No | Discrete 1–4 and 1–2 |
| f21 | Rewards redeemed | 72.2% | 51.4% | 3.10 | Yes | Yes (1.3%) | Co-missing with f4 |
| f22–f23 | Email engagement | 29–88% | 19–88% | 1.2–3.5 | Yes | Some | f23 very sparse (87.8% zero) |

---

## 🛠️ Capping Decision Framework

Per `max / p75` ratio (from `eda_outputs/outlier_percentiles.csv`), descending:

**Strong candidates for `_is_capped` flags** (>1% at hard max):
- f21 (43.4×), f11 (26.2×), f4 (15.0×), f9 (10.0×), f8 (8.6×), f1 (7.4×), f6 (5.8×)

**Moderate candidates** (3–5× ratio):
- f10 (4.9×), f7 (4.9×), f18 (4.3×), f17 (4.0×), f13 (3.0×)

**Not outliers; already handling**:
- f14, f12, f5, f22, f20, f19, f15, f16 (all <3× or already discrete)

**Real decision**: Log-transform skewed features + add `_is_capped` flags for plausibility reasoning downstream.

---

## ⏭️ Next Steps (Per ROADMAP.md § 5, Step 2)

### Step 2: Feature Engineering & Normalization

- [ ] Build derived features from `DERIVED_FEATURES.md`:
  - `revolve_util = f1 / f17` (guard has_lend_line)
  - `breakage = f4 - f21`
  - `redemption_rate = f21 / f4` (guard has_rewards)
  - Category spend shares: `f6_share = f6 / f5`, etc.
  - Engagement composite: `engagement = w·log(f12+1) + w·log(f22+1) + w·log(f23+1)`
  - `_is_capped` flags for f1, f4, f6, f8, f9, f11, f17, f18, f21
- [ ] Log-transform all `recommend_log1p=True` features
- [ ] Z-score normalize each component (Revenue/Cost/Risk separately before summing) to prevent scale dominance
- [ ] Document all transformations

### Step 3: Build v0 Heuristic Score (Revenue − Cost formula)

Per ROADMAP.md § 3, implement:

```
Revenue = w1·(log(f1+1) × APR) 
        + w2·(log(f5+1) × interchange_rate)
        + w3·(f19 + f20) × annual_fee_share
        + w4·breakage·cost_per_point

Cost = w5·(log(f21+1)·cost_per_point)
     + w6·(f13 × cost_per_lounge_visit)
     + w7·(f14 + f15 + f16)
     + w8·(f11 × f17)
     + w9·(f2 + 1.5·f3)  // f3 discounted due to f11 coupling

Score = rank(Revenue − Cost)
```

Use benchmarked constants from ROADMAP.md:
- APR ≈ 26%
- Interchange ≈ 2%
- Cost/point ≈ 1.5¢
- Lounge ≈ $40/visit
- Loss rate = f11 × exposure

### Step 4: Sanity-check Ranking

- [ ] Pull top-20% (100,000 customers)
- [ ] Verify: high spend, low churn (low f2/f3), low revolve-to-spend ratio, low risk
- [ ] Check dominance by pattern: benefit-only users? Dormant? Over-limit?
- [ ] If top-20% looks broken, rebalance weights in Step 3

### Step 5: Business Segment Validation

- [ ] Define thresholds (not KMeans):
  - Transactor: `f1 == 0 and f5 > median`
  - Revolver: `f1 > 0 and f1/f17 > 0.3`
  - Dormant: `f5 < 20th pct and f12 < 20th pct`
- [ ] Confirm formula ranks each segment sensibly (not just maximizing one archetype)

### Step 6: Generate Submission v0

- [ ] Populate `Predictions` sheet (id, Prediction = Score)
- [ ] Fill `Profitability Framework` sheet (equation, roles, weights, transformations, assumptions, validation)
- [ ] No NaNs in final output

---

## 📋 Deliverables Checklist (Master)

| Item | Status | Location |
|---|---|---|
| Missing value strategy | ✅ | `PROGRESS_missing_values.md` |
| EDA complete | ✅ | `FEATURE_REPORT.md`, `eda_outputs/` |
| Derived feature ideas | ✅ | `DERIVED_FEATURES.md` |
| v0 heuristic formula code | ⏳ | *Next* |
| Sanity-check (top-20% review) | ⏳ | *Next* |
| Segment validation | ⏳ | *Next* |
| `Predictions` sheet (500k ids) | ⏳ | *Next* |
| `Profitability Framework` sheet | ⏳ | *Next* |
| Internal stability check | ⏳ | *Next* |
| Feature importance / weight table | ⏳ | *Next* |

---

## 📁 File Structure

```
.
├── ROADMAP.md                              roadmap & formula template
├── PROGRESS_missing_values.md              (completed 2026-07-05)
├── PROGRESS_eda.md                         ← YOU ARE HERE
├── FEATURE_REPORT.md                       EDA writeup + per-feature notes
├── DERIVED_FEATURES.md                     candidate ratios (not yet implemented)
├── data_cleaned.csv                        500k rows × 29 cols (input to EDA)
├── scripts/
│   ├── clean_missing.py                    missing-value treatment (completed)
│   └── eda.py                              EDA script (just ran)
└── eda_outputs/
    ├── feature_profile.csv                 per-feature stats
    ├── correlation_matrix.csv              23×23 Pearson corr
    ├── outlier_percentiles.csv             p75/p99/p99.5/p99.9/max
    ├── segment_clusters.csv                KMeans summary
    ├── correlation_focus.png               focused heatmap
    ├── histograms_log1p_monetary.png       11 monetary features
    ├── histograms_other.png                9 other features
    ├── boxplots_monetary.png               6 key features (log scale)
    ├── scatter_relationships.png           3 bivariate scatters
    └── segment_scatter.png                 KMeans cluster plot
```

---

## 🔧 Technical Stack

- **Language:** Python 3.12
- **Libraries:** pandas 3.0.3, numpy 2.5.1, matplotlib 3.11.0, scipy 1.18.0, scikit-learn 1.9.0
- **Venv:** `.venv/` (all dependencies pre-installed)
- **IDE:** VSCode (Claude Code)

---

## 🎯 Readiness Checklist for Step 2 (Feature Engineering)

- ✅ All features profiled and understood
- ✅ Transformation guidance clear (log1p for 11 features)
- ✅ Correlations analyzed; no surprises (spend-risk independence good news)
- ✅ Top-coding recognized (not outliers; need flags)
- ✅ Missing-value treatment frozen (no further changes to `data_cleaned.csv`)
- ✅ Segment discovery interpreted (business-rule thresholds, not unsupervised)
- ✅ Candidate derived features listed (ready to build)
- ✅ No blockers to proceeding → **Ready to build v0 formula**

---

**Last Updated:** 2026-07-05 14:15 UTC  
**Next Phase:** Feature Engineering & v0 Formula (Step 2)
