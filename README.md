# Amex Campus Challenge R1 - Churn Prediction Analysis

A comprehensive data science project for customer churn prediction in credit card portfolios, featuring exploratory data analysis, missing value treatment, and feature engineering.

## Project Structure

```
├── scripts/                          # Python scripts for data processing
│   ├── clean_missing.py             # Missing value treatment pipeline
│   └── eda.py                       # Exploratory Data Analysis
├── eda_outputs/                     # EDA outputs (CSVs and visualizations)
│   ├── feature_profile.csv          # Per-feature statistics
│   ├── correlation_matrix.csv       # Pearson correlations
│   ├── outlier_percentiles.csv      # Outlier analysis
│   ├── segment_clusters.csv         # Customer segmentation results
│   ├── correlation_focus.png        # Correlation heatmap
│   ├── histograms_log1p_monetary.png
│   ├── histograms_other.png
│   ├── boxplots_monetary.png
│   └── scatter_relationships.png
├── data_cleaned.csv                 # Cleaned and imputed dataset (generated)
├── requirements.txt                 # Python dependencies
├── ROADMAP.md                       # Project roadmap
├── FEATURE_REPORT.md                # Feature analysis report
├── DERIVED_FEATURES.md              # Feature engineering notes
├── PROGRESS_eda.md                  # EDA progress log
└── PROGRESS_missing_values.md       # Missing value treatment log
```

## Quick Start

### Prerequisites
- Python 3.8+
- pip

### Installation

1. Clone the repository:
```bash
git clone <your-repo-url>
cd amex_campus_challenge
```

2. Create and activate virtual environment:
```bash
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

### Running the Pipeline

1. **Data Cleaning** - Treat missing values:
```bash
python scripts/clean_missing.py
```
This reads the raw dataset and produces `data_cleaned.csv` with intelligent imputation strategies.

2. **Exploratory Data Analysis**:
```bash
python scripts/eda.py
```
Generates comprehensive statistics, correlation matrices, distributions, and customer segmentation analysis in `eda_outputs/`.

## Key Findings

### Missing Value Treatment Strategy
- **Rewards (f4, f21)**: Imputed 0 + flagged (~51% missing → "not enrolled")
- **Lend Line (f17, f18)**: Imputed 0 + flagged (~59% missing → "no product")
- **Spend Categories (f6-f10)**: Median imputed + flagged (~12% missing → reporting gap)
- **Premium Benefits (f13-f16)**: Imputed 0 + flagged (~2.7% missing → no product)
- **Email Data (f22, f23)**: Imputed 0 + flagged (~19-88% missing)
- **Low-missingness features (f5, f11, f12, f19, f20)**: Median imputed

### Customer Segmentation
KMeans (k=4) clustering on (revolve-to-limit ratio, log-spend, risk score) reveals natural customer segments beyond transactor/revolver/dormant labels.

### Key Correlations
- Spend (f5) vs Risk Score (f11): Analyzed for behavior patterns
- Revolve Balance (f1) vs Spend (f5): Relationship to customer engagement
- Rewards Balance (f4) vs Spend (f5): Program participation patterns

## Features

**23 Behavioral Features** (f1-f23):
- **Revolving Credit**: Avg revolve balance, revolve-to-limit ratio
- **Risk Metrics**: Avg risk score, cancellation calls (collection)
- **Rewards**: Points balance, redeemed points
- **Engagement**: Logins, lounge access, email opens/clicks
- **Spend Categories**: Total + breakdown (airline, entertainment, lodging, dining, other)
- **Credit Products**: Lend lines, charge cards, supplementary accounts
- **Benefits**: Airline credits, cab benefits, entertainment credits

**5 Indicator Flags** (generated):
- `has_rewards`: Enrolled in rewards program
- `has_lend_line`: Has lending products
- `has_category_detail`: Has spend category breakdown data
- `has_premium_benefits`: Has premium benefits access
- `has_email_data`: Email engagement tracked

## Files NOT Included

The following files are excluded from the repository (see `.gitignore`):
- `6a3eb196bc7a3_campus_challenge_r1_data.csv` - Raw dataset (too large)
- `6a3cb64c7cae4_campus_challenge_r1_submission_template.xlsx` - Submission template
- `.venv/` - Virtual environment
- Screenshots

## Documentation

- **[ROADMAP.md](ROADMAP.md)** - Project phases and timeline
- **[FEATURE_REPORT.md](FEATURE_REPORT.md)** - Detailed per-feature analysis
- **[DERIVED_FEATURES.md](DERIVED_FEATURES.md)** - Feature engineering insights
- **[PROGRESS_eda.md](PROGRESS_eda.md)** - EDA execution log
- **[PROGRESS_missing_values.md](PROGRESS_missing_values.md)** - Data cleaning log

## Next Steps

1. Feature scaling and encoding
2. Model selection and training
3. Cross-validation and hyperparameter tuning
4. Churn prediction evaluation

## Author

Tushar Saxena

## License

Academic - Amex Campus Challenge R1
