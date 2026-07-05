# Missing Value Treatment Report

```
Loaded 500,000 rows, 24 columns
Total missing cells before treatment: 2,317,105
f18/f17 median ratio (from 190,556 complete rows): 0.9902
f18-only missing (f17 present): 17,190 rows -> ratio-imputed
f6: median impute = 4022.77 (115,698 rows)
f7: median impute = 14396.27 (115,698 rows)
f8: median impute = 303.99 (115,698 rows)
f9: median impute = 264.75 (115,698 rows)
f10: median impute = 1801.80 (115,698 rows)
f5: median impute = 2165.8508 (6,340 rows)
f11: median impute = 0.0006 (2,510 rows)
f12: median impute = 19.0000 (25,005 rows)
f19: median impute = 2.0000 (22 rows)
f20: median impute = 1.0000 (101 rows)

Total missing cells after treatment: 0

Flag prevalence:
  has_rewards: 48.55% = 1 (242,772 rows)
  has_lend_line: 41.55% = 1 (207,746 rows)
  has_category_detail: 76.86% = 1 (384,302 rows)
  has_premium_benefits: 97.26% = 1 (486,284 rows)
  has_email_data: 81.07% = 1 (405,346 rows)

Saved cleaned dataset -> data_cleaned.csv (500,000 rows x 29 cols)
```
