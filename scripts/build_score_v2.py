"""
Profitability Score v2 -- v1's Revenue - Cost + Engagement formula, plus one
isolated addition: a capping adjustment. No ML, no ground-truth labels used
(there are none -- see ROADMAP.md Section 1).

Tried and REJECTED during development: switching the cross-component
normalization from z-score to percentile rank. Theoretically that looked
more aligned with a rank/percentile-based evaluation metric, but the segment
sanity check (same business-rule check v1 used to justify w2=2.0) showed it
collapsing revolver representation in the top-20% from 75.6% to ~9% and
breaking the validated revolver > other > transactor > dormant ordering.
Cause: several features are heavily zero-inflated (e.g. 58.5% of rows have
zero credit exposure on f17), so a pure percentile rank stretches the
nonzero minority across nearly the whole percentile range, inflating its
influence far beyond what the raw economics justify. Reverted to v1's
z-scoring, which passes that same check. Kept here as a documented dead end
so it isn't retried blindly in a v3.

What actually changed vs. v1: `_is_capped` flags (DERIVED_FEATURES.md,
FEATURE_REPORT.md Finding 1) were identified there but never added. Rows at
a feature's exact ceiling understate that feature's true value. Added here
as a small, directional "capping adjustment" component: capped on a revenue
feature -> true revenue is understated (small bonus); capped on a
cost/exposure feature -> true cost is understated (small penalty). Every
other design choice (revenue/cost/engagement grouping, log1p usage, f17-vs-
f18 and f11-vs-f3 de-duplication, z-scoring, w1-w8 weights) is unchanged
from v1 -- isolating this one addition means if the leaderboard score moves,
we know exactly why.

Outputs:
  profitability_scores_v2.csv   -- id, every raw + normalized component,
                                    Revenue, Cost, Engagement, CapAdjustment,
                                    Profit, Rank, Percentile, Top20
  formula_outputs/v2_component_correlation.csv
  formula_outputs/v2_top20_vs_rest_profile.csv
  formula_outputs/v2_segment_crosstab.csv
  formula_outputs/v2_stability_check.txt
  formula_outputs/v2_w2_sensitivity.csv
"""

import os
import pandas as pd
import numpy as np

IN = "data_cleaned.csv"
OUTDIR = "formula_outputs"
OUT_SCORES = "profitability_scores_v2.csv"
os.makedirs(OUTDIR, exist_ok=True)

df = pd.read_csv(IN)
n = len(df)
print(f"Loaded {n:,} rows")

# ---------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------
def log1p_pos(s: pd.Series) -> pd.Series:
    return np.log1p(s.clip(lower=0))

def zscore(s: pd.Series) -> pd.Series:
    std = s.std()
    if std == 0:
        return pd.Series(np.zeros(len(s)), index=s.index)
    return (s - s.mean()) / std

# ---------------------------------------------------------------
# Economic constants -- identical to v1 (documentation/defensibility only;
# z-scoring is scale-invariant at the single component level, so these still
# wash out of the final ranking on their own -- see build_score_v1.py
# docstring for the full argument).
# ---------------------------------------------------------------
APR = 0.26
INTERCHANGE_RATE = 0.02
POINT_VALUE = 0.015
CHARGE_CARD_FEE = 625
SUPP_ACCOUNT_FEE = 75
LOUNGE_COST = 40

# ---------------------------------------------------------------
# REVENUE components (unchanged from v1)
# ---------------------------------------------------------------
interest = APR * log1p_pos(df["f1"])

interchange_raw = (
    0.40 * log1p_pos(df["f5"])
    + 0.15 * log1p_pos(df["f6"])
    + 0.10 * log1p_pos(df["f7"])
    + 0.10 * log1p_pos(df["f8"])
    + 0.10 * log1p_pos(df["f9"])
    + 0.15 * log1p_pos(df["f10"])
)
interchange = INTERCHANGE_RATE * interchange_raw

fee = CHARGE_CARD_FEE * df["f20"] + SUPP_ACCOUNT_FEE * (df["f19"] - 1).clip(lower=0)

breakage = POINT_VALUE * (df["f4"] - df["f21"]).clip(lower=0)

# ---------------------------------------------------------------
# COST components (unchanged from v1)
# ---------------------------------------------------------------
reward_cost = POINT_VALUE * df["f21"]

benefit_cost = LOUNGE_COST * df["f13"] + df["f14"] + df["f15"] + df["f16"]

credit_loss = df["f11"] * log1p_pos(df["f17"])

attrition = 25 * df["f2"] + 60 * df["f3"]

# ---------------------------------------------------------------
# ENGAGEMENT bonus (unchanged from v1)
# ---------------------------------------------------------------
engagement_raw = log1p_pos(df["f12"]) + log1p_pos(df["f22"]) + 2 * log1p_pos(df["f23"])

# ---------------------------------------------------------------
# NEW: capping adjustment. Rows sitting at a feature's exact max have an
# understated true value (FEATURE_REPORT.md Finding 1 / DERIVED_FEATURES.md).
# Revenue-side capped features -> true revenue understated (bonus).
# Cost/exposure-side capped features -> true cost understated (penalty).
# ---------------------------------------------------------------
CAP_REVENUE_FEATURES = ["f1", "f4", "f6", "f8", "f9"]
CAP_COST_FEATURES = ["f17", "f18", "f21"]

cap_flags = {}
for c in CAP_REVENUE_FEATURES + CAP_COST_FEATURES:
    max_val = df[c].max()
    flag = np.isclose(df[c], max_val)
    cap_flags[c] = pd.Series(flag.astype(int), index=df.index)
    print(f"  is_capped_{c}: {flag.sum():,} rows ({100*flag.mean():.2f}%) at max={max_val:.3f}")

cap_revenue_count = sum(cap_flags[c] for c in CAP_REVENUE_FEATURES)
cap_cost_count = sum(cap_flags[c] for c in CAP_COST_FEATURES)
cap_adjustment_raw = cap_revenue_count - cap_cost_count

# ---------------------------------------------------------------
# Normalize every component independently BEFORE combining (z-score, same as
# v1 -- percentile-rank normalization was tried and rejected, see module
# docstring)
# ---------------------------------------------------------------
components_raw = {
    "interest": interest, "interchange": interchange, "fee": fee, "breakage": breakage,
    "reward_cost": reward_cost, "benefit_cost": benefit_cost,
    "credit_loss": credit_loss, "attrition": attrition,
    "engagement": engagement_raw, "cap_adjustment": cap_adjustment_raw,
}
components_n = {k: zscore(v) for k, v in components_raw.items()}

# ---------------------------------------------------------------
# Cross-component weights -- identical to v1's validated values. The w2
# sensitivity sweep below reruns v1's segment check on this z-scored
# formula (now including cap_adjustment) purely to confirm w2=2.0 still
# holds; it isn't expected to change since cap_adjustment is independent
# of w2 and small (weight 0.2).
# ---------------------------------------------------------------
WEIGHTS = dict(
    w1_interest=1.0,
    w2_interchange=2.0,   # confirmed below, not re-derived from scratch
    w3_fee=0.6,
    w4_breakage=0.5,
    w5_reward_cost=0.5,
    w6_benefit_cost=0.8,
    w7_credit_loss=1.2,
    w8_attrition=0.8,
    engagement_weight=0.05,
    cap_adjustment_weight=0.2,  # small, speculative -- tie-breaker like engagement
)

# ---------------------------------------------------------------
# Segment labels (business-rule, per v1 / DERIVED_FEATURES.md) -- used as the
# tuning objective since there is no ground truth to fit against directly.
# ---------------------------------------------------------------
f5_median = df["f5"].median()
f5_p20 = df["f5"].quantile(0.20)
f12_p20 = df["f12"].quantile(0.20)

def label_segment(row):
    if row["f5"] < f5_p20 and row["f12"] < f12_p20:
        return "dormant"
    if row["f1"] > 0 and row["f17"] > 0 and (row["f1"] / row["f17"]) > 0.3:
        return "revolver"
    if row["f1"] == 0 and row["f5"] > f5_median:
        return "transactor"
    return "other"

seg = df.apply(label_segment, axis=1)
hi_spend_transactor = (seg == "transactor") & (df["f5"] >= df.loc[seg == "transactor", "f5"].quantile(0.80))

def profit_for_w2(w2):
    revenue = (
        WEIGHTS["w1_interest"] * components_n["interest"]
        + w2 * components_n["interchange"]
        + WEIGHTS["w3_fee"] * components_n["fee"]
        + WEIGHTS["w4_breakage"] * components_n["breakage"]
    )
    cost = (
        WEIGHTS["w5_reward_cost"] * components_n["reward_cost"]
        + WEIGHTS["w6_benefit_cost"] * components_n["benefit_cost"]
        + WEIGHTS["w7_credit_loss"] * components_n["credit_loss"]
        + WEIGHTS["w8_attrition"] * components_n["attrition"]
    )
    engagement_bonus = WEIGHTS["engagement_weight"] * components_n["engagement"]
    cap_bonus = WEIGHTS["cap_adjustment_weight"] * components_n["cap_adjustment"]
    return revenue - cost + engagement_bonus + cap_bonus

print("\n=== w2 sensitivity sweep (z-scored, incl. cap_adjustment) ===")
sweep_rows = []
for w2_candidate in [1.0, 1.5, 2.0, 2.5, 3.0]:
    profit_c = profit_for_w2(w2_candidate)
    top20_c = profit_c.rank(pct=True) >= 0.80
    revolver_share = (seg[top20_c] == "revolver").mean()
    hi_spend_rate = top20_c[hi_spend_transactor].mean()
    sweep_rows.append({"w2": w2_candidate, "top20_revolver_share": revolver_share,
                        "hi_spend_transactor_top20_rate": hi_spend_rate})
    print(f"  w2={w2_candidate}: revolver_share={revolver_share:.3f}, "
          f"hi_spend_transactor_top20_rate={hi_spend_rate:.3f}")

sweep_df = pd.DataFrame(sweep_rows)
sweep_df.to_csv(f"{OUTDIR}/v2_w2_sensitivity.csv", index=False)

# Same criterion as v1: smallest w2 that brings hi-spend-transactor rate back
# to ~ the 20% population baseline.
best_w2 = sweep_df.iloc[(sweep_df["hi_spend_transactor_top20_rate"] - 0.20).abs().argmin()]["w2"]
print(f"\nSelected w2 = {best_w2} (closest hi-spend-transactor rate to 20% baseline)")
WEIGHTS["w2_interchange"] = float(best_w2)

# ---------------------------------------------------------------
# Final combine with chosen weights
# ---------------------------------------------------------------
revenue = (
    WEIGHTS["w1_interest"] * components_n["interest"]
    + WEIGHTS["w2_interchange"] * components_n["interchange"]
    + WEIGHTS["w3_fee"] * components_n["fee"]
    + WEIGHTS["w4_breakage"] * components_n["breakage"]
)
cost = (
    WEIGHTS["w5_reward_cost"] * components_n["reward_cost"]
    + WEIGHTS["w6_benefit_cost"] * components_n["benefit_cost"]
    + WEIGHTS["w7_credit_loss"] * components_n["credit_loss"]
    + WEIGHTS["w8_attrition"] * components_n["attrition"]
)
engagement_bonus = WEIGHTS["engagement_weight"] * components_n["engagement"]
cap_bonus = WEIGHTS["cap_adjustment_weight"] * components_n["cap_adjustment"]

profit = revenue - cost + engagement_bonus + cap_bonus

# ---------------------------------------------------------------
# Assemble output
# ---------------------------------------------------------------
out = pd.DataFrame({"id": df["id"]})
for k, v in components_raw.items():
    out[f"{k}_raw"] = v
for k, v in components_n.items():
    out[f"{k}_z"] = v
out["Revenue"] = revenue
out["Cost"] = cost
out["Engagement"] = engagement_bonus
out["CapAdjustment"] = cap_bonus
out["Profit"] = profit
out["Rank"] = out["Profit"].rank(method="first", ascending=True).astype(int)
out["Percentile"] = out["Profit"].rank(pct=True)
out["Top20"] = (out["Percentile"] >= 0.80).astype(int)

out.to_csv(OUT_SCORES, index=False)
print(f"\nSaved {OUT_SCORES} ({out.shape[0]:,} rows x {out.shape[1]} cols)")
print(f"Top20 count: {out['Top20'].sum():,} ({100*out['Top20'].mean():.2f}%)")
print(f"Final WEIGHTS: {WEIGHTS}")

# =================================================================
# SANITY CHECKS (mirrors v1 -- same 4 checks, v2-prefixed outputs)
# =================================================================
comp_corr = pd.DataFrame(components_n).corr()
comp_corr.to_csv(f"{OUTDIR}/v2_component_correlation.csv", float_format="%.3f")
print("\n=== Component correlation (z-scored) ===")
print(comp_corr.round(2))

raw_check_cols = ["f1", "f2", "f3", "f4", "f5", "f11", "f13", "f14", "f15", "f16",
                  "f17", "f21", "f12", "f22"]
top = df.loc[out["Top20"] == 1, raw_check_cols]
rest = df.loc[out["Top20"] == 0, raw_check_cols]
profile = pd.DataFrame({
    "top20_mean": top.mean(), "rest_mean": rest.mean(),
    "top20_median": top.median(), "rest_median": rest.median(),
})
profile["ratio_mean"] = profile["top20_mean"] / profile["rest_mean"].replace(0, np.nan)
profile.to_csv(f"{OUTDIR}/v2_top20_vs_rest_profile.csv", float_format="%.3f")
print("\n=== Top20% vs Rest: raw feature means ===")
print(profile.round(3))

crosstab = pd.crosstab(seg, out["Top20"], normalize="index") * 100
crosstab.columns = ["pct_not_top20", "pct_top20"]
crosstab["n"] = seg.value_counts()
crosstab.to_csv(f"{OUTDIR}/v2_segment_crosstab.csv", float_format="%.2f")
print("\n=== Segment x Top20% membership ===")
print(crosstab.round(2))

def compute_profit_on_subsample(idx):
    sub = df.loc[idx]
    interest_s = APR * log1p_pos(sub["f1"])
    interchange_s = INTERCHANGE_RATE * (
        0.40 * log1p_pos(sub["f5"]) + 0.15 * log1p_pos(sub["f6"])
        + 0.10 * log1p_pos(sub["f7"]) + 0.10 * log1p_pos(sub["f8"])
        + 0.10 * log1p_pos(sub["f9"]) + 0.15 * log1p_pos(sub["f10"])
    )
    fee_s = CHARGE_CARD_FEE * sub["f20"] + SUPP_ACCOUNT_FEE * (sub["f19"] - 1).clip(lower=0)
    breakage_s = POINT_VALUE * (sub["f4"] - sub["f21"]).clip(lower=0)
    reward_cost_s = POINT_VALUE * sub["f21"]
    benefit_cost_s = LOUNGE_COST * sub["f13"] + sub["f14"] + sub["f15"] + sub["f16"]
    credit_loss_s = sub["f11"] * log1p_pos(sub["f17"])
    attrition_s = 25 * sub["f2"] + 60 * sub["f3"]
    engagement_s = log1p_pos(sub["f12"]) + log1p_pos(sub["f22"]) + 2 * log1p_pos(sub["f23"])
    cap_rev_s = sum(pd.Series(np.isclose(sub[c], df[c].max()).astype(int), index=sub.index) for c in CAP_REVENUE_FEATURES)
    cap_cost_s = sum(pd.Series(np.isclose(sub[c], df[c].max()).astype(int), index=sub.index) for c in CAP_COST_FEATURES)
    cap_adj_s = cap_rev_s - cap_cost_s

    rev = (WEIGHTS["w1_interest"] * zscore(interest_s)
           + WEIGHTS["w2_interchange"] * zscore(interchange_s)
           + WEIGHTS["w3_fee"] * zscore(fee_s)
           + WEIGHTS["w4_breakage"] * zscore(breakage_s))
    cst = (WEIGHTS["w5_reward_cost"] * zscore(reward_cost_s)
           + WEIGHTS["w6_benefit_cost"] * zscore(benefit_cost_s)
           + WEIGHTS["w7_credit_loss"] * zscore(credit_loss_s)
           + WEIGHTS["w8_attrition"] * zscore(attrition_s))
    eng = WEIGHTS["engagement_weight"] * zscore(engagement_s)
    cap = WEIGHTS["cap_adjustment_weight"] * zscore(cap_adj_s)
    return rev - cst + eng + cap

rng = np.random.RandomState(42)
idx_a = rng.choice(df.index, size=int(0.7 * n), replace=False)
idx_b = rng.choice(df.index, size=int(0.7 * n), replace=False)

profit_a = compute_profit_on_subsample(idx_a)
profit_b = compute_profit_on_subsample(idx_b)

top20_a = set(profit_a[profit_a.rank(pct=True) >= 0.80].index)
top20_b = set(profit_b[profit_b.rank(pct=True) >= 0.80].index)
common_idx = set(idx_a) & set(idx_b)
top20_a_common = top20_a & common_idx
top20_b_common = top20_b & common_idx
overlap = len(top20_a_common & top20_b_common)
union = len(top20_a_common | top20_b_common)
jaccard = overlap / union if union else float("nan")

stability_lines = [
    f"Subsample A: {len(idx_a):,} rows, Subsample B: {len(idx_b):,} rows",
    f"Rows common to both subsamples: {len(common_idx):,}",
    f"Top20% (of A) among common rows: {len(top20_a_common):,}",
    f"Top20% (of B) among common rows: {len(top20_b_common):,}",
    f"Overlap: {overlap:,}, Union: {union:,}",
    f"Jaccard similarity of Top20% membership across subsamples: {jaccard:.4f}",
]
with open(f"{OUTDIR}/v2_stability_check.txt", "w") as f:
    f.write("\n".join(stability_lines))
print("\n=== Stability check ===")
print("\n".join(stability_lines))

# ---------------------------------------------------------------
# v1 vs v2 agreement -- how much does the capping
# change actually move the submission, on the SAME data?
# ---------------------------------------------------------------
v1_path = "profitability_scores_v1.csv"
if os.path.exists(v1_path):
    v1 = pd.read_csv(v1_path)[["id", "Top20"]].rename(columns={"Top20": "Top20_v1"})
    merged = out[["id", "Top20"]].rename(columns={"Top20": "Top20_v2"}).merge(v1, on="id")
    both = ((merged["Top20_v1"] == 1) & (merged["Top20_v2"] == 1)).sum()
    either = ((merged["Top20_v1"] == 1) | (merged["Top20_v2"] == 1)).sum()
    print(f"\n=== v1 vs v2 Top20% agreement ===")
    print(f"Jaccard(v1, v2) = {both/either:.4f}  (both={both:,}, either={either:,})")

print("\nDone. Outputs in formula_outputs/ and profitability_scores_v2.csv")
