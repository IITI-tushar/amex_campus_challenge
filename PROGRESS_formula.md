# Amex Campus Challenge R1 — Formula Creation Progress

**Date Started:** 2026-07-05  
**Date Completed:** 2026-07-05  
**Phase:** Profitability Formula v1 (modular Revenue − Cost + Engagement)  
**Status:** ✅ Complete — sanity-checked, tuned, ready for submission prep

Builds directly on `FEATURE_REPORT.md` (EDA) and `DERIVED_FEATURES.md` (ratio
ideas). Supersedes the single-equation v0 sketch in `ROADMAP.md` § 3 with a
modular, component-wise design per the review of that sketch.

---

## ✅ What changed vs. the original v0 sketch, and why

The original `ROADMAP.md` formula was one flat equation with raw features
multiplied by dollar constants. Three problems, all found during EDA:

| Problem in v0 | EDA evidence | Fix in v1 |
|---|---|---|
| Raw-scale features summed directly — f4 (~1e5) would swamp f11 (~0.3) | `FEATURE_REPORT.md` outlier section | Every component z-scored independently *before* the cross-component weighted sum |
| f17 **and** f18 both used as exposure | r = 0.957 between them (`correlation_matrix.csv`) | Credit loss uses **f17 only** |
| f11 (risk) and f3 (collection calls) both used as independent, equally-weighted costs | r = 0.58 between them (`correlation_focus.png`) | Credit loss uses f11 × exposure only; attrition keeps f2/f3 at modest, unequal weights (60 vs 25) so the same distress isn't counted twice |
| f6–f10 assumed to be sub-splits of f5 | corr(f5, sum(f6:f10)) ≈ 0.10, confirmed non-additive | Interchange treats f5 as the dominant term (0.40 weight) and f6–f10 as *additional* signal (0.10–0.15 each), not a partition |
| No plan for top-coded ("capped") values | 15/23 features top-coded, 1–9% of rows at exact max | All heavily-skewed monetary/count features log1p-transformed before z-scoring, which compresses (but doesn't hide) the capped tail |
| Benefit usage treated as pure cost | f16 vs f2 r = −0.51 (engaged benefit users churn less) | Benefit cost kept in the formula (it's real cash) but capped at a cross-component weight of 0.8 (< 1.0) rather than full strength |

---

## 1. The Equation

```
Profit = Revenue − Cost + Engagement Bonus

Revenue = w1·norm(interest)   + w2·norm(interchange)
        + w3·norm(fee)        + w4·norm(breakage)

Cost    = w5·norm(reward_cost)  + w6·norm(benefit_cost)
        + w7·norm(credit_loss)  + w8·norm(attrition)

Engagement Bonus = engagement_weight · norm(engagement_raw)

Score = rank(Profit)   →  top 20% by Score = submission
```

### Revenue components (raw, before normalization)

| Component | Formula | Rationale |
|---|---|---|
| Interest | `0.26 × log1p(f1)` | Revolve balance × assumed APR. log1p because f1 skew=2.23. |
| Interchange | `0.02 × (0.40·log1p(f5) + 0.15·log1p(f6) + 0.10·log1p(f7) + 0.10·log1p(f8) + 0.10·log1p(f9) + 0.15·log1p(f10))` | f5 dominant (total spend); f6–f10 additive extra signal, not a partition (confirmed non-additive in EDA) |
| Fee | `625·f20 + 75·max(f19−1, 0)` | Annual fee per active charge card + per extra supplementary account |
| Breakage | `0.015 × max(f4 − f21, 0)` | Unredeemed points = revenue to issuer (never paid out) |

### Cost components

| Component | Formula | Rationale |
|---|---|---|
| Reward cost | `0.015 × f21` | Realized redemption = real cash cost |
| Benefit cost | `40·f13 + f14 + f15 + f16` | Lounge visits at $40 each + direct-$ benefit usage (already in dollars) |
| Credit loss | `f11 × log1p(f17)` | Risk × exposure; f18 dropped (r=0.957 with f17, redundant) |
| Attrition | `25·f2 + 60·f3` | f3 (collections) weighted higher than f2 (plain cancellation) as a stronger distress signal, but both modest since f11 already absorbs most of this signal (r=0.58 with f3) |

### Engagement bonus

```
engagement_raw = log1p(f12) + log1p(f22) + 2·log1p(f23)
Engagement = 0.05 × norm(engagement_raw)
```

Small and additive-only — per EDA, benefit users already churn less, so
engagement is a tie-breaker, not a primary driver.

### Why normalize *before* combining, not after

Z-scoring is scale-invariant: `zscore(k·x) == zscore(x)` for any constant
`k`. That means the dollar constants above (APR 26%, interchange 2%, $625
fee, 1.5¢/point, $40/lounge visit) **do not change the final ranking** once
each component is independently z-scored — they wash out. They are kept
because:
1. They make the `Profitability Framework` writeup defensible with
   real-world benchmarks (graders will ask "why these numbers").
2. They **do** matter for the *relative* weighting **inside** a composite
   before that composite's own z-score is taken — e.g. interchange's
   0.40/0.15/0.10/0.10/0.10/0.15 split, or attrition's 25-vs-60 split. Those
   internal ratios shape which sub-signal dominates a composite.
3. What actually moves the final rank: (a) log1p vs. raw choice per
   feature, (b) those internal composite ratios, and (c) the cross-component
   weights `w1`–`w8` below — these are the real tuning knobs.

---

## 2. Cross-component weights (the tuning knobs)

| Weight | Value | Rationale |
|---|---|---|
| `w1` interest | 1.0 | Baseline reference weight |
| `w2` interchange | **2.0** | Tuned up from 1.0 — see Calibration Finding below |
| `w3` fee | 0.6 | Real revenue but structurally low-variance (f19/f20 are near-constant small counts) — low rank-discriminating power on its own |
| `w4` breakage | 0.5 | Derived from f4/f21, only 48.6% of the book is rewards-enrolled — kept as a smaller, more speculative signal |
| `w5` reward_cost | 0.5 | Same reasoning as breakage (same f4/f21 pair) |
| `w6` benefit_cost | 0.8 | Real cash cost, but capped below 1.0 since usage correlates with *lower* churn (r=−0.51) — a full-strength penalty would over-punish retained, engaged customers |
| `w7` credit_loss | 1.2 | Upweighted — `FEATURE_REPORT.md` identifies risk score as "the single most important cost driver" |
| `w8` attrition | 0.8 | Moderate — most of the signal is already in credit_loss via the f11–f3 correlation |
| `engagement_weight` | 0.05 | Deliberately tiny; tie-breaker only |

---

## 3. Calibration finding: interchange was originally underweighted

**This is the most important result of the sanity-check pass** — exactly
the kind of "does this make business sense?" check the roadmap calls for
before submission.

### The problem (found at w2 = 1.0)

Business-rule segment check (not unsupervised — EDA showed KMeans doesn't
find natural clusters, see `FEATURE_REPORT.md` Finding 7):

| Segment | Definition | n | Top20% rate (w2=1.0) |
|---|---|---|---|
| dormant | `f5 < p20` and `f12 < p20` | 15,997 | 9.26% |
| **transactor** | `f1 == 0` and `f5 > median` | 130,311 | **9.28%** |
| revolver | `f1 > 0` and `f1/f17 > 0.3` | 43,478 | 30.91% |
| other | (catch-all) | 310,214 | 23.53% |

Pure transactors (zero revolve, above-median spend) landed at the **same**
top-20% rate as dormant, near-zero-value customers — clearly wrong. Digging
in: within the transactor segment, top-spend-quintile transactors (i.e. the
*highest* spenders who carry zero revolve) only reached a **12.5%** top-20%
rate — below the 20% population average, despite maxing out on spend.

### Root cause

`log1p` compresses f5's dynamic range harder than f1's zero-inflated
distribution compresses interest's z-score spread: 53% of the book sits at
exactly f1=0 (vs. only 6.5% at f5=0), so a high revolver's log1p(f1) z-score
stands out sharply against that dense zero-mass, while a high spender's
log1p(f5) z-score has to stand out against an already-elevated, more
continuous baseline. At equal cross-component weight (w1 = w2 = 1.0),
interest revenue structurally has more "reach" into the top of the
distribution than interchange revenue does — even though real-world
interchange (2% of $13k spend) can be economically comparable to interest
income for many customers.

### Sensitivity test

Ran the same pipeline at `w2 ∈ {1.0, 1.5, 2.0, 2.5}`, tracking (a) top-20%
share that is revolver, and (b) top-20% rate for the highest-spend-quintile
transactor cohort:

| w2 | Top20% revolver-share | Hi-spend-transactor Top20% rate |
|---|---|---|
| 1.0 | 82.5% | 12.5% |
| 1.5 | 79.1% | 16.7% |
| **2.0** | **75.6%** | **20.7%** |
| 2.5 | 72.1% | 24.3% |

**Chose w2 = 2.0** — the smallest bump that brings the top-spending
transactor cohort back to parity with the 20% population baseline, without
erasing revolvers' legitimate edge (they earn on two revenue streams,
interest + interchange, vs. one). This is a defensible, EDA-traceable
tuning decision, not an arbitrary knob turn — documented here for the
`Profitability Framework` writeup.

### After tuning (w2 = 2.0), final segment check

| Segment | n | Top20% rate |
|---|---|---|
| dormant | 15,997 | 4.58% |
| transactor | 130,311 | 14.59% |
| revolver | 43,478 | 28.96% |
| other | 310,214 | 21.81% |

Ordering now makes business sense: revolver > other > transactor > dormant,
with dormant clearly separated at the bottom (was tied with transactor
before tuning) and transactor meaningfully above dormant (was not, before
tuning).

---

## 4. Sanity checks performed

### A. Component correlation (normalized components)

`formula_outputs/component_correlation.csv`. No pathological collinearity —
strongest cross-component correlations are credit_loss↔attrition (0.31,
expected and intentional given the f11/f3 relationship) and
benefit_cost↔attrition (−0.33, consistent with the "benefits reduce churn"
EDA finding). Revenue-side components are all weakly correlated with each
other (≤0.14), meaning they're each contributing distinct signal, not
redundant restatements of the same thing.

### B. Top-20% vs. rest — raw feature profile

`formula_outputs/top20_vs_rest_profile.csv`. Top-20% customers, vs. the
rest, on **raw, un-normalized** business features (checking the score
against ground truth intuition, not just its own inputs):

| Feature | Top20 mean | Rest mean | Read |
|---|---|---|---|
| f1 (revolve) | 5,367 | 1,742 | Top20 revolves 3.1× more — expected, interest revenue |
| f5 (spend) | 5,197 | 3,011 | Top20 spends 1.7× more |
| f11 (risk) | 0.021 | 0.037 | Top20 is **lower** risk (0.57×) |
| f2 (churn) | 0.032 | 0.209 | Top20 churns far less (0.15×) |
| f3 (collections) | 0.029 | 0.129 | Top20 has far fewer collection calls (0.22×) |
| f21 (redeemed $) | 27,044 | 31,312 | Top20 costs less in realized rewards (0.86×) |
| f13 (lounge) | 0.422 | 0.479 | Top20 uses slightly less lounge access |
| f14 (airline credit) | 29.9 | 44.9 | Top20 uses less airline credit (0.67×) |

This is the direct answer to the roadmap's "does this make business sense?"
question: **yes** — top-ranked customers spend more, revolve more (both
revenue), while churning less, defaulting less, and costing less in
realized benefits/rewards. No red flag of "dominated by heavy
benefit-redeemers with low spend."

### C. Top-1000 / bottom-1000 spot check

| Cohort | mean f1 | mean f5 | mean f11 (risk) | mean f2 | mean f3 | f1==0 share |
|---|---|---|---|---|---|---|
| Top 1000 | 9,685 | 8,512 | 0.0065 | 0.002 | 0.000 | 12.1% |
| Bottom 1000 | 2,765 | 1,588 | **0.2233** | 0.208 | 0.341 | — |

Bottom 1000 is instructive: they *do* revolve (mean f1=2,765, not zero) but
at extreme risk (0.22 vs. population mean 0.034 — a 6.5× multiple) with very
high churn/collections signals. This is exactly the "revolving out of
financial distress, not profitable engagement" pattern the formula should
punish — and does.

### D. Stability check

Two independent random 70% subsamples, profit recomputed independently on
each, Top-20% membership compared on the overlapping rows
(`formula_outputs/stability_check.txt`):

```
Rows common to both subsamples: 244,636
Jaccard similarity of Top20% membership: 0.9993
```

Top-20% membership is essentially deterministic under resampling — the
ranking is driven by stable signal, not noise sensitive to which rows
happen to be present.

---

## 5. Files produced

```
scripts/build_score_v1.py                  formula implementation (rerun: .venv/bin/python scripts/build_score_v1.py)
profitability_scores_v1.csv                500,000 rows: id + all raw/normalized components + Revenue/Cost/Engagement/Profit/Rank/Percentile/Top20
formula_outputs/component_correlation.csv  9x9 correlation of normalized components
formula_outputs/top20_vs_rest_profile.csv  raw feature means, top20% vs rest
formula_outputs/segment_crosstab.csv       business-rule segment x Top20% membership
formula_outputs/stability_check.txt        subsample Jaccard stability result
```

---

## 6. Open items / recommended next tuning passes

- **Interchange weight (w2=2.0)** was tuned using a single sensitivity
  sweep; once the public leaderboard score is available, re-check whether
  transactor representation in the top-20% still looks right, per
  `ROADMAP.md` § 5 Step 7 ("iterate weights using the public leaderboard,
  keep every change explainable").
- **f16 (Entertainment Credit Used)** has an unusual left-skewed shape
  (most values bunch near its cap) — flagged in `FEATURE_REPORT.md` but not
  specially handled here beyond log-free inclusion in benefit_cost; worth a
  second look if benefit_cost turns out to behave oddly in later iterations.
- **`_is_capped` flags** (from `DERIVED_FEATURES.md`) were not added to the
  v1 formula — the log1p transform handles compression but doesn't
  distinguish "hit the ceiling, true value unknown" from "genuinely at that
  value." Could be added as a small penalty/bonus adjustment in v2 if the
  business sanity checks reveal capped-value rows behaving oddly.
- **fee weight (w3=0.6)** and **breakage/reward_cost weights (0.5 each)**
  were set by qualitative reasoning (structural low variance / partial
  population coverage), not a sensitivity sweep like w2 got — lower
  priority to re-check first, but worth sweeping if leaderboard feedback
  suggests fee/reward economics are off.

---

## 7. Readiness checklist

- ✅ Modular formula implemented (8 components, not one flat equation)
- ✅ Every component normalized independently before combining (no scale
  domination)
- ✅ EDA findings directly wired into design choices (f17 vs f18, f11 vs
  f3, f5 vs f6–f10, log1p transforms)
- ✅ Cross-component weights documented with rationale
- ✅ Calibration issue found (transactor underrepresentation) and fixed via
  sensitivity sweep, not guesswork
- ✅ Business sanity check passed (top-20% profile, top-1000/bottom-1000
  spot check, segment ordering)
- ✅ Stability check passed (Jaccard 0.9993 across subsamples)
- ✅ No NaNs in `profitability_scores_v1.csv` (all 500,000 ids scored)
- ⏳ `Predictions` sheet population — *next*
- ⏳ `Profitability Framework` writeup sheet — *next* (this document is the
  source material for it)

---

**Last Updated:** 2026-07-05 15:00 UTC  
**Next Phase:** Submission v1 — populate `Predictions` + `Profitability Framework` sheets in the submission template

---

## 8. v2 addendum

After v1 scored **0.535357** on the public leaderboard (overlap % with the
organizers' hidden top-20% — see `ROADMAP.md` § 1), two isolated, documented
changes were tried in `scripts/build_score_v2.py`:

1. **Tried and rejected:** z-score → percentile-rank normalization for the
   cross-component combine. Looked more aligned with a rank-based metric in
   theory, but broke the segment sanity check — revolver share of the
   top-20% collapsed from 75.6% to ~9% and the validated
   revolver > other > transactor > dormant ordering was lost. Root cause:
   several features are heavily zero-inflated (e.g. 58.5% of rows have zero
   `f17` exposure), so a pure percentile rank stretches the nonzero minority
   across nearly the whole percentile range, giving it outsized influence
   regardless of the underlying economics. Reverted to z-scoring.
2. **Kept:** a small `cap_adjustment` component using `_is_capped` flags
   (open item from § 6 / `DERIVED_FEATURES.md`) on 8 top-coded features —
   revenue-side caps (f1, f4, f6, f8, f9) give a small bonus (true value
   understated), cost/exposure-side caps (f17, f18, f21) give a small
   penalty. Weight 0.2, same tier as engagement (0.05) — a tie-breaker, not
   a primary driver.

Adding `cap_adjustment` shifted the w2 (interchange) sensitivity sweep
slightly: the closest-to-20%-baseline value moved from 2.0 (v1) to 1.5 (v2).
Re-ran all four v1 sanity checks against v2:

| Check | v1 | v2 |
|---|---|---|
| Segment ordering | revolver(28.96%) > other(21.81%) > transactor(14.59%) > dormant(4.58%) | revolver(30.49%) > other(22.46%) > transactor(12.27%) > dormant(6.83%) — same shape, preserved |
| Stability (Jaccard, 70% subsamples) | 0.9993 | 0.9985 |
| v1-vs-v2 Top20% agreement | — | Jaccard 0.8606 (86% of the top-20% set is unchanged) |

v2 is a small, explainable delta from v1 — not a wild swing — so if the
leaderboard score moves after resubmission, the two changes above (w2
1.5 vs 2.0, and cap_adjustment) are the full list of suspects.

**Outputs:** `profitability_scores_v2.csv`, `submission_filled_v2.xlsx`,
`formula_outputs/v2_*`.

**Next:** submit v2, compare the leaderboard score to 0.535357, and treat
the direction of the change as feedback — e.g. if the score drops, revert
`cap_adjustment` weight to 0 and re-test w2=1.5 alone (or w2=2.0 alone) to
isolate which of the two changes helped or hurt.
