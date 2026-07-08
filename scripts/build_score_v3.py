"""
Profitability Score v3 -- DIRECT DOLLAR model (the big structural change).

WHY v3 EXISTS (root-cause of v1/v2 plateau at ~0.535-0.539 accuracy)
-------------------------------------------------------------------
v1/v2 did:  log1p(feature) -> z-score EACH component -> weighted sum.
That pipeline is the problem for THIS metric. The evaluation only cares
about who lands in the top 20% by *estimated profitability*, and real
profitability is dominated by ABSOLUTE DOLLARS (the whales: big spend, big
revolve balance, big lend exposure). Two steps in v1/v2 actively erase that:

  (a) log1p compresses the high tail -- a $13k interest stream and a $1.3k
      interest stream get squashed close together, so the most profitable
      customers stop looking special.
  (b) z-scoring EACH component to unit variance before summing throws away
      the fact that one component is worth thousands of dollars and another
      is worth tens. After z-scoring, a $40 lounge cost and a $13k interest
      revenue both have std=1 and get comparable influence. That is
      economically upside-down.

The organizer's "true profit" is Revenue - Cost in DOLLARS. So v3 computes
exactly that: each feature is mapped to its real dollar contribution using
the disclosed Premier Card economics (problem statement: $500-750 annual
fee, 5x/1x points at 1-2c, lounge/credit dollar amounts, risk x exposure),
summed linearly, and ranked. NO log, NO per-component z-score. Only rank
order matters to the metric, so this monotonic-faithful dollar sum is the
most defensible reconstruction of the hidden target.

This is a HYPOTHESIS to be confirmed on the public leaderboard, not proven
locally -- there are no labels in the data (see ACTION_PLAN.md). The script
prints the top-20% overlap between v3 and v2 so you can see how big a
reordering this is before you spend a submission on it.

Outputs:
  profitability_scores_v3.csv   -- id, every dollar component, Revenue, Cost,
                                   Profit, Rank, Percentile, Top20
  formula_outputs/v3_component_dollars.csv   -- mean $ per component (top20 vs rest)
  formula_outputs/v3_vs_v2_overlap.txt
"""

import os
import numpy as np
import pandas as pd

IN = "data_cleaned.csv"
OUTDIR = "formula_outputs"
OUT_SCORES = "profitability_scores_v3.csv"
os.makedirs(OUTDIR, exist_ok=True)

df = pd.read_csv(IN)
n = len(df)
print(f"Loaded {n:,} rows")

# ---------------------------------------------------------------
# Disclosed Premier Card economics (from the R1 problem statement screenshot,
# NOT guessed). These now carry REAL weight because we are NOT z-scoring --
# the relative dollar magnitudes between components are the whole point.
# ---------------------------------------------------------------
APR                = 0.26     # interest rate on revolving balance
INTERCHANGE_RATE   = 0.020    # issuer interchange on total spend
TRAVEL_INTERCHANGE = 0.010    # small extra bps on travel/dining (5x categories)
POINT_VALUE        = 0.015    # $ per rewards point (~1.5c, midpoint of 1-2c)
BREAKAGE_FRACTION  = 0.15     # fraction of unredeemed points that never redeem (revenue)
CHARGE_CARD_FEE    = 625      # annual fee per active charge card ($500-750 -> mid)
SUPP_ACCOUNT_FEE   = 150      # incremental fee per supplementary account beyond first
LOUNGE_COST        = 40       # issuer cost per lounge visit
CAB_COST_PER_MONTH = 20       # issuer cost per month of cab benefit used

# =================================================================
# REVENUE (issuer earns) -- all in dollars, linear
# =================================================================
interest = APR * df["f1"]                                    # interest on revolve balance

# base interchange on all spend + a little extra on the 5x travel/dining spend
travel_spend = df[["f6", "f8", "f9", "f10"]].clip(lower=0).sum(axis=1)  # airline/ent/lodging/dining
interchange = INTERCHANGE_RATE * df["f5"].clip(lower=0) + TRAVEL_INTERCHANGE * travel_spend

fee = CHARGE_CARD_FEE * df["f20"] + SUPP_ACCOUNT_FEE * (df["f19"] - 1).clip(lower=0)

# unredeemed points that break (never redeemed) = revenue
breakage = POINT_VALUE * BREAKAGE_FRACTION * (df["f4"] - df["f21"]).clip(lower=0)

revenue = interest + interchange + fee + breakage

# =================================================================
# COST (issuer pays / loses) -- all in dollars, linear
# =================================================================
reward_cost = POINT_VALUE * df["f21"].clip(lower=0)         # redeemed points = real cash out

# benefit credits: f14 and f16 are already dollar amounts; f13 lounge count x $40;
# f15 cab = months used x $20/mo
benefit_cost = (
    LOUNGE_COST * df["f13"].clip(lower=0)
    + df["f14"].clip(lower=0)
    + CAB_COST_PER_MONTH * df["f15"].clip(lower=0)
    + df["f16"].clip(lower=0)
)

# expected credit loss = risk rate (f11, 0-0.33) x exposure. Exposure is the
# money actually at risk: revolving balance PLUS committed lend line. This is
# the single largest cost lever for risky, high-balance customers.
credit_loss = df["f11"].clip(lower=0) * (df["f1"].clip(lower=0) + df["f17"].clip(lower=0))

cost = reward_cost + benefit_cost + credit_loss

# =================================================================
# PROFIT = Revenue - Cost   (dollars, linear).  Rank -> top 20% = submission.
# NOTE: attrition signals (f2, f3) are deliberately EXCLUDED from the core
# dollar profit -- they are churn *signals*, not current-period dollars, and
# f11 already captures the risk they proxy. Kept as a documented lever to
# A/B on the leaderboard (see ACTION_PLAN.md), not baked in blindly.
# =================================================================
profit = revenue - cost

out = pd.DataFrame({"id": df["id"]})
out["interest"] = interest
out["interchange"] = interchange
out["fee"] = fee
out["breakage"] = breakage
out["reward_cost"] = reward_cost
out["benefit_cost"] = benefit_cost
out["credit_loss"] = credit_loss
out["Revenue"] = revenue
out["Cost"] = cost
out["Profit"] = profit
out["Rank"] = out["Profit"].rank(method="first", ascending=True).astype(int)
out["Percentile"] = out["Profit"].rank(pct=True)
out["Top20"] = (out["Percentile"] >= 0.80).astype(int)

out.to_csv(OUT_SCORES, index=False)
print(f"Saved {OUT_SCORES} ({out.shape[0]:,} rows x {out.shape[1]} cols)")
print(f"Top20 count: {out['Top20'].sum():,} ({100*out['Top20'].mean():.2f}%)")

# =================================================================
# SANITY 1: dollar profile of top20 vs rest -- do the top look like real
# high-value premium members (high spend, high balance, high fee), and is the
# cost side actually biting the risky ones?
# =================================================================
dollar_cols = ["interest", "interchange", "fee", "breakage",
               "reward_cost", "benefit_cost", "credit_loss", "Revenue", "Cost", "Profit"]
top = out.loc[out["Top20"] == 1, dollar_cols]
rest = out.loc[out["Top20"] == 0, dollar_cols]
prof = pd.DataFrame({"top20_mean_$": top.mean(), "rest_mean_$": rest.mean()})
prof["ratio"] = prof["top20_mean_$"] / prof["rest_mean_$"].replace(0, np.nan)
prof.to_csv(f"{OUTDIR}/v3_component_dollars.csv", float_format="%.2f")
print("\n=== Mean dollars per component: Top20 vs Rest ===")
print(prof.round(2))

# raw business-feature profile too
raw_cols = ["f1", "f5", "f11", "f17", "f4", "f21", "f13", "f20", "f2", "f3", "f12"]
rawtop = df.loc[out["Top20"] == 1, raw_cols].mean()
rawrest = df.loc[out["Top20"] == 0, raw_cols].mean()
print("\n=== Raw feature means: Top20 vs Rest ===")
print(pd.DataFrame({"top20": rawtop, "rest": rawrest,
                    "ratio": rawtop / rawrest.replace(0, np.nan)}).round(3))

# =================================================================
# SANITY 2: how big a reordering is v3 vs v2? (overlap of the two top-20% sets)
# =================================================================
lines = []
for prev in ["profitability_scores_v2.csv", "profitability_scores_v1.csv"]:
    if os.path.exists(prev):
        p = pd.read_csv(prev, usecols=["id", "Top20"]).rename(columns={"Top20": "Top20_prev"})
        m = out[["id", "Top20"]].merge(p, on="id")
        both = ((m["Top20"] == 1) & (m["Top20_prev"] == 1)).sum()
        either = ((m["Top20"] == 1) | (m["Top20_prev"] == 1)).sum()
        jac = both / either if either else float("nan")
        # accuracy-style overlap: of the prev top20, how many are still top20
        prev_top = (m["Top20_prev"] == 1).sum()
        kept = both / prev_top if prev_top else float("nan")
        lines.append(f"{prev}: Jaccard(v3,prev)={jac:.4f}  overlap_of_prev_top20={kept:.4f} "
                     f"(both={both:,}, either={either:,})")
print("\n=== v3 vs previous submissions (how much did the ranking move?) ===")
for l in lines:
    print(l)
with open(f"{OUTDIR}/v3_vs_v2_overlap.txt", "w") as f:
    f.write("\n".join(lines) + "\n")

# =================================================================
# SANITY 3: stability across two 70% subsamples (same check v1/v2 used)
# =================================================================
def profit_on(sub):
    rev = (APR * sub["f1"].clip(lower=0)
           + INTERCHANGE_RATE * sub["f5"].clip(lower=0)
           + TRAVEL_INTERCHANGE * sub[["f6", "f8", "f9", "f10"]].clip(lower=0).sum(axis=1)
           + CHARGE_CARD_FEE * sub["f20"] + SUPP_ACCOUNT_FEE * (sub["f19"] - 1).clip(lower=0)
           + POINT_VALUE * BREAKAGE_FRACTION * (sub["f4"] - sub["f21"]).clip(lower=0))
    cst = (POINT_VALUE * sub["f21"].clip(lower=0)
           + LOUNGE_COST * sub["f13"].clip(lower=0) + sub["f14"].clip(lower=0)
           + CAB_COST_PER_MONTH * sub["f15"].clip(lower=0) + sub["f16"].clip(lower=0)
           + sub["f11"].clip(lower=0) * (sub["f1"].clip(lower=0) + sub["f17"].clip(lower=0)))
    return rev - cst

rng = np.random.RandomState(42)
ia = rng.choice(df.index, size=int(0.7 * n), replace=False)
ib = rng.choice(df.index, size=int(0.7 * n), replace=False)
pa, pb = profit_on(df.loc[ia]), profit_on(df.loc[ib])
ta = set(pa[pa.rank(pct=True) >= 0.80].index)
tb = set(pb[pb.rank(pct=True) >= 0.80].index)
common = set(ia) & set(ib)
tac, tbc = ta & common, tb & common
jac = len(tac & tbc) / len(tac | tbc) if (tac | tbc) else float("nan")
print(f"\n=== Stability: Jaccard of Top20% across two 70% subsamples = {jac:.4f} ===")

print("\nDone. Next: python scripts/fill_submission.py --scores profitability_scores_v3.csv "
      "--out submission_filled_v3.xlsx")
