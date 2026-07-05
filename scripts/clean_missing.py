"""
Missing-value treatment for the Amex Campus Challenge R1 dataset.

Strategy is derived from EDA (see missing_value_treatment_report.md), not blanket
mean/median imputation. Each feature's missingness is treated according to its
structural cause:

  - f4/f21   (rewards balance/redeemed) miss on the *same* 257,228 rows
             -> "not enrolled in rewards" -> impute 0 + flag has_rewards
  - f17/f18  (lend line amounts) miss together on 292,254 rows -> "no lend
             product" -> impute 0 + flag has_lend_line. An extra 17,190 rows
             have f17 present but f18 missing -> real gap, not absence of
             product -> impute via the observed f18/f17 ratio (~0.99).
  - f6-f10   (spend sub-categories) miss together on 115,698 rows. Checked
             against f5: overall spend for this group is statistically similar
             to the non-missing group (means 3245 vs 3530), so missing != "no
             spend in category" (would need f5 near 0 too, and it isn't).
             This is a reporting/data-source gap -> impute with column median
             + flag has_category_detail (0 would fabricate "no spend").
  - f13-f16  (benefit usage) miss together on exactly 13,716 rows -> "no
             premium benefits product" -> impute 0 + flag has_premium_benefits.
  - f22/f23  (email opens/clicks): f23 is never present when f22==0, and f23
             is missing on 100% of the rows where f22 is missing -> clicks are
             only defined when opens are recorded. Missing f23 while f22>0
             means "opened, didn't click" -> legitimate 0. Missing f22 means
             "no email engagement data" -> impute both 0 + flag
             has_email_data.
  - f5       (1.27% missing, no structural pattern) -> median.
  - f11      (0.5% missing, risk score) -> median.
  - f12      (5% missing, login counts) -> median.
  - f19, f20 (<=0.02% missing, account/card counts) -> median (effectively
             the mode given their concentrated distributions).

No feature is dropped; no rows are dropped. Every flag is retained as a
feature for the scoring step (segment membership is itself informative,
e.g. has_rewards, has_lend_line).
"""

import pandas as pd
import numpy as np

SRC = "6a3eb196bc7a3_campus_challenge_r1_data.csv"
OUT = "data_cleaned.csv"

df = pd.read_csv(SRC)
n = len(df)
report_lines = []

def log(msg):
    print(msg)
    report_lines.append(msg)

log(f"Loaded {n:,} rows, {df.shape[1]} columns")
log(f"Total missing cells before treatment: {df.isna().sum().sum():,}")

# ---------------------------------------------------------------
# 1. Rewards: f4 (points balance), f21 (points redeemed)
# ---------------------------------------------------------------
df["has_rewards"] = df["f4"].notna().astype(int)
df["f4"] = df["f4"].fillna(0)
df["f21"] = df["f21"].fillna(0)

# ---------------------------------------------------------------
# 2. Lend line: f17 (total), f18 (consumer)
# ---------------------------------------------------------------
df["has_lend_line"] = df["f17"].notna().astype(int)

both_present = df["f17"].notna() & df["f18"].notna()
ratio = (df.loc[both_present, "f18"] / df.loc[both_present, "f17"]).median()
log(f"f18/f17 median ratio (from {both_present.sum():,} complete rows): {ratio:.4f}")

f18_only_missing = df["f17"].notna() & df["f18"].isna()
log(f"f18-only missing (f17 present): {f18_only_missing.sum():,} rows -> ratio-imputed")
df.loc[f18_only_missing, "f18"] = df.loc[f18_only_missing, "f17"] * ratio

df["f17"] = df["f17"].fillna(0)
df["f18"] = df["f18"].fillna(0)  # remaining missing = no lend line at all

# ---------------------------------------------------------------
# 3. Spend sub-categories: f6-f10
# ---------------------------------------------------------------
cat_cols = ["f6", "f7", "f8", "f9", "f10"]
df["has_category_detail"] = df["f6"].notna().astype(int)
for c in cat_cols:
    med = df[c].median()
    n_missing = df[c].isna().sum()
    log(f"{c}: median impute = {med:.2f} ({n_missing:,} rows)")
    df[c] = df[c].fillna(med)

# ---------------------------------------------------------------
# 4. Premium benefits: f13-f16
# ---------------------------------------------------------------
ben_cols = ["f13", "f14", "f15", "f16"]
df["has_premium_benefits"] = df["f13"].notna().astype(int)
for c in ben_cols:
    df[c] = df[c].fillna(0)

# ---------------------------------------------------------------
# 5. Email engagement: f22 (opens), f23 (clicks)
# ---------------------------------------------------------------
df["has_email_data"] = df["f22"].notna().astype(int)
df["f22"] = df["f22"].fillna(0)
df["f23"] = df["f23"].fillna(0)

# ---------------------------------------------------------------
# 6. Low-missingness numeric features -> median
# ---------------------------------------------------------------
for c in ["f5", "f11", "f12", "f19", "f20"]:
    med = df[c].median()
    n_missing = df[c].isna().sum()
    log(f"{c}: median impute = {med:.4f} ({n_missing:,} rows)")
    df[c] = df[c].fillna(med)

# ---------------------------------------------------------------
# Sanity checks
# ---------------------------------------------------------------
remaining = df.isna().sum().sum()
log(f"\nTotal missing cells after treatment: {remaining}")
assert remaining == 0, "Missing values remain!"

flag_cols = ["has_rewards", "has_lend_line", "has_category_detail",
             "has_premium_benefits", "has_email_data"]
log("\nFlag prevalence:")
for c in flag_cols:
    rate = df[c].mean()
    log(f"  {c}: {rate*100:.2f}% = 1 ({df[c].sum():,} rows)")

df.to_csv(OUT, index=False)
log(f"\nSaved cleaned dataset -> {OUT} ({df.shape[0]:,} rows x {df.shape[1]} cols)")

with open("missing_value_treatment_report.md", "w") as f:
    f.write("# Missing Value Treatment Report\n\n")
    f.write("```\n")
    f.write("\n".join(report_lines))
    f.write("\n```\n")
