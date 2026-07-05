# Feature Report — EDA on `data_cleaned.csv`

Source: `scripts/eda.py`. Full numeric outputs in `eda_outputs/` (`feature_profile.csv`,
`correlation_matrix.csv`, `outlier_percentiles.csv`, `segment_clusters.csv`, plus PNGs).

## Headline findings (read this before building the formula)

1. **Nearly every monetary/count feature is top-coded (censored), not naturally
   heavy-tailed.** `p99 == p99.5 == p99.9 == max` for 15 of 23 features, and 1–9%
   of rows sit at the *exact* max value (e.g. f19 caps at 4, f13 caps at 3, f4 caps
   at 697,899.35, f21 caps at 365,166.15, f1 caps at 17,967.73). This is a data
   generation artifact — the source system truncated values at a reporting ceiling.
   **Implication: don't winsorize these — they're already capped.** Instead add a
   `_is_capped` flag per feature so the formula/model can treat "hit the ceiling"
   as its own signal (true value could be arbitrarily higher) rather than treating
   the cap value as a precise number.
2. **Median imputation on f6–f10 (23.1% missing, 115,698 rows) creates a visible
   artificial spike** in the middle of each category's distribution (see
   `eda_outputs/histograms_log1p_monetary.png`). This is expected/intentional
   (documented in `PROGRESS_missing_values.md`), but be aware it slightly
   compresses variance for those columns — the `has_category_detail` flag exists
   precisely to let the model discount these rows if needed.
3. **f6–f10 correlations (0.5–0.72) are real, not an imputation artifact** —
   verified by recomputing correlation on non-imputed rows only (384,302 rows):
   correlations barely move (e.g. f6–f9: 0.72 full vs 0.70 non-imputed). This is a
   genuine "wallet size" effect: customers who spend more in one category spend
   more in most categories.
4. **Total spend (f5) is essentially uncorrelated with risk, revolve, and rewards**
   (all |r| ≤ 0.12; see `eda_outputs/correlation_focus.png` and
   `eda_outputs/scatter_relationships.png` — the scatter clouds are flat squares,
   not diagonal bands). This is good news for the formula: interchange revenue
   (spend-driven) and credit-risk cost (revolve/risk-driven) are largely
   independent dimensions, so summing them additively won't double-count the same
   underlying behavior.
5. **f11 (risk score) vs f3 (collection calls): r = 0.58** — by far the strongest
   relationship in the focused block. Risk score already captures most of what
   collections-call distress signals; if both are used as cost drivers, weight f3
   as a smaller *additional* penalty, not an equally-weighted independent cost, to
   avoid double-counting the same underlying credit distress.
6. **Benefit usage anti-correlates with cancellation calls**: f16 (entertainment
   credit used) vs f2 (cancellation calls) r = −0.51, vs f3 r = −0.40. Engaged
   benefit users churn less — consistent with benefits being a retention cost, not
   pure waste; the formula shouldn't treat all benefit cost as pure loss without
   crediting the retention value it's buying.
7. **Segment discovery (KMeans, k=4) does not find natural transactor/revolver/
   dormant clusters.** The algorithm mostly just splits on spend magnitude (a
   vertical line at log-spend ≈ 4.5), and revolve-to-limit ratio is a continuum,
   not distinct blobs (see `eda_outputs/segment_scatter.png`). **Conclusion:
   customer archetypes (transactor/revolver/dormant) should be defined by
   business rule/threshold, not discovered unsupervised** — the data doesn't
   naturally separate into those groups, so don't force a clustering step into
   the pipeline expecting it to "find" the segments described in the roadmap.
8. **f7 (Other Spend) has 22,451 negative values (~5.8% of non-missing rows)** —
   plausibly refunds/reversals. Not removed; kept as legitimate signed spend.
9. Every roadmap-listed skewed monetary feature (f1, f4, f6, f8, f9, f10, f11,
   f17, f18, f21, f23) has skew > 1.5 and is flagged `recommend_log1p = True` in
   `eda_outputs/feature_profile.csv`. f5, f7, f14, f15, f16, f19, f22 are close to
   symmetric or bounded/discrete and do not need a log transform.

## Per-feature summary

| Feature | Description | Mean | Median | Std | P1 | P75 | P99 | Max | Skew | % Zero | log1p? |
|---|---|---|---|---|---|---|---|---|---|---|---|
| f1 | Avg Revolve Balance (12m) | 2467.3 | 0.0 | 4801.3 | 0 | 2436.2 | 17967.7 | 17967.7 | 2.23 | 53.2% | Yes |
| f2 | Cancellation Calls (12m) | 0.17 | 0 | 0.38 | 0 | 0 | 1 | 1 | 1.72 | 82.6% | Yes (binary flag, really) |
| f3 | Cancellation Calls due to Collection | 0.11 | 0 | 0.31 | 0 | 0 | 1 | 1 | 2.52 | 89.1% | Yes (binary flag, really) |
| f4 | Rewards Points Balance | 61473.3 | 0.0 | 142581.8 | 0 | 46511.1 | 697899.4 | 697899.4 | 3.14 | 51.4% | Yes |
| f5 | Total Spend (12m) | 3448.3 | 2165.9 | 3690.0 | 0 | 4857.2 | 13596.3 | 13596.3 | 1.39 | 6.5% | No |
| f6 | Airline Spend (12m) | 8641.5 | 4022.8 | 12516.8 | 0 | 9069.3 | 52198.4 | 52198.4 | 2.26 | 11.2% | Yes |
| f7 | Other Spend (12m) | 27020.8 | 14396.3 | 35308.0 | -274.6 | 29980.6 | 146700.6 | 146700.6 | 2.12 | 0.1%* | No |
| f8 | Entertainment Spend (12m) | 1240.9 | 304.0 | 2269.8 | 0 | 1095.4 | 9419.9 | 9419.9 | 2.47 | 24.0% | Yes |
| f9 | Lodging Spend (12m) | 1330.8 | 264.7 | 2582.6 | 0 | 1085.4 | 10829.0 | 10829.0 | 2.58 | 28.1% | Yes |
| f10 | Dining Spend (12m) | 3903.6 | 1801.8 | 5396.5 | 0 | 4397.0 | 21650.6 | 21650.6 | 2.04 | 7.4% | Yes |
| f11 | Avg Risk Score (12m) | 0.034 | 0.001 | 0.082 | 0 | 0.012 | 0.326 | 0.326 | 2.77 | 33.0% | Yes |
| f12 | Login Counts | 30.3 | 19.0 | 30.4 | 1 | 40.0 | 116.0 | 116.0 | 1.52 | 0.1% | Yes |
| f13 | Lounge Access Count | 0.47 | 0 | 0.90 | 0 | 1.0 | 3.0 | 3.0 | 1.86 | 73.7% | Yes |
| f14 | Credits Used — Airlines | 41.9 | 0.0 | 71.3 | 0 | 68.6 | 200.0 | 200.0 | 1.38 | 67.9% | No (bounded, discrete-ish) |
| f15 | Cab Benefit Usage | 3.88 | 3.0 | 3.89 | 0 | 7.0 | 11.0 | 11.0 | 0.52 | 34.5% | No |
| f16 | Entertainment Credit Used | 51.9 | 63.1 | 19.6 | 0 | 64.4 | 64.4 | 64.4 | -1.38 | 2.7% | No (left-skewed, capped) |
| f17 | Total Lend Line Amount | 10040.3 | 0.0 | 16386.1 | 0 | 16128.0 | 63800.0 | 63800.0 | 1.67 | 58.5% | Yes |
| f18 | Total Consumer Lend Line | 9084.4 | 0.0 | 14711.5 | 0 | 14850.0 | 54800.0 | 63174.5 | 1.60 | 58.5% | Yes |
| f19 | # Supplementary Accounts | 1.80 | 2.0 | 0.97 | 1 | 2.0 | 4.0 | 4.0 | 1.01 | 0% | No (discrete 1–4) |
| f20 | # Active Charge Cards | 1.19 | 1.0 | 0.39 | 1 | 1.0 | 2.0 | 2.0 | 1.56 | 0% | Yes (binary-ish) |
| f21 | Rewards Redeemed (12m) | 30458.3 | 0.0 | 75573.0 | 0 | 8422.2 | 365166.2 | 365166.2 | 3.10 | 72.2% | Yes |
| f22 | Emails Opened (6m) | 3.71 | 2.0 | 4.16 | 0 | 6.0 | 15.0 | 15.0 | 1.24 | 29.3% | No |
| f23 | Emails Clicked (6m) | 0.16 | 0 | 0.48 | 0 | 0 | 2.0 | 3.0 | 3.50 | 87.8% | Yes |

*f7's "% zero" is near-0 because it has negative values (refunds) instead of a
zero floor — see finding 8.

### Notes per feature (missing-value treatment recap + EDA read)

- **f1** Revolve balance. 53% at exactly 0 (transactors / no revolve). No
  missingness. Top-coded at 17,967.73 (2.6% of rows at max). Correlates weakly
  with risk (r=0.20) — revolvers skew slightly riskier, as expected, but it's not
  a strong relationship.
- **f2/f3** Cancellation calls — despite being described as "counts," both are
  effectively binary (0/1) in this data (max=1). Treat as flags, not counts. f3 is
  the stronger distress signal, tracking risk score at r=0.58.
- **f4/f21** Rewards balance/redeemed. Co-missing on the same 257,228 rows
  (not enrolled), imputed to 0 + `has_rewards` flag. Both heavily top-coded and
  extremely right-skewed (skew 3.1–3.14) — definitely log-transform. f4 vs f21
  r=0.31: having a bigger points balance doesn't strongly predict redeeming more,
  they're only loosely linked.
- **f5** Total spend. Only 1.3% missing, median-imputed. Least skewed monetary
  feature (1.39) — reasonably close to log-normal already, log1p optional.
- **f6–f10** Category spend. 23.1% co-missing (115,698 rows), median-imputed +
  `has_category_detail` flag. Don't sum to f5 (corr with f5 sum is only ~0.10 per
  the missing-value report) — these are a subset of total spend, not an exhaustive
  breakdown. Strongly intercorrelated with each other (real "wallet size" effect,
  confirmed above).
- **f11** Risk score, 0–0.326 range, 33% at exactly 0 (lowest risk tier). 0.5%
  missing, median-imputed. This is the single most important cost driver — track
  its interactions with f1 (revolve) and f17/f18 (exposure) carefully since
  expected credit loss ≈ risk × exposure.
- **f12** Login counts. Fairly normal-ish body with a top-coded spike at 116
  (2.9% of rows). 5% missing, median-imputed.
- **f13–f16** Benefit usage. Co-missing on 13,716 rows (no premium product),
  imputed to 0 + `has_premium_benefits` flag. f16 is oddly left-skewed
  (skew = −1.38) and bunches near its cap (64.4) — worth double-checking this
  column's units/scale before weighting it as a cost, since "most people are near
  the max" is an unusual shape for a cost driver.
- **f17/f18** Lend line exposure. 58–62% missing = no lend product, imputed to 0 +
  `has_lend_line` flag (f18 additionally ratio-imputed from f17 for the 17,190
  gap rows). r=0.957 with each other (near duplicate signal) — don't include both
  at full weight in the same cost term, that would double-count exposure.
- **f19/f20** Supplementary accounts / active charge cards. Both essentially
  small discrete counts (1–4 and 1–2). Correlate with each other (0.54) and with
  lend line (f19–f17 r=0.71, f19–f18 r=0.66) — customers with more accounts tend
  to have bigger credit lines, plausibly the same underlying "primary relationship
  size."
- **f21** See f4.
- **f22/f23** Email engagement. f23 only defined when f22 is present/opened >0;
  missing f22 (18.9%) = no engagement data, imputed 0 + `has_email_data` flag.
  f23 is very sparse (87.8% zero) — low standalone signal, fold into a composite
  engagement score with f12/f22 rather than weighting alone, per the roadmap.

## Outlier / capping decision (supersedes "blindly winsorize at 1/99%")

Per-feature `max / p75` ratio (from `eda_outputs/outlier_percentiles.csv`),
descending:

f21 (43.4×), f11 (26.2×), f4 (15.0×), f9 (10.0×), f8 (8.6×), f1 (7.4×), f6 (5.8×),
f10 (4.9×), f7 (4.9×), f18 (4.3×), f17 (4.0×), f13 (3.0×), f14 (2.9×), f12 (2.9×),
f5 (2.8×), f22 (2.5×), f20/f19 (2.0×), f15 (1.6×), f16 (1.0×).

Since the top percentiles for most of these are pinned at a hard max (confirmed
top-coding, see Finding 1), **the large max/p75 ratios are not "erroneous
outliers" to cap — they're already capped by the source system.** The real
decision is: log-transform to compress the right tail for modeling (yes, for
everything flagged `recommend_log1p` in the table above), and optionally add a
binary `_is_capped` indicator for the handful of features where hitting the
ceiling likely means "true value unknown, at least this large" (f4, f21, f1, f17,
f18, f9, f8, f6 are the strongest candidates — all have a clean, sharply-defined
max shared by >1% of rows).

## Segment discovery result

KMeans (k=4) on [revolve-to-limit ratio, log-spend, risk score], see
`eda_outputs/segment_clusters.csv` and `segment_scatter.png`:

| cluster | n | % | revolve/limit | log-spend | risk |
|---|---|---|---|---|---|
| 0 | 391,821 | 78.4% | 0.041 | 7.75 | 0.010 |
| 1 | 54,171 | 10.8% | 0.023 | 1.30 | 0.006 |
| 2 | 38,841 | 7.8% | 0.172 | 7.43 | 0.279 |
| 3 | 15,167 | 3.0% | 2.475 | 7.51 | 0.123 |

The clustering is dominated by the spend axis (a near-vertical split at
log-spend≈4.5, i.e. ~$90) rather than discovering distinct transactor/revolver/
dormant archetypes; revolve-to-limit is continuous, not multi-modal. Cluster 1
(low spend) is the closest thing to a "dormant" group; cluster 3 (revolve/limit >
2, i.e. balance exceeds nominal limit — likely over-limit or fee-inflated
balances) and cluster 2 (high risk, moderate revolve) are worth a closer look as
plausible "revolver" and "at-risk" proxies, but this shouldn't be read as the
data cleanly proving those archetypes exist — they're a business framing to
impose, not a pattern the data volunteers on its own.

## Files produced

```
eda_outputs/feature_profile.csv        per-feature stats (mean/median/std/percentiles/skew/kurtosis)
eda_outputs/correlation_matrix.csv     full 23x23 Pearson correlation
eda_outputs/outlier_percentiles.csv    p75/p99/p99.5/p99.9/max per feature
eda_outputs/segment_clusters.csv       KMeans k=4 cluster summary
eda_outputs/correlation_focus.png      heatmap, spend/revolve/risk/rewards/benefits block
eda_outputs/histograms_log1p_monetary.png   log1p histograms, 11 monetary features
eda_outputs/histograms_other.png       raw histograms, counts/flags/engagement
eda_outputs/boxplots_monetary.png      log1p box plots, revolve/spend/lend-line/rewards
eda_outputs/scatter_relationships.png  spend-vs-risk, revolve-vs-spend, rewards-vs-spend
eda_outputs/segment_scatter.png        KMeans segment scatter (spend vs revolve/limit)
scripts/eda.py                         analysis script (rerun with .venv/bin/python scripts/eda.py)
```
