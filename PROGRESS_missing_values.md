==================================
HOW FIND THE MISSING VALUES INFORMATION!!!!

https://chatgpt.com/s/t_6a4a15bb3cd0819185522aefe316b360

==================================

# Amex Campus Challenge R1 — Progress Tracker

**Date Started:** 2026-07-05  
**Current Phase:** Data Cleaning & Preparation  
**Status:** ✅ Missing Value Treatment Complete

---

## ✅ Completed: Missing Value Treatment (2026-07-05)

### Summary
- **Source:** `6a3eb196bc7a3_campus_challenge_r1_data.csv` (500,000 rows × 23 features)
- **Output:** `data_cleaned.csv` (500,000 rows × 29 columns: original 23 + 5 indicator flags + id)
- **Missing cells before:** 2,317,105  
- **Missing cells after:** 0  
- **Strategy:** Structure-aware imputation — every treatment justified by EDA

### Treatment Details

| Feature Group | Missing % | Root Cause | Treatment | Flag Added |
|---|---|---|---|---|
| **f4, f21** (rewards) | 51.4% | Co-missing (257,228 rows) = not enrolled | Impute 0 | `has_rewards` |
| **f17, f18** (lend line) | 58.5%/61.9% | 292,254 co-missing = no product; 17,190 gap rows | Co-missing→0, gap→ratio-imputed (f18/f17≈0.99) | `has_lend_line` |
| **f6–f10** (spend cats) | 23.1% | Same 115,698 co-missing. **EDA finding:** f5 mean is 3245 for missing group vs 3530 for non-missing → NOT "$0 spend", reporting gap | Median impute (~4k–14k per cat) | `has_category_detail` |
| **f13–f16** (benefits) | 2.7% | Co-missing (13,716 rows) = no premium products | Impute 0 | `has_premium_benefits` |
| **f22, f23** (email) | 18.9%/87.8% | f23 only present when f22>0; missing f23+open=legit 0 | Impute 0 | `has_email_data` |
| **f5, f11, f12, f19, f20** | 0.02–5% | Low/no structure | Median | — |

### Key Findings
1. **f4/f21 co-missing perfectly** (±0 mismatch) → classic "product not enrolled"  
2. **f17/f18 mostly co-missing** but 17,190 extra rows have f17 but not f18 → ratio-imputed using median f18/f17 ≈ 0.99 from 190,556 complete rows  
3. **f6–f10 spending hypothesis REJECTED:** Roadmap assumed missing = $0 spend per category. EDA shows f5 (total spend) has nearly identical mean in missing group (3245) vs present group (3530), disproving this. Used median instead.  
4. **Negative values detected:** Only f7 has 22,451 negative values (~5.8%). Not removed — may represent refunds/reversals (legitimate in spend data).  
5. **All indicator flags created:** Binary columns marking product enrollment/data availability. These are direct features for the scoring formula (e.g., high-profitability segments may involve specific product bundles).

### Output Files
```
data_cleaned.csv                         # Clean, no NaNs, 29 columns
scripts/clean_missing.py                 # Treatment implementation
missing_value_treatment_report.md        # Detailed log
```

### Validation
- ✅ Zero missing values remain  
- ✅ No rows dropped (all 500,000 preserved)  
- ✅ All imputations documented & justified  
- ✅ Flag prevalence sanity-checked:
  - has_rewards: 48.55% (242,772 enrolled)
  - has_lend_line: 41.55% (207,746 active)
  - has_category_detail: 76.86% (detailed spend recorded)
  - has_premium_benefits: 97.26% (mostly have access)
  - has_email_data: 81.07% (high email engagement tracking)

---

## ✅ Completed: Exploratory Data Analysis (2026-07-05)

Full writeup in `FEATURE_REPORT.md`, ratio ideas (not yet implemented) in
`DERIVED_FEATURES.md`, raw outputs in `eda_outputs/`. Headline findings:

1. 15/23 features are **top-coded/censored** at a hard max (1–9% of rows exactly
   at max) — not organic heavy tails. Don't winsorize further; add `_is_capped`
   flags instead.
2. f6–f10 median-imputation spike is visible in histograms but the strong
   inter-category correlation (0.5–0.72) is confirmed **real**, not an
   imputation artifact (checked on non-imputed rows only).
3. Spend (f5) is essentially uncorrelated with risk/revolve/rewards (|r|≤0.12) —
   revenue and risk are separable dimensions, good for an additive formula.
4. f11 (risk) vs f3 (collection calls) r=0.58 — using both as independent cost
   terms risks double-counting the same distress signal.
5. Benefit usage (f16) anti-correlates with cancellation calls (r=-0.51) —
   benefits look like a retention cost, not pure waste.
6. KMeans segment discovery does **not** find natural transactor/revolver/
   dormant clusters — it splits almost entirely on spend magnitude. Segments
   should be business-rule thresholds, not an unsupervised step.

## ⏭️ Next Steps (Per ROADMAP.md § 5)

### Step 2: Build v0 Heuristic Score
- [ ] Outlier winsorization (1st/99th percentile per feature)
- [ ] Log-transform highly skewed $ features (f1, f5, f17)
- [ ] Z-score normalization to prevent scale dominance (f17 in tens of thousands, f11 in 0–0.3)
- [ ] Implement profitability formula:
  ```
  Revenue = w1·(f1 × APR) + w2·(f5 × interchange) + w3·(f19+f20)×fee_share + w4·(f4−f21)×point_value
  Cost = w5·(f21×point_value) + w6·(f13×lounge_cost) + w7·(f14+f15+f16) + w8·(f11×f17/f18) + w9·(f2+2×f3)
  Score = rank(Revenue − Cost)
  ```
- [ ] Use benchmarked constants:
  - APR ≈ 26%  
  - Interchange ≈ 2%  
  - Cost/point ≈ 1.5¢  
  - Lounge ≈ $40/visit  
  - Loss rate = f11 × exposure

### Step 3: Sanity-check Ranking
- [ ] Pull top-20% (100,000 customers)
- [ ] Verify high spend, low churn, low revolve, decent risk score
- [ ] Identify dominant patterns (transactors vs revolvers vs dormant)

### Step 4: Segment Check
- [ ] Cluster by (f1-relative, f5, f11) patterns
- [ ] Confirm formula ranks each segment sensibly

### Step 5: Generate Submission v0
- [ ] Populate `Predictions` sheet (id, Prediction = Score_i)
- [ ] Fill `Profitability Framework` sheet (equation, roles, weights, transformations, assumptions, validation)

### Step 6 (Optional): ML-assisted Smoothing
- [ ] Train LightGBM/XGBoost on v0 heuristic score as pseudo-label
- [ ] Blend: final_score = 0.5 × heuristic_rank + 0.5 × model_rank
- [ ] Validate top-20% overlap

### Step 7: Leaderboard Iteration
- [ ] Submit v0, get public (70%) score feedback
- [ ] Adjust revenue/cost weights if needed (keep changes explainable)

---

## 📋 Deliverables Checklist

- [ ] `Predictions` sheet (all 500,000 ids, no NaNs)
- [ ] `Profitability Framework` sheet (equation, roles, logic, assumptions, validation)
- [ ] Internal validation (stability check on top-20% membership)
- [ ] Feature importance / weight table for writeup
- [x] Missing value strategy documented
- [x] No NaN values in final dataset

---

## 📊 Dataset Overview (After Cleaning)

| Metric | Value |
|---|---|
| Rows | 500,000 |
| Columns (original features) | 23 |
| New indicator flags | 5 |
| Total columns | 29 |
| Missing values | 0 |
| Duplicate ids | 0 |
| Value range (f1, revolve) | 0–17,968 |
| Value range (f5, total spend) | 0–13,597 |
| Value range (f11, risk score) | 0–0.33 |
| Negative values found | Only f7: 22,451 (refunds/reversals) |

---

## 🔍 Notes for Framework Writeup

1. **f6–f10 are not literal category breakdowns of f5**  
   - Correlation f5 vs sum(f6:f10) is only 0.10  
   - f5 mean > sum(f6:f10) by 44,977 on average  
   - Likely f5 includes other categories not in f6–f10 (online, groceries, etc.)  
   - Missing structure suggests reporting threshold or optional category coding, not zero spend  

2. **Product enrollment matters**  
   - Customers with no rewards enrolled (f4/f21=0) represent 51% of book  
   - No lend line (f17/f18=0) = 59% of book  
   - These segments may have different profitability drivers  

3. **Engagement flags are strong signals**  
   - 81% have email tracking data → engagement proxy  
   - 97% have benefits access → mostly premium-tier  
   - Dormant (no email, no login) is minority signal for churn risk  

---

## 🛠️ Technical Stack

- **Language:** Python 3  
- **Libraries:** pandas, numpy (scikit-learn, xgboost, lightgbm for later phases)  
- **Venv:** `.venv/` (all dependencies installed)  
- **Script location:** `scripts/clean_missing.py`  
- **IDE:** VSCode (Claude Code)

---

**Last Updated:** 2026-07-05 13:52 UTC
