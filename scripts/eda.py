"""
Exploratory Data Analysis on data_cleaned.csv.

Produces (per ROADMAP.md Step 1 / user's EDA request):
  1. Per-feature distribution stats (mean, median, std, min, max, 1/25/50/75/99 pct)
  2. Skewness + kurtosis, with a log1p recommendation flag
  3. Pearson correlation matrix + focused spend/rewards/risk/benefit block
  4. Outlier percentiles (99, 99.5, 99.9) with a plausibility read (relative to max/75th)
  5. Feature-relationship scatter data (spend vs risk, revolve vs spend, rewards vs spend)
  6. Segment discovery via KMeans on (revolve-to-limit ratio, spend, risk) -- do
     segments emerge naturally, or is the transactor/revolver/dormant split imposed?

Outputs:
  eda_outputs/feature_profile.csv       -- full per-feature stat table
  eda_outputs/correlation_matrix.csv    -- full Pearson corr matrix
  eda_outputs/*.png                     -- histograms, box plots, scatters
  FEATURE_REPORT.md                     -- human-readable summary per feature
"""

import pandas as pd
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy import stats
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler

pd.set_option("display.width", 160)

IN = "data_cleaned.csv"
OUTDIR = "eda_outputs"

df = pd.read_csv(IN)
n = len(df)
print(f"Loaded {n:,} rows, {df.shape[1]} cols")

feature_cols = [c for c in df.columns if c.startswith("f")]
flag_cols = [c for c in df.columns if c.startswith("has_")]

descriptions = {
    "f1": "Avg Revolve Balance (12m)", "f2": "Cancellation Calls (12m)",
    "f3": "Cancellation Calls due to Collection", "f4": "Rewards Points Balance",
    "f5": "Total Spend (12m)", "f6": "Airline Spend (12m)", "f7": "Other Spend (12m)",
    "f8": "Entertainment Spend (12m)", "f9": "Lodging Spend (12m)", "f10": "Dining Spend (12m)",
    "f11": "Avg Risk Score (12m)", "f12": "Login Counts", "f13": "Lounge Access Count",
    "f14": "Credits Used - Airlines", "f15": "Cab Benefit Usage", "f16": "Entertainment Credit Used",
    "f17": "Total Lend Line Amount", "f18": "Total Consumer Lend Line", "f19": "# Supplementary Accounts",
    "f20": "# Active Charge Cards", "f21": "Rewards Redeemed (12m)", "f22": "Emails Opened (6m)",
    "f23": "Emails Clicked (6m)",
}
orig_missing_pct = {
    "f1": 0, "f2": 0, "f3": 0, "f4": 51.4, "f5": 1.3, "f6": 23.1, "f7": 23.1, "f8": 23.1,
    "f9": 23.1, "f10": 23.1, "f11": 0.5, "f12": 5.0, "f13": 2.7, "f14": 2.7, "f15": 2.7,
    "f16": 2.7, "f17": 58.5, "f18": 61.9, "f19": 0.02, "f20": 0.02, "f21": 51.4, "f22": 18.9, "f23": 87.8,
}

# ---------------------------------------------------------------
# 1 & 2. Distribution profile + skew/kurtosis
# ---------------------------------------------------------------
rows = []
for c in feature_cols:
    s = df[c]
    pct = s.quantile([0.01, 0.25, 0.5, 0.75, 0.99])
    skew = s.skew()
    kurt = s.kurt()
    n_zero = (s == 0).sum()
    n_neg = (s < 0).sum()
    recommend_log = bool(skew > 1.5 and s.min() >= 0)
    rows.append({
        "feature": c, "desc": descriptions.get(c, ""),
        "mean": s.mean(), "median": s.median(), "std": s.std(),
        "min": s.min(), "max": s.max(),
        "p1": pct[0.01], "p25": pct[0.25], "p50": pct[0.5], "p75": pct[0.75], "p99": pct[0.99],
        "skew": skew, "kurtosis": kurt,
        "pct_zero": 100 * n_zero / n, "n_negative": n_neg,
        "orig_missing_pct": orig_missing_pct.get(c, None),
        "recommend_log1p": recommend_log,
    })
profile = pd.DataFrame(rows).set_index("feature")
profile.to_csv(f"{OUTDIR}/feature_profile.csv", float_format="%.4f")
print("\n=== Feature profile (head) ===")
print(profile[["mean", "median", "std", "min", "max", "skew", "kurtosis", "recommend_log1p"]].round(3))

# ---------------------------------------------------------------
# 3. Correlation matrix
# ---------------------------------------------------------------
corr = df[feature_cols].corr(method="pearson")
corr.to_csv(f"{OUTDIR}/correlation_matrix.csv", float_format="%.3f")

focus_cols = ["f5", "f1", "f11", "f4", "f21", "f13", "f14", "f15", "f16", "f2", "f3", "f17"]
focus_corr = df[focus_cols].corr()
print("\n=== Focused correlation block (spend/revolve/risk/rewards/benefits/risk-calls) ===")
print(focus_corr.round(2))

fig, ax = plt.subplots(figsize=(10, 8))
im = ax.imshow(focus_corr, cmap="RdBu_r", vmin=-1, vmax=1)
ax.set_xticks(range(len(focus_cols))); ax.set_xticklabels(focus_cols, rotation=45)
ax.set_yticks(range(len(focus_cols))); ax.set_yticklabels(focus_cols)
for i in range(len(focus_cols)):
    for j in range(len(focus_cols)):
        ax.text(j, i, f"{focus_corr.iloc[i,j]:.2f}", ha="center", va="center", fontsize=7)
plt.colorbar(im)
plt.title("Focused correlation: spend / revolve / risk / rewards / benefits")
plt.tight_layout()
plt.savefig(f"{OUTDIR}/correlation_focus.png", dpi=110)
plt.close()

# key directional questions
spend_rewards_corr = df["f5"].corr(df["f4"])
risk_revolve_corr = df["f11"].corr(df["f1"])
print(f"\nSpend(f5) vs Rewards balance(f4) corr: {spend_rewards_corr:.3f}")
print(f"Risk(f11) vs Revolve(f1) corr: {risk_revolve_corr:.3f}")

# ---------------------------------------------------------------
# 4. Outlier percentiles
# ---------------------------------------------------------------
outlier_rows = []
for c in feature_cols:
    s = df[c]
    p99, p995, p999, mx = s.quantile(0.99), s.quantile(0.995), s.quantile(0.999), s.max()
    p75 = s.quantile(0.75)
    ratio_max_p75 = mx / p75 if p75 not in (0, np.nan) else np.nan
    outlier_rows.append({
        "feature": c, "p75": p75, "p99": p99, "p99.5": p995, "p99.9": p999, "max": mx,
        "max_to_p75_ratio": ratio_max_p75,
    })
outliers = pd.DataFrame(outlier_rows).set_index("feature")
outliers.to_csv(f"{OUTDIR}/outlier_percentiles.csv", float_format="%.3f")
print("\n=== Outlier percentiles (max/p75 ratio flags features needing a capping decision) ===")
print(outliers.round(2).sort_values("max_to_p75_ratio", ascending=False))

# ---------------------------------------------------------------
# Histograms + box plots for key monetary/skewed features
# ---------------------------------------------------------------
monetary_feats = ["f1", "f4", "f5", "f6", "f7", "f8", "f9", "f10", "f17", "f18", "f21"]
fig, axes = plt.subplots(4, 3, figsize=(15, 16))
for ax, c in zip(axes.flat, monetary_feats):
    vals = df[c]
    log_vals = np.log1p(vals.clip(lower=0))
    ax.hist(log_vals, bins=80, color="#4C72B0", alpha=0.85)
    ax.set_title(f"{c} ({descriptions.get(c,'')})  log1p scale", fontsize=9)
for ax in axes.flat[len(monetary_feats):]:
    ax.axis("off")
plt.tight_layout()
plt.savefig(f"{OUTDIR}/histograms_log1p_monetary.png", dpi=110)
plt.close()

other_feats = ["f2", "f3", "f11", "f12", "f13", "f19", "f20", "f22", "f23"]
fig, axes = plt.subplots(3, 3, figsize=(15, 12))
for ax, c in zip(axes.flat, other_feats):
    ax.hist(df[c], bins=60, color="#55A868", alpha=0.85)
    ax.set_title(f"{c} ({descriptions.get(c,'')})", fontsize=9)
plt.tight_layout()
plt.savefig(f"{OUTDIR}/histograms_other.png", dpi=110)
plt.close()

fig, ax = plt.subplots(figsize=(14, 6))
box_feats = ["f1", "f5", "f17", "f18", "f4", "f21"]
data_for_box = [np.log1p(df[c].clip(lower=0)) for c in box_feats]
ax.boxplot(data_for_box, tick_labels=box_feats, showfliers=True)
ax.set_title("Box plots (log1p scale) -- monetary/exposure features")
plt.tight_layout()
plt.savefig(f"{OUTDIR}/boxplots_monetary.png", dpi=110)
plt.close()

# ---------------------------------------------------------------
# 5. Feature relationship scatters (sampled for plotting speed)
# ---------------------------------------------------------------
samp = df.sample(n=20000, random_state=42)

fig, axes = plt.subplots(1, 3, figsize=(18, 5.5))
axes[0].scatter(samp["f5"], samp["f11"], s=4, alpha=0.25, color="#C44E52")
axes[0].set_xlabel("f5 Total Spend"); axes[0].set_ylabel("f11 Risk Score")
axes[0].set_title("Spend vs Risk")

axes[1].scatter(samp["f1"], samp["f5"], s=4, alpha=0.25, color="#4C72B0")
axes[1].set_xlabel("f1 Revolve Balance"); axes[1].set_ylabel("f5 Total Spend")
axes[1].set_title("Revolve vs Spend")

axes[2].scatter(samp["f5"], samp["f4"], s=4, alpha=0.25, color="#55A868")
axes[2].set_xlabel("f5 Total Spend"); axes[2].set_ylabel("f4 Rewards Balance")
axes[2].set_title("Rewards vs Spend")
plt.tight_layout()
plt.savefig(f"{OUTDIR}/scatter_relationships.png", dpi=110)
plt.close()

# ---------------------------------------------------------------
# 6. Segment discovery: does transactor/revolver/dormant emerge naturally?
# ---------------------------------------------------------------
seg = pd.DataFrame(index=df.index)
seg["revolve_to_limit"] = np.where(df["f17"] > 0, df["f1"] / df["f17"].replace(0, np.nan), 0)
seg["revolve_to_limit"] = seg["revolve_to_limit"].fillna(0).clip(0, 3)
seg["spend"] = np.log1p(df["f5"].clip(lower=0))
seg["risk"] = df["f11"]

scaler = StandardScaler()
X = scaler.fit_transform(seg[["revolve_to_limit", "spend", "risk"]])

km = KMeans(n_clusters=4, random_state=42, n_init=10)
labels = km.fit_predict(X)
seg["cluster"] = labels

cluster_summary = seg.groupby("cluster").agg(
    n=("cluster", "size"),
    revolve_to_limit_mean=("revolve_to_limit", "mean"),
    spend_log_mean=("spend", "mean"),
    risk_mean=("risk", "mean"),
).assign(pct=lambda d: 100 * d["n"] / n)
print("\n=== KMeans (k=4) segment discovery on (revolve/limit, log-spend, risk) ===")
print(cluster_summary.round(3))
cluster_summary.to_csv(f"{OUTDIR}/segment_clusters.csv", float_format="%.4f")

fig, ax = plt.subplots(figsize=(9, 7))
sc = ax.scatter(seg["spend"], seg["revolve_to_limit"], c=seg["cluster"], s=4, alpha=0.3, cmap="tab10")
ax.set_xlabel("log1p(Total Spend)"); ax.set_ylabel("Revolve / Limit ratio")
ax.set_title("KMeans segments (k=4): spend vs revolve-to-limit")
plt.colorbar(sc, label="cluster")
plt.tight_layout()
plt.savefig(f"{OUTDIR}/segment_scatter.png", dpi=110)
plt.close()

print("\nDone. Outputs in eda_outputs/")
