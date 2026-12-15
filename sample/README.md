# Sample Data Cleaning & Audit Deliverables

This folder contains a standalone, reproducible sample of the multi-format data hygiene and quality audit pipeline (`audit_and_deliver.py`), along with a synthetic 30-row dataset generator (`generate_sample_kit.py`).

## What Is Included

* **`audit_and_deliver.py`**: Cleans and audits `.csv` or `.xlsx` tables non-destructively—validating emails and 10-digit phone numbers, enforcing custom named regex rules, normalizing text casing (one capital per word, uppercase-to-lowercase toggle, sentence case), computing numeric distribution diagnostics (skewness, excess kurtosis, IQR outliers, negative counts), and optionally loading results to Google BigQuery.
* **`generate_sample_kit.py`**: Generates the synthetic 30-row `client_leads_raw.csv` and `regex_rules.json` and runs `audit_and_deliver.py` to build all deliverables.
* **`client_leads_raw.csv` & `regex_rules.json`**: Synthetic messy input data and column-level regex rules (`^LD-\d{4}$` for `lead_id`).
* **`client_leads_report.xlsx`**: Two-tab Excel workbook (`Cleaned_Data` + `Audit_Summary`).
* **`client_leads_audit_report.pdf`**: Single-page executive data quality audit report.
* **`client_leads_audit_report.json`**: Machine-readable audit summary and distribution metrics.

## Regenerate Locally

```bash
pip install pandas numpy scipy openpyxl matplotlib
python3 generate_sample_kit.py
