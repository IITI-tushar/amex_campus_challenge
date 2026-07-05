# Derived Feature Ideas (not yet implemented)

Candidate ratios/composites to build once the profitability formula work starts.
Listed here per EDA findings in `FEATURE_REPORT.md` — nothing below is coded yet.

## Utilization / exposure
- `revolve_util = f1 / f17` (or `/f18`) — revolve balance relative to lend line.
  Guard divide-by-zero for the 58.5% with `has_lend_line == 0` (define as 0, not
  NaN, for that group — no exposure means no utilization).
- `revolve_util_capped` — same, but clipped at some sane ceiling (e.g. 3x) since
  f1 and f17 are independently top-coded and their ratio can spike artificially
  when one side is capped and the other isn't.

## Spend structure
- `spend_per_login = f5 / f12` — engagement-adjusted spend.
- `category_spend_share_i = f{6..10} / f5` for each category — what fraction of
  wallet is airline/other/entertainment/lodging/dining. Note f6:f10 don't sum to
  f5 (corr ~0.10, see report) so these shares won't sum to 1 — treat as
  independent intensity signals, not a partition.
- `spend_per_active_card = f5 / f20`.

## Rewards economics
- `redemption_rate = f21 / f4` — realized cost vs unredeemed liability. Guard
  `has_rewards == 0` (define as 0, not NaN).
- `breakage = f4 - f21` — already in the v0 formula as unredeemed points
  (revenue-side breakage); worth also tracking as a standalone feature for
  segment sanity checks.

## Benefit utilization
- `benefit_intensity = (f13 + f14 + f15 + f16_normalized) / spend_or_tenure_proxy`
  — total premium benefit usage relative to how much the customer is worth
  (spend). High benefit use + low spend is the "expensive benefit-only user"
  pattern the roadmap warns about checking for in the top-1000 sanity check.
- `lounge_per_login = f13 / f12` — benefit usage relative to engagement, as a
  cheap proxy for "uses the card for benefits but isn't otherwise active."

## Risk-adjusted
- `risk_adjusted_exposure = f11 * (f17 or f18)` — this is already the cost-term
  in the v0 formula (Section 3 of ROADMAP.md); confirm f17 vs f18 choice (they
  correlate at 0.957, so pick one, likely f17 as "total" vs f18 "consumer-only").
- `distress_score = f2 + 2*f3` — already in v0 formula; given f3-f11 correlation
  (r=0.58), consider whether this double-counts risk score if both are cost
  terms — may need a smaller weight on f3 than a naive sum implies.

## Engagement composite
- `engagement_score = w*f12 + w*f22 + w*f23` (z-scored/log first) — per roadmap
  guidance to fold sparse f23 (87.8% missing/zero) into a composite rather than
  weighting alone.
- `email_ctr = f23 / f22` — click-through rate, guard `has_email_data == 0` and
  `f22 == 0` (define as 0).

## Capping / censoring flags (new, from EDA finding 1)
For each top-coded feature (f1, f4, f6, f8, f9, f11, f17, f18, f21 — all have
>1% of rows exactly at max, see `FEATURE_REPORT.md` outlier section), consider a
binary `f{n}_is_capped` flag marking rows at the ceiling. These rows have
understated true values; a model or formula that treats the cap as an exact
number will systematically underrate the heaviest users in that dimension.

## Segment labels (business-rule, not unsupervised — per EDA finding 7)
KMeans didn't find natural transactor/revolver/dormant clusters (dominated by
spend magnitude only). Define segments by threshold instead, e.g.:
- `transactor`: `f1 == 0` (no revolve) and `f5 > median`
- `revolver`: `f1 > 0` and `revolve_util > some_threshold`
- `dormant`: `f5 < low_threshold` and `f12 < low_threshold`
Use these as sanity-check buckets in Step 3/4 of the roadmap, not as model inputs
discovered from clustering.
