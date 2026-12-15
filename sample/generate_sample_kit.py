#!/usr/bin/env python3
import csv
import json
import subprocess
import sys
from pathlib import Path


def build_synthetic_leads_csv(csv_path: Path) -> None:
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    headers = [
        "lead_id",
        "full_name",
        "email",
        "phone",
        "city",
        "notes",
        "deal_value",
    ]

    rows = [
        ["LD-1001", "ARJUN SHARMA", "arjun.sharma@example.com", "+91-9876543210", "BENGALURU", "REQUESTED DEMO FOR RETAIL CATALOG CLEANUP.", 45000],
        ["LD-1002", "priya nair", "priya.nair@domain.org", "09123456789", "kochi", "interested in monthly csv validation.", 32000],
        ["LD-1003", "Rohan   Verma", "rohan.verma@@badmail.com", "9811122233", "New Delhi", "email has double @ symbol; needs follow up.", 28000],
        ["LD-1004", "SNEHA PATEL", "sneha.patel@company.in", "+91 99887 76655", "AHMEDABAD", "LOOKING FOR EXCEL TO BIGQUERY PIPELINE.", 52000],
        ["LD-1005", "Vikram Das", "vikram.das@enterprise.co", "12345", "Cuttack", "short phone number flagged by audit.", 19500],
        ["LD-1006", "ananya roy", "ananya.roy@startup.io", "9830011223", "KOLKATA", "needs duplicate removal across 3 exports.", 41000],
        ["LD-1007", "KARTHIK REDDY", "karthik_reddy@tech.in", "+919845012345", "hyderabad", "WANTS REGEX CHECKS ON SKU AND PINCODE.", 60000],
        ["LD-1008", "Meera Joshi", "meera.joshi@invalid", "9820098200", "Mumbai", "missing top level domain in email.", 37500],
        ["LD-1009", "SURESH MENON", "suresh.menon@logistics.in", "09447012345", "THIRUVANANTHAPURAM", "FLEET DATA HAS MIXED CASING.", 48000],
        ["LD-1010", "Divya Kulkarni", "divya.k@agency.com", "9765432109", "Pune", "standard onboarding lead.", 35000],
        ["BAD-11", "Amitabh Sen", "amitabh.sen@media.org", "9831098310", "Kolkata", "non-standard lead_id prefix caught by regex.", 29000],
        ["LD-1012", "NEHA GUPTA", "neha.gupta@retail.in", "+91-9810098100", "GURUGRAM", "HIGH PRIORITY E-COMMERCE AUDIT.", 55000],
        ["LD-1013", "Prakash Panda", "prakash.panda@odisha.org", "9437011223", "Bhubaneswar", "requires 1-page pdf summary for management.", 42000],
        ["LD-1014", "kavita rao", "kavita.rao@health.co.in", "9880098800", "BENGALURU", "clinic patient export hygiene.", 39000],
        ["LD-1015", "MANISH TIWARI", "manish.tiwari@", "9935099350", "LUCKNOW", "INCOMPLETE EMAIL DOMAIN.", 26000],
        ["LD-1016", "Swati Mishra", "swati.mishra@finserv.in", "+91 98230 11223", "Nagpur", "negative refund entry in deal_value.", -12500],
        ["LD-1017", "Deepak Choudhury", "deepak.c@exports.com", "9874012345", "Howrah", "invoice formatting audit.", 44000],
        ["LD-1018", "POOJA DESHMUKH", "pooja.d@studio.in", "09822098220", "PUNE", "CREATIVE AGENCY CRM CLEANUP.", 31000],
        ["LD-1019", "Rajeshwari Iyer", "r.iyer@consulting.in", "9840098400", "Chennai", "quarterly audit retainer inquiry.", 47000],
        ["LD-1020", "Tushar Bansal", "tushar.bansal@wholesale.in", "", "Jaipur", "missing phone number row.", 33000],
        ["LD-1021", "NANDINI BOSE", "nandini.bose@edtech.in", "+919836098360", "KOLKATA", "STUDENT ENROLLMENT CSV DEDUPLICATION.", 50000],
        ["LD-1022", "Harishankar Mohanty", "h.mohanty@agro.co.in", "9438094380", "Cuttack", "supplier master list validation.", 36500],
        ["LD-1023", "Shruti Hegde", "shruti.hegde@saas.io", "9900099000", "Bengaluru", "enterprise annual contract outlier.", 485000],
        ["LD-1024", "ABHISHEK JAIN", "abhishek.jain@traders.in", "9829098290", "INDORE", "INVENTORY SKU NORMALIZATION.", 40500],
        ["LD-1025", "Pallavi Chatterjee", "pallavi c@mail.com", "9830198301", "Durgapur", "space inside email address.", 27500],
        ["LD-1026", "Gautam Nayak", "gautam.nayak@infra.in", "+91-9437194371", "Rourkela", "vendor compliance check.", 43000],
        ["LD-1027", "ANITA KUMARI", "anita.kumari@ngo.org", "9934099340", "PATNA", "DONOR DATABASE STANDARDIZATION.", 34000],
        ["LD-1028", "Siddharth Malhotra", "sid.malhotra@auto.in", "9811598115", "Noida", "dealer lead sheet audit.", 46000],
        ["LD-1029", "Rashmi Prabha", "rashmi.prabha@textiles.in", "09439094390", "Sambalpur", "export buyer directory cleanup.", 38500],
        ["LD-1030", "VIVEK AGARWAL", "vivek.agarwal@pharma.in", "+91 98311 22334", "KOLKATA", "DISTRIBUTOR MASTER AUDIT.", 51000],
    ]

    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(headers)
        writer.writerows(rows)


def main() -> None:
    samples_dir = Path(__file__).resolve().parent
    samples_dir.mkdir(parents=True, exist_ok=True)

    raw_csv = samples_dir / "client_leads_raw.csv"
    rules_json = samples_dir / "regex_rules.json"

    build_synthetic_leads_csv(raw_csv)

    rules_payload = {
        "lead_id": {
            "lead_id_format": r"^LD-\d{4}$"
        }
    }
    rules_json.write_text(json.dumps(rules_payload, indent=2), encoding="utf-8")

    audit_script = Path(__file__).resolve().parent / "audit_and_deliver.py"
    cmd = [
        sys.executable,
        str(audit_script),
        "--input", str(raw_csv),
        "--name", "client_leads",
        "--out-dir", str(samples_dir),
        "--email-col", "email",
        "--phone-col", "phone",
        "--regex-rules-json", str(rules_json),
        "--word-cap-cols", "full_name", "city",
        "--sentence-case-cols", "notes",
        "--numeric-cols", "deal_value",
    ]
    subprocess.run(cmd, check=True)
    print("\nSample kit ready inside ./samples/:")
    for p in sorted(samples_dir.iterdir()):
        print(f"  - {p}")


if __name__ == "__main__":
    main()
