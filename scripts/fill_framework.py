"""
Fill the "Profitability Framework" writeup sheet of the submission workbook
from the v1 formula documented in PROGRESS_formula.md / build_score_v1.py.

Usage:
    python scripts/fill_framework.py [--in PATH] [--out PATH]

Defaults operate on submission_filled_v1.xlsx in place unless --out is given.
"""
import argparse
from openpyxl import load_workbook

RESPONSES = {
    "Variables Used": (
        "23 raw features (f1-f23) grouped into 3 economic buckets: "
        "Revenue drivers - f1 Avg Revolve Balance, f5-f10 Spend (Total/Airlines/Other/"
        "Entertainment/Lodging/Dining), f19 Supplementary Accounts, f20 Active Charge "
        "Cards, f4 & f21 Rewards Points (Balance & Redeemed). "
        "Cost drivers - f11 Avg Risk Score, f17 Total Lend Line Amount (f18 dropped, "
        "r=0.957 with f17), f2 Cancellation Calls, f3 Cancellation Calls due to "
        "Collection, f13 Lounge Access Count, f14 Airline Credits Used, f15 Cab "
        "Benefits Usage, f16 Entertainment Credit Used, f21 Rewards Redeemed. "
        "Engagement (tie-breaker only) - f12 Login Counts, f22 Emails Opened, f23 "
        "Emails Clicked."
    ),
    "Profitability Equation": (
        "Profit = Revenue - Cost + Engagement Bonus, computed per customer then "
        "ranked; top 20% by rank forms the submission.\n"
        "Revenue = 1.0*norm(interest) + 2.0*norm(interchange) + 0.6*norm(fee) + 0.5*norm(breakage)\n"
        "Cost = 0.5*norm(reward_cost) + 0.8*norm(benefit_cost) + 1.2*norm(credit_loss) + 0.8*norm(attrition)\n"
        "Engagement Bonus = 0.05*norm(engagement_raw)\n"
        "where interest=0.26*log1p(f1); interchange=0.02*(0.40*log1p(f5)+0.15*log1p(f6)"
        "+0.10*log1p(f7)+0.10*log1p(f8)+0.10*log1p(f9)+0.15*log1p(f10)); "
        "fee=625*f20+75*max(f19-1,0); breakage=0.015*max(f4-f21,0); "
        "reward_cost=0.015*f21; benefit_cost=40*f13+f14+f15+f16; "
        "credit_loss=f11*log1p(f17); attrition=25*f2+60*f3; "
        "engagement_raw=log1p(f12)+log1p(f22)+2*log1p(f23). "
        "norm() = independent z-score of each component before combining."
    ),
    "Prediction Logic": (
        "Every component is scored for all 500,000 customers, z-scored "
        "independently (so no single component's raw scale dominates), then "
        "combined with the cross-component weights into a single Profit score. "
        "Customers are ranked by Profit (rank/percentile), and the top 20% by "
        "Profit percentile are flagged Top20 and submitted as the predicted "
        "profitable segment. Implemented in scripts/build_score_v1.py, output in "
        "profitability_scores_v1.csv (id, every raw + normalized component, "
        "Revenue, Cost, Engagement, Profit, Rank, Percentile, Top20)."
    ),
    "Variable Selection Logic": (
        "Started from EDA (FEATURE_REPORT.md) and grouped all 23 features into "
        "revenue, cost, and engagement buckets by business meaning, then pruned "
        "for redundancy using the correlation matrix: f18 dropped as near-duplicate "
        "of f17 (r=0.957, both are exposure/lend-line measures); f3 and f11 both "
        "kept but deliberately down-weighted against each other (r=0.58) so the "
        "same distress signal isn't double-counted between credit_loss and "
        "attrition; f6-f10 confirmed NOT to be a partition of f5 (corr(f5, "
        "sum(f6:f10)) = 0.10), so they're included as additional interchange "
        "signal rather than redundant sub-totals. No feature was dropped purely "
        "for low variance -- fee/breakage/reward_cost were kept but weighted down "
        "instead, since they're real, if smaller, economic effects."
    ),
    "Coefficient/Weight Derivation": (
        "Two layers of weights. (1) Within-component economic constants (APR "
        "26%, interchange 2%, $0.015/point, $625 charge-card fee, $75 supplementary "
        "account fee, $40/lounge visit) are real-world benchmark values used for "
        "documentation/defensibility; because each component is z-scored before "
        "combining, these constants mathematically wash out of the final ranking "
        "and don't need statistical fitting. (2) Cross-component weights (w1-w8, "
        "engagement_weight) are the real tuning knobs and were set by qualitative "
        "EDA reasoning (e.g. credit_loss w7=1.2 since FEATURE_REPORT.md flags risk "
        "score as the single most important cost driver; benefit_cost w6=0.8, "
        "capped below 1.0, since benefit usage anti-correlates with churn at "
        "r=-0.51), then w2 (interchange) was explicitly tuned via a sensitivity "
        "sweep over {1.0, 1.5, 2.0, 2.5} against a business-rule segment check -- "
        "see 'Validation Approach' -- landing on w2=2.0 as the smallest correction "
        "that fixed a transactor-underrepresentation problem."
    ),
    "Feature Transformations": (
        "log1p() applied to all heavily right-skewed monetary/count features "
        "(f1, f4, f5, f6-f10, f17, f12, f22, f23; skew > 1.5 per FEATURE_REPORT.md) "
        "before combining, since 15 of 23 features are top-coded/capped and raw "
        "values would let extreme outliers dominate. Every component (interest, "
        "interchange, fee, breakage, reward_cost, benefit_cost, credit_loss, "
        "attrition, engagement) is independently z-scored (mean 0, std 1) before "
        "the cross-component weighted sum, which prevents large-scale features "
        "(e.g. f4 ~1e5) from swamping small-scale ones (e.g. f11 ~0.3). Final "
        "Profit is converted to a rank/percentile rather than used as a raw score, "
        "so the submission only depends on relative ordering."
    ),
    "Business Logic": (
        "Profit = Revenue - Cost + Engagement mirrors how a card issuer actually "
        "makes money: interest on revolving balances, interchange on spend, annual "
        "fees, and unredeemed points (breakage) as revenue; realized reward "
        "redemptions, benefit usage, expected credit loss, and attrition/collections "
        "as cost. Engagement (logins, email opens/clicks) is included only as a "
        "small tie-breaker since EDA showed engaged customers already churn less, "
        "so it's a secondary signal, not a primary profit driver. Interchange was "
        "upweighted (w2=2.0) after a segment check showed high-spend, zero-revolve "
        "transactors were being unfairly ranked alongside dormant customers -- "
        "fixed so revolvers (2 revenue streams) legitimately outrank pure "
        "transactors (1 revenue stream), and both outrank dormant/high-risk "
        "customers."
    ),
    "Assumptions": (
        "APR of 26% on revolving balances; blended interchange rate of 2% of "
        "spend; reward point value of $0.015/point (redeemed and unredeemed); "
        "$625 annual fee per active charge card and $75 per supplementary account "
        "beyond the first; $40 issuer cost per lounge visit. f18 assumed redundant "
        "with f17 and safely droppable (r=0.957). f6-f10 assumed to be incremental "
        "signal on top of f5, not a decomposition of it. Credit loss modeled as "
        "risk score x exposure (f11*log1p(f17)) as a proxy for expected loss, not "
        "an actual charge-off amount. Missing/zero values treated as legitimate "
        "zeros (e.g. f1=0 for pure transactors) rather than missing data, "
        "consistent with the earlier data-cleaning pass (missing_value_treatment_report.md)."
    ),
    "Validation Approach": (
        "(1) Component correlation check: normalized components mostly weakly "
        "correlated (<=0.14) on the revenue side, confirming distinct signal; "
        "expected/intentional correlations only for credit_loss-attrition (0.31) "
        "and benefit_cost-attrition (-0.33). (2) Top20% vs rest raw feature "
        "profile: top-ranked customers spend 1.7x more, revolve 3.1x more, but "
        "have 0.57x the risk score, 0.15x the churn calls, and 0.22x the "
        "collections calls of the rest -- matches real-world profitable-customer "
        "intuition. (3) Business-rule segment check (dormant/transactor/revolver/"
        "other, since EDA showed KMeans finds no natural clusters): after tuning, "
        "Top20% rate orders correctly as revolver (28.96%) > other (21.81%) > "
        "transactor (14.59%) > dormant (4.58%). (4) Top-1000 vs bottom-1000 spot "
        "check: bottom-1000 shows customers revolving under financial distress "
        "(6.5x population risk score, high collections) -- correctly penalized. "
        "(5) Stability check: recomputed Profit on two independent random 70% "
        "subsamples; Top20% membership Jaccard similarity = 0.9993 on overlapping "
        "rows, i.e. the ranking is driven by stable signal, not sampling noise."
    ),
    "Additional Notes (Optional)": (
        "Full derivation, calibration history (including the w2 interchange "
        "sensitivity sweep), and all sanity-check outputs are documented in "
        "PROGRESS_formula.md and formula_outputs/ (component_correlation.csv, "
        "top20_vs_rest_profile.csv, segment_crosstab.csv, stability_check.txt). "
        "Known open items for a v2 iteration: fee/breakage/reward_cost weights "
        "were set qualitatively rather than swept; f16's unusual left-skewed "
        "distribution wasn't specially handled; capped-value flags from "
        "DERIVED_FEATURES.md weren't incorporated. None of these affected the "
        "sanity checks passing in v1."
    ),
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--in", dest="in_path", default="submission_filled_v1.xlsx")
    parser.add_argument("--out", default=None, help="defaults to overwriting --in")
    args = parser.parse_args()
    out_path = args.out or args.in_path

    wb = load_workbook(args.in_path)
    ws = wb["Profitability Framework"]

    filled, missing = [], []
    for row in ws.iter_rows(min_row=2, max_row=ws.max_row):
        section_cell, response_cell = row[0], row[1]
        section = section_cell.value
        if section is None:
            continue
        if section in RESPONSES:
            response_cell.value = RESPONSES[section]
            filled.append(section)
        else:
            missing.append(section)

    wb.save(out_path)
    print(f"Wrote {out_path}")
    print(f"Filled sections: {filled}")
    if missing:
        print(f"No response mapped for: {missing}")


if __name__ == "__main__":
    main()
