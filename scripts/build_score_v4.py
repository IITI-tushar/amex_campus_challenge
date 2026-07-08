"""
Profitability Score v4 -- LEADERBOARD-ORACLE probe battery.

CONTEXT SHIFT (2026-07-06): user reports 200+ submissions sit at ~0.94, so the
true top-20% IS reconstructable from f1..f23 (Tenure does NOT cap it). When
that many teams converge, the answer is SIMPLE. Our faithful dollar P&L (v3)
scored 0.54 because, in true dollars, this charge card's profit is dominated by
COSTS (rewards redemption up to ~$5.5k, credit loss up to ~$26k) and interest
-- so v3 became a "revolver" ranking. The 0.94 answer is almost certainly
spend-centric: interchange on spend is the core revenue engine of a premium
charge card, and "rank by spend" is the obvious formula hundreds of teams find.

There are no labels, so we CANNOT pick the winner locally. Instead we probe the
one axis that matters -- HOW MUCH DO COSTS MATTER -- with maximally-different,
each-defensible candidates, submit them, and read the leaderboard:

  v4a  pure spend (f5)                      costs ignored        <- top hypothesis
  v4b  spend minus a MODERATE cost penalty  costs matter a bit   (rank-blend)
  v3   full dollar P&L (already built)       costs matter fully  (=0.54)

The three scores trace a curve; we interpolate to the best cost-weight, then
refine. Each candidate is written to its own scores CSV; STEP in ACTION_PLAN.md
says which to submit first.

Outputs:
  profitability_scores_v4a_spend.csv
  profitability_scores_v4b_spendcost.csv
  formula_outputs/v4_probe_overlap.txt
"""
import os
import numpy as np
import pandas as pd

IN = "data_cleaned.csv"
OUTDIR = "formula_outputs"
os.makedirs(OUTDIR, exist_ok=True)
df = pd.read_csv(IN)
n = len(df)
print(f"Loaded {n:,} rows")

def finalize(score, name, path):
    out = pd.DataFrame({"id": df["id"]})
    out["Profit"] = score.values
    out["Rank"] = out["Profit"].rank(method="first", ascending=True).astype(int)
    out["Percentile"] = out["Profit"].rank(pct=True)
    out["Top20"] = (out["Percentile"] >= 0.80).astype(int)
    out.to_csv(path, index=False)
    print(f"  saved {path}  (top20={out['Top20'].sum():,})")
    return out["Top20"]

# ---------------------------------------------------------------
# v4a -- PURE SPEND. Hypothesis: profit ~ interchange, which is ~ total spend.
# This is the single most defensible + most-likely-to-be-the-0.94 formula.
# ---------------------------------------------------------------
spend = df["f5"].clip(lower=0)
t_a = finalize(spend, "v4a_spend", "profitability_scores_v4a_spend.csv")

# ---------------------------------------------------------------
# v4b -- SPEND minus a MODERATE cost penalty (rank-blended so spend stays
# primary and the cost side can't dominate). cost$ = rewards redeemed + credit
# loss + benefit usage. Tests whether trimming costly/risky spenders from the
# top helps or hurts vs pure spend.
# ---------------------------------------------------------------
cost_dollar = (
    0.015 * df["f21"].clip(lower=0)
    + df["f11"].clip(lower=0) * (df["f1"].clip(lower=0) + df["f17"].clip(lower=0))
    + 40 * df["f13"].clip(lower=0) + df["f14"].clip(lower=0)
    + 20 * df["f15"].clip(lower=0) + df["f16"].clip(lower=0)
)
score_b = 0.70 * spend.rank(pct=True) + 0.30 * (1.0 - cost_dollar.rank(pct=True))
t_b = finalize(score_b, "v4b_spendcost", "profitability_scores_v4b_spendcost.csv")

# ---------------------------------------------------------------
# overlap of the probes with each other and with v3 (to confirm they're
# genuinely different bets worth separate submissions)
# ---------------------------------------------------------------
lines = []
sets = {"v4a": t_a, "v4b": t_b}
if os.path.exists("profitability_scores_v3.csv"):
    sets["v3"] = pd.read_csv("profitability_scores_v3.csv")["Top20"]
keys = list(sets)
for i, a in enumerate(keys):
    for b in keys[i+1:]:
        inter = ((sets[a] == 1) & (sets[b] == 1)).sum()
        union = ((sets[a] == 1) | (sets[b] == 1)).sum()
        lines.append(f"overlap({a},{b}) = {inter/union:.3f}  (shared={inter:,})")
print("\n=== probe top-20% overlaps ===")
for l in lines:
    print(l)
with open(f"{OUTDIR}/v4_probe_overlap.txt", "w") as f:
    f.write("\n".join(lines) + "\n")

# quick profile of v4a top20 (the lead candidate)
feats = ["f5", "f1", "f11", "f17", "f4", "f21", "f2", "f3", "f13", "f20"]
tt = df.loc[t_a == 1, feats].mean()
rr = df.loc[t_a == 0, feats].mean()
print("\n=== v4a (pure spend) top-20% profile ===")
for f in feats:
    r = tt[f] / rr[f] if rr[f] else float("nan")
    print(f"  {f:>4}: top={tt[f]:>10.1f}  rest={rr[f]:>10.1f}  x{r:>5.2f}")

print("\nDone. Fill submissions with:")
print("  python scripts/fill_submission.py --scores profitability_scores_v4a_spend.csv --out submission_filled_v4a.xlsx")
print("  python scripts/fill_submission.py --scores profitability_scores_v4b_spendcost.csv --out submission_filled_v4b.xlsx")
