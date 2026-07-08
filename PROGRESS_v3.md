# PROGRESS — v3 Direct-Dollar Profitability Model

_Author: pair session, 2026-07-06. What I changed, why, and what I found._

## 0. Starting point

- v1 formula → **0.535** public-leaderboard accuracy.
- v2 formula (v1 + a small "capping adjustment") → **0.539**.
- Goal the user set: **> 0.95**.

## 1. First thing I verified: what is actually being scored

Read `ROADMAP.md`, the challenge screenshots, the raw data, and the submission
template. Confirmed facts (these constrain everything):

- Data = **500,000 rows, `id` + `f1..f23`, NO label column.** Verified by reading
  the raw CSV header. There is no ground truth of profit anywhere on disk.
- Metric = **Accuracy = % overlap between my top-20% (ranked by my score) and
  Amex's hidden true top-20%.** Public = 70% split, Private = 30% split.
- So `0.535 / 0.539` are **real leaderboard results**, not computed locally.
- Submission = the `Predictions` sheet, `Prediction` = a continuous score.
  **Only the rank order matters** (organizer takes top 20% of my score).

### Consequence (the part that changes strategy)

This is an **unsupervised formula-reconstruction** problem, not a supervised ML
problem. There is no target to fit, so:

- You **cannot** train LightGBM/XGBoost/a neural net to the true profit — there
  is nothing to train against.
- An ML model can at best imitate our own hand formula (pseudo-labels), and an
  imitator can never be *more* accurate than the formula it copies. So ML is
  **not** a lever for higher accuracy here. (It only smooths / adds nonlinearity
  to a formula we already trust — a cosmetic step, deferred.)
- The **only** real feedback signal is the public leaderboard.

## 2. Root-cause diagnosis of the 0.54 plateau

v1/v2 pipeline: `log1p(feature)` → **z-score each component** → weighted sum.

Both steps fight the metric:

1. **`log1p` compresses the high tail.** Profitability is driven by absolute
   dollars (whales: big spend / big revolve balance). log1p squashes a $13k
   interest stream and a $1.3k one close together, so the genuinely most
   profitable customers stop standing out.
2. **Per-component z-scoring erases dollar magnitude.** After z-scoring, a $40
   lounge cost and a $13k interest revenue both have std = 1 and get comparable
   influence in the sum. That is economically upside-down — and the metric is
   defined by real profit, i.e. real dollars.

v2's `w2=2.0` "calibration" (boosting interchange so pure transactors reach a
20% top-quintile rate) is a **symptom** of this: it was hand-patching the fact
that log+zscore had demoted the wrong people. It optimizes an internal
representation target, not accuracy against the truth.

## 3. What I built — `scripts/build_score_v3.py`

**Profit = Revenue − Cost, computed directly in DOLLARS, linear, no log, no
z-score.** Each feature is mapped to its real dollar contribution using the
Premier Card economics disclosed in the R1 problem statement (screenshot):

**Revenue**
- `interest      = 0.26 · f1`  (APR × revolve balance)
- `interchange   = 0.02 · f5 + 0.01 · (f6+f8+f9+f10)`  (base + travel/dining 5x bump)
- `fee           = 625 · f20 + 150 · (f19−1)`  (charge-card + supplementary fees)
- `breakage      = 0.015 · 0.15 · max(f4−f21, 0)`  (unredeemed points that never redeem)

**Cost**
- `reward_cost   = 0.015 · f21`  (redeemed points = real cash out)
- `benefit_cost  = 40·f13 + f14 + 20·f15 + f16`  (lounge, airline/cab/entertainment credits)
- `credit_loss   = f11 · (f1 + f17)`  (risk rate × money at risk)

**Excluded on purpose:** `f2`/`f3` (cancellation calls). They are churn *signals*,
not current-period dollars, and `f11` already proxies the risk. Kept as a
documented A/B lever, not baked in.

## 4. Results (internal sanity checks — NOT accuracy)

- v3's top-20% is a **big, deliberate reordering** vs v2: only **59%** of v2's
  top-20% survive (Jaccard 0.42). Good — if it were nearly identical there'd be
  no point spending a submission on it.
- Top-20% profile is economically clean:
  | signal | top20 | rest | reading |
  |---|---|---|---|
  | interest $ | 2098 | 277 | top earn 7.6× more interest |
  | risk f11 | 0.018 | 0.038 | top are **less** risky ✅ |
  | cancel calls f2 | 0.064 | 0.201 | top are more loyal ✅ |
  | Profit $ | 3013 | 269 | 11× more profitable |
- Stability: Jaccard of top-20% across two independent 70% subsamples = **0.9987**
  → the ranking is driven by signal, not noise.

**I cannot report an accuracy number — there are no labels. Only the leaderboard
can tell us if 0.42-reordering moved us up or down.** That is the next step and
it belongs to you (see `ACTION_PLAN.md`).

## 5. Honest expectation setting on the 0.95 target

- Random guessing ≈ 0.20. You are at 0.54. v3 is a structural bet at real
  headroom above that.
- **0.95 is not guaranteed reachable.** The problem statement names **Tenure**
  as a profit driver, but tenure is *not* one of the 23 features. Missing
  drivers cap achievable accuracy. Honest range for a good reconstruction of
  this kind of formula is ~0.7–0.9; treat 0.95 as a stretch goal.
- The path to the top is **leaderboard-driven iteration on economically
  defensible weights**, not ML and not arbitrary tweaking.

## 6. Files produced this session

- `scripts/build_score_v3.py`
- `profitability_scores_v3.csv`
- `submission_filled_v3.xlsx`  ← upload candidate
- `formula_outputs/v3_component_dollars.csv`, `formula_outputs/v3_vs_v2_overlap.txt`
- `ACTION_PLAN.md`  ← your to-do list
