"""
Profitability Score v1 -- modular Revenue - Cost + Engagement formula.

Supersedes the single-equation v0 sketch in ROADMAP.md Section 3. Every
design choice below is a direct response to a finding in FEATURE_REPORT.md
(the EDA phase) -- see PROGRESS_formula.md for the full rationale.

    Profit = Revenue - Cost + Engagement Bonus

    Revenue = w1*norm(interest) + w2*norm(interchange)
            + w3*norm(fee)      + w4*norm(breakage)

    Cost    = w5*norm(reward_cost) + w6*norm(benefit_cost)
            + w7*norm(credit_loss) + w8*norm(attrition)

    Engagement Bonus = engagement_weight * norm(engagement_raw)

    Score = rank(Profit)  -> top 20% by Score = submission

Key EDA-driven decisions (see FEATURE_REPORT.md for evidence):
  - f11 (risk) and f3 (collection calls) correlate at r=0.58 -> credit_loss
    uses f11 x exposure ONLY (not f2/f3), and attrition keeps f2/f3 weights
    modest so the same underlying distress isn't counted twice.
  - f17 and f18 correlate at r=0.957 (near-duplicate) -> credit_loss uses f17
    only.
  - f6-f10 do NOT sum to f5 (corr with f5 ~0.10) -> they are additional
    signal on top of f5, not a partition of it -> f5 carries the dominant
    interchange weight (0.40 vs 0.10-0.15 each for f6-f10).
  - f1, f4, f5, f6-f10, f11, f17 etc. are heavily right-skewed
    (skew > 1.5, confirmed in FEATURE_REPORT.md) -> log1p applied before
    combining, consistent with the `recommend_log1p` flags there.
  - f16 anti-correlates with churn (f2 r=-0.51, f3 r=-0.40) -> benefit cost
    is real cash cost but capped at a moderate cross-component weight (w6)
    rather than penalized at full strength, since it's partly "buying"
    retention that isn't otherwise modeled.
  - Every component is z-scored independently BEFORE the cross-component
    weighted sum. This is what stops f4 (scale ~1e5) from swamping f11
    (scale ~0.3) -- see FEATURE_REPORT.md outlier section. Because z-scoring
    is scale-invariant, the raw dollar constants (APR, interchange rate,
    per-point value, lounge cost, fee amounts) do NOT change the final
    ranking by themselves -- they are kept for defensibility/documentation
    of the economic story, not because they move the score. What DOES move
    the score: (a) log1p vs raw choice per feature, (b) the *relative*
    weights inside a composite (e.g. interchange's 0.40/0.15/0.10 split,
    attrition's 25 vs 60), and (c) the cross-component w1-w8 weights below.

Outputs:
  profitability_scores_v1.csv   -- id, every raw + normalized component,
                                    Revenue, Cost, Engagement, Profit,
                                    Rank, Percentile, Top20 flag
  formula_outputs/component_correlation.csv
  formula_outputs/top20_vs_rest_profile.csv
  formula_outputs/segment_crosstab.csv
  formula_outputs/stability_check.txt
"""

import pandas as pd
import numpy as np

IN = "data_cleaned.csv"
OUTDIR = "formula_outputs"
OUT_SCORES = "profitability_scores_v1.csv"

import os
os.makedirs(OUTDIR, exist_ok=True)

df = pd.read_csv(IN)
n = len(df)
print(f"Loaded {n:,} rows")

# ---------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------
def zscore(s: pd.Series) -> pd.Series:
    std = s.std()
    if std == 0:
        return pd.Series(np.zeros(len(s)), index=s.index)
    return (s - s.mean()) / std

def log1p_pos(s: pd.Series) -> pd.Series:
    return np.log1p(s.clip(lower=0))

# ---------------------------------------------------------------
# Economic constants (documentation/defensibility only -- see docstring:
# these wash out under z-scoring at the single-feature level, but drive the
# *relative* weighting inside each composite, e.g. interchange sub-shares
# and the fee/point-value magnitudes relative to each other).
# ---------------------------------------------------------------
APR = 0.26                  # revolve interest rate
INTERCHANGE_RATE = 0.02      # blended interchange rate on spend
POINT_VALUE = 0.015          # $ value per rewards point ($/pt, ~1.5 cents)
CHARGE_CARD_FEE = 625        # annual fee per active charge card
SUPP_ACCOUNT_FEE = 75        # incremental fee per supplementary account beyond the first
LOUNGE_COST = 40             # issuer cost per lounge visit

# ---------------------------------------------------------------
# REVENUE components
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
# COST components
# ---------------------------------------------------------------
reward_cost = POINT_VALUE * df["f21"]

benefit_cost = LOUNGE_COST * df["f13"] + df["f14"] + df["f15"] + df["f16"]

# f11 x exposure(f17) only -- f18 dropped (r=0.957 with f17, near-duplicate)
credit_loss = df["f11"] * log1p_pos(df["f17"])

# f3 weighted higher than f2 (stronger distress signal per ROADMAP.md), but
# both kept modest since f11 already absorbs most of the risk/collections
# signal (r=0.58 with f3, confirmed in FEATURE_REPORT.md)
attrition = 25 * df["f2"] + 60 * df["f3"]

# ---------------------------------------------------------------
# ENGAGEMENT bonus (small, tie-breaker only -- EDA showed benefit users
# churn less, so engagement should nudge, not dominate)
# ---------------------------------------------------------------
engagement_raw = log1p_pos(df["f12"]) + log1p_pos(df["f22"]) + 2 * log1p_pos(df["f23"])

# ---------------------------------------------------------------
# Normalize every component independently BEFORE combining
# ---------------------------------------------------------------
components_raw = {
    "interest": interest, "interchange": interchange, "fee": fee, "breakage": breakage,
    "reward_cost": reward_cost, "benefit_cost": benefit_cost,
    "credit_loss": credit_loss, "attrition": attrition,
    "engagement": engagement_raw,
}
components_n = {k: zscore(v) for k, v in components_raw.items()}

# ---------------------------------------------------------------
# Cross-component weights -- the primary tuning knobs for leaderboard
# iteration. Defaults below encode qualitative EDA conclusions:
#   - credit_loss upweighted (w7=1.2): FEATURE_REPORT.md calls f11 "the
#     single most important cost driver."
#   - benefit_cost capped at 0.8 (< 1.0): usage correlates with LOWER churn
#     (r=-0.51 with f2), so full-strength penalty would over-punish engaged,
#     retained customers.
#   - breakage / reward_cost both at 0.5: both derived from the same f4/f21
#     pair which is only 48.6% populated (has_rewards) -- kept as a smaller,
#     more speculative pair of signals relative to interest/interchange.
#   - fee at 0.6: real but structurally small (f19/f20 are near-constant
#     low-cardinality counts, so this term has little rank-discriminating
#     power on its own).
# ---------------------------------------------------------------
WEIGHTS = dict(
    w1_interest=1.0,
    w2_interchange=2.0,
    w3_fee=0.6,
    w4_breakage=0.5,
    w5_reward_cost=0.5,
    w6_benefit_cost=0.8,
    w7_credit_loss=1.2,
    w8_attrition=0.8,
    engagement_weight=0.05,
)
# NOTE on w2=2.0 (not 1.0): a business sanity check (top-1000 + segment
# review, see PROGRESS_formula.md "Calibration finding") showed that at
# w2=1.0, even the highest-spending pure transactors (f1==0, top spend
# quintile) only reached a 12.5% Top20 rate -- well below the 20% population
# average -- because log1p compresses f5's dynamic range harder than f1's
# zero-inflated distribution compresses interest's. w2=2.0 was the smallest
# bump that brought that cohort's Top20 rate back up to ~20.7% (in line with
# the population average) while still preserving revolvers' legitimate edge
# (two revenue streams > one). See scripts/build_score_v1.py sensitivity test
# in PROGRESS_formula.md for the w2 in {1.0, 1.5, 2.0, 2.5} comparison.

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

profit = revenue - cost + engagement_bonus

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
out["Profit"] = profit
out["Rank"] = out["Profit"].rank(method="first", ascending=True).astype(int)
out["Percentile"] = out["Profit"].rank(pct=True)
out["Top20"] = (out["Percentile"] >= 0.80).astype(int)

out.to_csv(OUT_SCORES, index=False)
print(f"Saved {OUT_SCORES} ({out.shape[0]:,} rows x {out.shape[1]} cols)")
print(f"Top20 count: {out['Top20'].sum():,} ({100*out['Top20'].mean():.2f}%)")

# =================================================================
# SANITY CHECKS
# =================================================================

# ---------------------------------------------------------------
# Check A: component correlation -- are revenue/cost components
# fighting each other or reasonably independent?
# ---------------------------------------------------------------
comp_corr = pd.DataFrame(components_n).corr()
comp_corr.to_csv(f"{OUTDIR}/component_correlation.csv", float_format="%.3f")
print("\n=== Component correlation (normalized) ===")
print(comp_corr.round(2))

# ---------------------------------------------------------------
# Check B: top-20% vs rest, on RAW business features (not just the
# components that built the score) -- do top-ranked customers look like
# real profitable premium cardmembers?
# ---------------------------------------------------------------
raw_check_cols = ["f1", "f2", "f3", "f4", "f5", "f11", "f13", "f14", "f15", "f16",
                  "f17", "f21", "f12", "f22"]
top = df.loc[out["Top20"] == 1, raw_check_cols]
rest = df.loc[out["Top20"] == 0, raw_check_cols]
profile = pd.DataFrame({
    "top20_mean": top.mean(), "rest_mean": rest.mean(),
    "top20_median": top.median(), "rest_median": rest.median(),
})
profile["ratio_mean"] = profile["top20_mean"] / profile["rest_mean"].replace(0, np.nan)
profile.to_csv(f"{OUTDIR}/top20_vs_rest_profile.csv", float_format="%.3f")
print("\n=== Top20% vs Rest: raw feature means ===")
print(profile.round(3))

# ---------------------------------------------------------------
# Check C: business-rule segments (NOT unsupervised -- EDA showed KMeans
# doesn't find natural clusters) x Top20 membership rate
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
crosstab = pd.crosstab(seg, out["Top20"], normalize="index") * 100
crosstab.columns = ["pct_not_top20", "pct_top20"]
crosstab["n"] = seg.value_counts()
crosstab.to_csv(f"{OUTDIR}/segment_crosstab.csv", float_format="%.2f")
print("\n=== Segment x Top20% membership (business-rule segments) ===")
print(crosstab.round(2))

# ---------------------------------------------------------------
# Check D: stability -- is Top20% membership driven by real signal or
# noise? Recompute profit on two independent 70% subsamples and measure
# how much the top-20% set (of the full population) agrees between them.
# ---------------------------------------------------------------
def compute_profit_on_subsample(sub_df):
    interest_s = APR * log1p_pos(sub_df["f1"])
    interchange_s = INTERCHANGE_RATE * (
        0.40 * log1p_pos(sub_df["f5"]) + 0.15 * log1p_pos(sub_df["f6"])
        + 0.10 * log1p_pos(sub_df["f7"]) + 0.10 * log1p_pos(sub_df["f8"])
        + 0.10 * log1p_pos(sub_df["f9"]) + 0.15 * log1p_pos(sub_df["f10"])
    )
    fee_s = CHARGE_CARD_FEE * sub_df["f20"] + SUPP_ACCOUNT_FEE * (sub_df["f19"] - 1).clip(lower=0)
    breakage_s = POINT_VALUE * (sub_df["f4"] - sub_df["f21"]).clip(lower=0)
    reward_cost_s = POINT_VALUE * sub_df["f21"]
    benefit_cost_s = LOUNGE_COST * sub_df["f13"] + sub_df["f14"] + sub_df["f15"] + sub_df["f16"]
    credit_loss_s = sub_df["f11"] * log1p_pos(sub_df["f17"])
    attrition_s = 25 * sub_df["f2"] + 60 * sub_df["f3"]
    engagement_s = log1p_pos(sub_df["f12"]) + log1p_pos(sub_df["f22"]) + 2 * log1p_pos(sub_df["f23"])

    rev = (WEIGHTS["w1_interest"] * zscore(interest_s)
           + WEIGHTS["w2_interchange"] * zscore(interchange_s)
           + WEIGHTS["w3_fee"] * zscore(fee_s)
           + WEIGHTS["w4_breakage"] * zscore(breakage_s))
    cst = (WEIGHTS["w5_reward_cost"] * zscore(reward_cost_s)
           + WEIGHTS["w6_benefit_cost"] * zscore(benefit_cost_s)
           + WEIGHTS["w7_credit_loss"] * zscore(credit_loss_s)
           + WEIGHTS["w8_attrition"] * zscore(attrition_s))
    eng = WEIGHTS["engagement_weight"] * zscore(engagement_s)
    return rev - cst + eng

rng = np.random.RandomState(42)
idx_a = rng.choice(df.index, size=int(0.7 * n), replace=False)
idx_b = rng.choice(df.index, size=int(0.7 * n), replace=False)

profit_a = compute_profit_on_subsample(df.loc[idx_a])
profit_b = compute_profit_on_subsample(df.loc[idx_b])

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
with open(f"{OUTDIR}/stability_check.txt", "w") as f:
    f.write("\n".join(stability_lines))
print("\n=== Stability check (Top20% membership across two 70% subsamples) ===")
print("\n".join(stability_lines))

print("\nDone. Outputs in formula_outputs/ and profitability_scores_v1.csv")
