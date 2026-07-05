# Amex Campus Challenge R1 — Profitability Ranking Roadmap

## 1. What is actually being scored

- Input: 500,000 rows × 23 masked features (`f1`–`f23`), no labels.
- Output required: `Predictions` sheet — one profitability **score** per `id` (rank-based, not calibrated $ amount).
- Second sheet `Profitability Framework` requires a written justification: variables used, equation, weight derivation logic, transformations, assumptions, validation approach. **This is graded too — do not skip it.**
- Metric: overlap % between your top-20% (by score) and the organizers' hidden true top-20%, computed on a 70% public split and a 30% private split.
- Consequence: this is an **unsupervised ranking / business-formula design problem**, not a regression task with ground truth. Absolute score values don't matter — only whether the right customers land in your top quintile. Get the relative weighting of revenue vs. cost drivers right.

## 2. Feature map (confirmed from actual data, not just the dictionary)

| # | Feature | Meaning | Missing | Role |
|---|---|---|---|---|
| f1 | Avg Revolve Balance (12m) | interest-bearing balance | 0% | **Revenue** (interest income) |
| f2 | Cancellation Calls (12m) | attrition signal | 0% | **Cost/risk** (churn) |
| f3 | Cancellation Calls due to Collection | distress signal | 0% | **Cost/risk** (write-off risk, stronger than f2) |
| f4 | Rewards Points Balance | unredeemed points | 51.4% missing | **Revenue** (breakage) — missing = not enrolled/no activity |
| f5 | Total Spend (12m) | interchange base | 1.3% missing | **Revenue** (interchange) |
| f6 | Airline Spend | sub-category | 23.1% missing | Revenue (interchange, category rate) |
| f7 | Other Spend | sub-category | 23.1% missing | Revenue |
| f8 | Entertainment Spend | sub-category | 23.1% missing | Revenue |
| f9 | Lodging Spend | sub-category | 23.1% missing | Revenue |
| f10 | Dining Spend | sub-category | 23.1% missing | Revenue |
| f11 | Avg Risk Score (12m) | credit risk | 0.5% missing | **Cost** (expected credit loss) |
| f12 | Login Counts | engagement | 5% missing | Engagement multiplier, not direct $ |
| f13 | Lounge Access Count | benefit usage | 2.7% missing | **Cost** (issuer pays per visit) |
| f14 | Credits Used — Airlines | benefit usage | 2.7% missing | **Cost** |
| f15 | Cab Benefit Usage | benefit usage | 2.7% missing | **Cost** |
| f16 | Entertainment Credit Used | benefit usage | 2.7% missing | **Cost** |
| f17 | Total Lend Line Amount | credit exposure | 58.5% missing | Exposure base for risk cost |
| f18 | Total Consumer Lend Line | credit exposure | 61.9% missing | Exposure base for risk cost |
| f19 | # Supplementary Accounts | extra fee revenue | ~0% | **Revenue** (small, fee-based) |
| f20 | # Active Charge Cards | fee base | ~0% | **Revenue** (annual fee multiplier) |
| f21 | Rewards Redeemed (12m) | realized rewards cost | 51.4% missing | **Cost** (redeemed = real $ cost to issuer; correlates 1:1 missing with f4) |
| f22 | Emails Opened (6m) | engagement | 18.9% missing | Engagement multiplier |
| f23 | Emails Clicked (6m) | engagement | 87.8% missing | Engagement multiplier (very sparse, low weight) |

Key finding from EDA already run: `f4` and `f21` are missing on the **exact same** 257,228 rows (rewards non-participants) — treat missing as a distinct "not enrolled" category, not something to impute with mean. Same logic likely applies to `f17`/`f18` (no revolving/lend product) and `f6`–`f10` (spend category not used).

## 3. The profitability formula (v0 — hand-built, no ML)

```
Profit_i = Revenue_i − Cost_i
```

**Revenue_i** (issuer earns money):
```
Revenue = w1·(f1 × assumed_APR)                      # interest income on revolve
        + w2·(f5 × assumed_interchange_rate)          # base interchange
        + w3·(f19 + f20) × annual_fee_share           # supplementary/fee revenue
        + w4·(f4 − f21) × cost_per_point               # unredeemed points = breakage = revenue
```

**Cost_i** (issuer pays out / risk):
```
Cost = w5·(f21 × cost_per_point)                       # realized rewards cost
     + w6·(f13 × cost_per_lounge_visit)                # lounge cost
     + w7·(f14 + f15 + f16)                             # direct benefit $ cost (already in $)
     + w8·(f11 × f17_or_f18)                             # expected credit loss ≈ risk score × exposure
     + w9·(f2 + 2×f3)                                    # attrition/collections penalty (f3 weighted higher — collections implies real distress)
```

Net:
```
Profit_i = Revenue_i − Cost_i
Score_i  = rank(Profit_i)   → top 20% by Score_i is the submission
```

Because this is rank-based, **you don't need to nail exact dollar constants** (APR, interchange rate, cost-per-point) — you need the *relative* weighting between revenue drivers and cost drivers to be directionally and proportionally sane. Use published/plausible benchmarks as starting points:
- APR ≈ 24–29% on revolve
- Interchange ≈ 1.5–3% of spend (premium travel cards often near the higher end)
- Cost per rewards point ≈ 1–2¢
- Lounge visit cost to issuer ≈ $30–50/visit
- Credit loss ≈ risk_score × exposure (f11 is already a probability-like 0–0.33 scale — use directly as a loss rate)

## 4. Handling missingness (do this before any weighting)

1. **Missing ≠ zero blindly.** For f4/f21/f17/f18: missing likely means "product not used" (no rewards enrollment, no lend line). Create indicator flags (`has_rewards`, `has_lend_line`) AND impute the value as 0 only after flagging — a customer with no lend line has zero credit-risk exposure from that product, which is a legitimate 0, not a NaN to drop.
2. For f5 (spend, only 1.3% missing) and f6–f10 (23% missing together — likely spend below a reporting threshold or category unused): impute 0 for category spends, but check f5 vs sum(f6:f10) consistency first — if they should sum close to f5, missing category spend really does mean "$0 in that category," not missing data.
3. For f11 (risk score, 0.5% missing) and f12 (logins, 5%): impute with median — these are almost fully populated, low risk from imputation.
4. For f23 (emails clicked, 87.8% missing): too sparse to carry real signal on its own; fold into a low-weight engagement composite with f12/f22 rather than using alone.

## 5. Execution plan

**Step 1 — EDA & missingness audit** (done: distributions, correlation with f5, missingness co-occurrence confirmed above). Extend to: outlier capping (winsorize at 1st/99th percentile per feature — max values are 5–10x the 75th percentile on several features, e.g. f1, f5, f21), and per-feature histograms to check skew (log-transform highly skewed $ features like f1, f5, f17 before using in a linear formula).

**Step 2 — Build v0 heuristic score.** Implement the formula in Section 3 in a script. Use z-scored or log-transformed inputs so no single feature dominates purely due to scale (f17 is in the tens of thousands, f11 is 0–0.3 — without normalization f17 will swamp everything).

**Step 3 — Sanity-check the ranking.** Pull the top 20% by Score_i and eyeball: do they have high spend, moderate-to-low revolve-relative-to-limit, low f2/f3, decent (low) risk score? Do they look like real profitable premium cardmembers, not just "people who use the most benefits"? If your top 20% is dominated by heavy benefit-redeemers with low spend, your cost weights are too low relative to revenue weights — rebalance.

**Step 4 — Segment check.** Cluster on (f1 relative to f17, f5, f11) into rough segments: transactors (high spend, low revolve — profit via interchange), revolvers (high f1 — profit via interest), dormant/at-risk (low spend, high f2/f3 — likely unprofitable). Confirm the formula ranks each segment sensibly rather than only rewarding one archetype.

**Step 5 — Generate submission v0.** Fill `Predictions` sheet (`id`, `Prediction` = Score_i, any monotonic scale is fine since only rank matters). Fill out `Profitability Framework` sheet with the equation, variable roles, weight rationale, transformations, and assumptions from this document — this satisfies the written grading component immediately.

**Step 6 (optional refinement, after v0 is submitted) — ML-assisted smoothing.**
- Treat your v0 heuristic score as a pseudo-label.
- Train a LightGBM/XGBoost regressor (or ranker, e.g. `rank:pairwise`) on raw + engineered features to predict the heuristic score.
- Purpose: pick up nonlinear interactions the manual formula misses (e.g. diminishing returns on spend, interaction between risk score and exposure) — NOT to replace the economic reasoning.
- Blend: final_score = 0.5 × heuristic_rank + 0.5 × model_rank (rank-average, not raw value average, since scales differ).
- Validate by checking top-20% overlap between v0 and v1 on your own 70/30 split — large swings mean the model is diverging from sound economics; investigate before trusting it.

**Step 7 — Iterate weights using the public leaderboard.** Once the public (70%) leaderboard score comes back, treat it as a signal for whether revenue vs. cost weighting needs adjustment — but keep every change explainable in the framework writeup. Don't chase leaderboard score with arbitrary weight tweaks that break the economic story; judges see both the score and the narrative.

## 6. Deliverables checklist

- [ ] `Predictions` sheet fully populated for all 500,000 ids (no NaNs — a blank prediction likely scores as worst-case).
- [ ] `Profitability Framework` sheet: equation, variable roles (revenue/cost/risk/engagement), weight derivation logic, transformations used, assumptions (APR, interchange rate, cost-per-point, lounge cost), validation approach (segment sanity checks, internal 70/30 holdout).
- [ ] Internal validation: since you don't have true labels, do a stability check — score on the full data, then on random subsamples, and confirm top-20% membership is stable (not driven by noise/outliers).
- [ ] Feature importance / weight table included in the writeup as a differentiator.

## 7. Common pitfalls to avoid

- Treating this as a supervised regression problem — there is no ground truth "profit" column to fit against. Don't manufacture a fake target and overfit to it with ML alone; the economics have to come first.
- Ignoring missingness structure — imputing f4/f21/f17/f18 with column means will fabricate revenue/exposure for customers who don't have those products at all.
- Letting large-scale raw features (f17, f1, f5) dominate the score purely due to units — normalize/log-transform before combining.
- Submitting a score with unhandled NaNs in the `Predictions` column.
- Spending all effort on the model and none on the `Profitability Framework` writeup — it's explicitly a graded section.
