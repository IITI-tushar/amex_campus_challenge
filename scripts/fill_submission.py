"""
Fill the Amex Campus Challenge submission template with Top20 predictions
from profitability_scores_v1.csv.

Usage:
    python scripts/fill_submission.py [--template PATH] [--scores PATH] [--out PATH]

Defaults write to a new file (submission_filled.xlsx) so the original
template — which may still be open in LibreOffice/Excel — is left untouched.
"""
import argparse
import pandas as pd
from openpyxl import load_workbook


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--template",
        default="6a3cb64c7cae4_campus_challenge_r1_submission_template.xlsx",
    )
    parser.add_argument("--scores", default="profitability_scores_v1.csv")
    parser.add_argument("--out", default="submission_filled.xlsx")
    args = parser.parse_args()

    scores = pd.read_csv(args.scores)
    scores = scores.sort_values("id").reset_index(drop=True)

    wb = load_workbook(args.template)
    ws = wb["Predictions"]

    id_to_pred = dict(zip(scores["id"], scores["Profit"]))

    # Template has header in row 1 and ID values already present in col A.
    for row in ws.iter_rows(min_row=2, max_row=ws.max_row):
        id_cell, pred_cell = row[0], row[1]
        if id_cell.value is None:
            continue
        pred_cell.value = (id_to_pred[id_cell.value])

    wb.save(args.out)
    print(f"Wrote {args.out}")


if __name__ == "__main__":
    main()
