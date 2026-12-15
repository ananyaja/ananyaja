#!/usr/bin/env python3
import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import kurtosis, skew

PROJECT_ID = "industrial-gist-325210"
BQ_LOCATION = "asia-south1"
BQ_DATASET = "data_quality_audit"

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")


def load_input_table(input_path: Path, sheet_name: str | int | None = 0) -> pd.DataFrame:
    if not input_path.exists():
        raise FileNotFoundError(f"Input file not found: {input_path}")
    if input_path.stat().st_size == 0:
        raise ValueError(f"Input file is empty (0 bytes): {input_path}")

    suffix = input_path.suffix.lower()
    if suffix == ".csv":
        df = pd.read_csv(input_path)
    elif suffix in {".xlsx", ".xls"}:
        df = pd.read_excel(input_path, sheet_name=sheet_name)
    else:
        raise ValueError(f"Unsupported file type '{suffix}'. Use .csv or .xlsx")

    if df.empty or len(df.columns) == 0:
        raise ValueError(f"Loaded table has no rows or columns: {input_path}")
    if len(df.columns) == 1 and "404: Not Found" in str(df.columns[0]):
        raise ValueError(f"File appears to contain a 404 HTML/text error instead of data: {input_path}")

    return df


def load_custom_regex_rules(rules_path: str | None) -> dict[str, dict[str, str]]:
    if not rules_path:
        return {}
    path = Path(rules_path)
    if not path.exists():
        raise FileNotFoundError(f"Regex rules JSON file not found: {path}")

    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Custom regex rules JSON must be an object mapping column names to rule objects.")

    validated: dict[str, dict[str, str]] = {}
    for col_name, rules in data.items():
        if not isinstance(rules, dict):
            raise ValueError(f"Rules for column '{col_name}' must be a JSON object of {{rule_name: pattern}}.")
        validated[str(col_name)] = {}
        for rule_name, pattern in rules.items():
            if not isinstance(pattern, str):
                raise ValueError(f"Pattern for '{col_name}.{rule_name}' must be a string.")
            re.compile(pattern)
            safe_name = re.sub(r"[^A-Za-z0-9_]+", "_", str(rule_name)).strip("_").lower()
            if not safe_name:
                raise ValueError(f"Invalid rule name '{rule_name}' on column '{col_name}'.")
            validated[str(col_name)][safe_name] = pattern

    return validated


def normalize_phone(val) -> str:
    if not isinstance(val, str) or not val.strip():
        return ""
    digits = re.sub(r"\D", "", val)
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    return digits if len(digits) == 10 else ""


def toggle_caps_to_lower(text: str) -> str:
    return "".join(ch.lower() if ch.isupper() else ch for ch in text)


def one_cap_per_word(text: str) -> str:
    words = re.sub(r"\s+", " ", text.strip()).split(" ")
    return " ".join(w[:1].upper() + w[1:].lower() for w in words if w)


def to_sentence_case(text: str) -> str:
    cleaned = re.sub(r"\s+", " ", text.strip())
    if not cleaned:
        return ""
    parts = re.split(r"([.!?]\s+)", cleaned.lower())
    return "".join(p.capitalize() if i % 2 == 0 else p for i, p in enumerate(parts))


def numeric_diagnostics(series: pd.Series) -> dict:
    s = pd.to_numeric(series, errors="coerce").dropna()
    if len(s) < 4:
        return {"count": int(len(s)), "note": "Too few non-null numeric values"}

    q1 = float(s.quantile(0.25))
    q3 = float(s.quantile(0.75))
    iqr = q3 - q1
    lower_fence = q1 - 1.5 * iqr
    upper_fence = q3 + 1.5 * iqr
    outliers = s[(s < lower_fence) | (s > upper_fence)]
    std_val = float(s.std(ddof=1))

    return {
        "count": int(len(s)),
        "mean": round(float(s.mean()), 4),
        "median": round(float(s.median()), 4),
        "std": round(std_val, 4),
        "skewness": round(float(skew(s, bias=False)), 4) if std_val > 0 else 0.0,
        "excess_kurtosis": round(float(kurtosis(s, fisher=True, bias=False)), 4) if std_val > 0 else 0.0,
        "q1": round(q1, 4),
        "q3": round(q3, 4),
        "iqr": round(iqr, 4),
        "iqr_lower_fence": round(lower_fence, 4),
        "iqr_upper_fence": round(upper_fence, 4),
        "iqr_outlier_count": int(len(outliers)),
        "negative_count": int((s < 0).sum()),
    }


def run_audit(
    df: pd.DataFrame,
    cfg: dict,
    custom_rules: dict[str, dict[str, str]] | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    df = df.copy()
    name = cfg["name"]
    custom_rules = custom_rules or {}
    report = {
        "dataset": name,
        "audited_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "initial_rows": int(len(df)),
        "initial_columns": int(len(df.columns)),
        "text_flags": {},
        "custom_regex_flags": {},
        "numeric_diagnostics": {},
    }
    summary_rows = []

    email_col = cfg.get("email_col")
    if email_col and email_col in df.columns:
        s_email = df[email_col].fillna("").astype(str).str.strip()
        df["flag_invalid_email"] = ~s_email.str.match(EMAIL_RE)
        df["email_clean"] = s_email.str.lower()
        cnt = int(df["flag_invalid_email"].sum())
        report["text_flags"]["invalid_email_count"] = cnt
        summary_rows.append({"category": "Regex / Validation", "field_or_rule": email_col, "metric": "invalid_email_count", "value": cnt})

    phone_col = cfg.get("phone_col")
    if phone_col and phone_col in df.columns:
        s_phone = df[phone_col].fillna("").astype(str)
        df["phone_10digit"] = s_phone.apply(normalize_phone)
        df["flag_invalid_phone"] = df["phone_10digit"] == ""
        cnt = int(df["flag_invalid_phone"].sum())
        report["text_flags"]["invalid_phone_count"] = cnt
        summary_rows.append({"category": "Regex / Validation", "field_or_rule": phone_col, "metric": "invalid_phone_count", "value": cnt})

    for col_name, rules in custom_rules.items():
        if col_name not in df.columns:
            continue
        col_series = df[col_name].fillna("").astype(str).str.strip()
        non_empty_mask = col_series != ""
        for rule_name, pattern in rules.items():
            compiled = re.compile(pattern)
            flag_col = f"flag_invalid_{rule_name}"
            matches = col_series.apply(lambda x: bool(compiled.match(x)))
            df[flag_col] = non_empty_mask & (~matches)
            cnt = int(df[flag_col].sum())
            report["custom_regex_flags"][f"{col_name}.{flag_col}"] = cnt
            summary_rows.append({
                "category": "Custom Regex",
                "field_or_rule": f"{col_name}:{rule_name}",
                "metric": f"{flag_col}_count",
                "value": cnt,
            })

    for col in cfg.get("word_cap_cols", []):
        if col in df.columns:
            raw_s = df[col].fillna("").astype(str)
            df[f"flag_all_caps_{col}"] = raw_s.apply(lambda x: x.isupper() and len(re.sub(r"[^A-Za-z]", "", x)) > 1)
            df[f"{col}_word_cap"] = raw_s.apply(one_cap_per_word)
            df[f"{col}_caps_to_lower"] = raw_s.apply(toggle_caps_to_lower)
            cnt = int(df[f"flag_all_caps_{col}"].sum())
            report["text_flags"][f"all_caps_{col}"] = cnt
            summary_rows.append({"category": "Casing Flag", "field_or_rule": col, "metric": "all_caps_rows", "value": cnt})

    for col in cfg.get("sentence_case_cols", []):
        if col in df.columns:
            raw_s = df[col].fillna("").astype(str)
            df[f"{col}_sentence_case"] = raw_s.apply(to_sentence_case)

    for num_col in cfg.get("numeric_cols", []):
        if num_col in df.columns:
            diag = numeric_diagnostics(df[num_col])
            report["numeric_diagnostics"][num_col] = diag
            for k, v in diag.items():
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    summary_rows.append({"category": "Numeric Distribution", "field_or_rule": num_col, "metric": k, "value": v})

    if not summary_rows:
        summary_rows.append({"category": "Overview", "field_or_rule": "dataset", "metric": "row_count", "value": int(len(df))})

    summary_df = pd.DataFrame(summary_rows)
    return df, summary_df, report


def write_two_tab_excel(cleaned_df: pd.DataFrame, summary_df: pd.DataFrame, excel_path: Path) -> None:
    excel_path.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(excel_path, engine="openpyxl") as writer:
        cleaned_df.to_excel(writer, sheet_name="Cleaned_Data", index=False)
        summary_df.to_excel(writer, sheet_name="Audit_Summary", index=False)


def write_one_page_pdf(report: dict, summary_df: pd.DataFrame, pdf_path: Path) -> None:
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    fig = plt.figure(figsize=(8.27, 11.69))
    fig.patch.set_facecolor("white")

    ax_top = fig.add_axes([0.06, 0.70, 0.88, 0.24])
    ax_top.axis("off")

    lines = [
        f"Data Quality Audit Report — {report['dataset']}",
        f"Generated: {report['audited_at_utc']}   |   Rows: {report['initial_rows']:,}   |   Columns: {report['initial_columns']}",
        "",
        "Key Flags & Anomalies:",
    ]
    all_flags = {**report.get("text_flags", {}), **report.get("custom_regex_flags", {})}
    if all_flags:
        for k, v in all_flags.items():
            lines.append(f"  - {k}: {v:,}")
    else:
        lines.append("  - No text or custom regex validation flags triggered.")

    for col_name, diag in report.get("numeric_diagnostics", {}).items():
        if "skewness" in diag:
            lines.append(
                f"  - {col_name}: mean={diag['mean']}, median={diag['median']}, "
                f"skew={diag['skewness']}, excess_kurt={diag['excess_kurtosis']}, "
                f"IQR_outliers={diag['iqr_outlier_count']}, negatives={diag['negative_count']}"
            )

    ax_top.text(0.0, 0.96, "\n".join(lines), va="top", ha="left", fontsize=9.5, family="monospace")

    ax_tbl = fig.add_axes([0.06, 0.08, 0.88, 0.58])
    ax_tbl.axis("off")
    display_df = summary_df.head(24).copy()
    tbl = ax_tbl.table(
        cellText=display_df.values,
        colLabels=display_df.columns,
        loc="upper center",
        cellLoc="left",
        colWidths=[0.24, 0.26, 0.28, 0.22],
    )
    tbl.auto_set_font_size(False)
    tbl.set_fontsize(8.0)
    tbl.scale(1.0, 1.25)

    fig.savefig(pdf_path, format="pdf")
    plt.close(fig)


def upload_to_bigquery(cleaned_df: pd.DataFrame, summary_df: pd.DataFrame, dataset_name: str) -> None:
    from google.cloud import bigquery

    client = bigquery.Client(project=PROJECT_ID, location=BQ_LOCATION)
    ds_ref = f"{PROJECT_ID}.{BQ_DATASET}"
    ds_obj = bigquery.Dataset(ds_ref)
    ds_obj.location = BQ_LOCATION
    client.create_dataset(ds_obj, exists_ok=True)

    upload_df = cleaned_df.copy()
    for col in upload_df.select_dtypes(include=["object", "string"]).columns:
        upload_df[col] = upload_df[col].fillna("").astype(str)

    job_cfg = bigquery.LoadJobConfig(write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE)
    cleaned_table_id = f"{ds_ref}.cleaned_{dataset_name}"
    summary_table_id = f"{ds_ref}.audit_summary_{dataset_name}"

    client.load_table_from_dataframe(upload_df, cleaned_table_id, job_config=job_cfg).result()
    client.load_table_from_dataframe(summary_df, summary_table_id, job_config=job_cfg).result()
    print(f"Uploaded: {cleaned_table_id} and {summary_table_id}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Multi-format CSV/XLSX data audit with custom regex, Excel, PDF, and BigQuery export.")
    parser.add_argument("--input", required=True, help="Path to input .csv or .xlsx file")
    parser.add_argument("--name", default="audited_dataset", help="Output base name")
    parser.add_argument("--out-dir", default="audit_outputs", help="Output folder")
    parser.add_argument("--sheet", default="0", help="Excel sheet name or index (default: 0)")
    parser.add_argument("--email-col", default=None)
    parser.add_argument("--phone-col", default=None)
    parser.add_argument("--regex-rules-json", default=None, help="Path to JSON file defining custom named regex rules per column")
    parser.add_argument("--word-cap-cols", nargs="*", default=[])
    parser.add_argument("--sentence-case-cols", nargs="*", default=[])
    parser.add_argument("--numeric-cols", nargs="*", default=[])
    parser.add_argument("--upload-bq", action="store_true", help="Upload Cleaned_Data and Audit_Summary to BigQuery")
    args = parser.parse_args()

    sheet_arg: str | int = int(args.sheet) if args.sheet.isdigit() else args.sheet
    df = load_input_table(Path(args.input), sheet_name=sheet_arg)
    custom_rules = load_custom_regex_rules(args.regex_rules_json)

    cfg = {
        "name": args.name,
        "email_col": args.email_col,
        "phone_col": args.phone_col,
        "word_cap_cols": args.word_cap_cols,
        "sentence_case_cols": args.sentence_case_cols,
        "numeric_cols": args.numeric_cols,
    }

    cleaned_df, summary_df, report = run_audit(df, cfg, custom_rules=custom_rules)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    excel_path = out_dir / f"{args.name}_report.xlsx"
    pdf_path = out_dir / f"{args.name}_audit_report.pdf"
    json_path = out_dir / f"{args.name}_audit_report.json"

    write_two_tab_excel(cleaned_df, summary_df, excel_path)
    write_one_page_pdf(report, summary_df, pdf_path)
    json_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    print(f"Wrote Excel (2 tabs): {excel_path}")
    print(f"Wrote 1-page PDF:     {pdf_path}")
    print(f"Wrote JSON summary:   {json_path}")

    if args.upload_bq:
        upload_to_bigquery(cleaned_df, summary_df, args.name)


if __name__ == "__main__":
    main()
