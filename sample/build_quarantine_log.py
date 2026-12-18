from pathlib import Path
import pandas as pd

sample_dir = Path("sample")  # or Path(".") if you run it from inside sample/
supply = pd.read_csv(sample_dir / "supply.csv")

bad_qty = supply["qty_kg"].fillna(0) <= 0
bad_date = pd.to_datetime(supply["harvest_date"], errors="coerce").isna()
quarantine_mask = bad_qty | bad_date

quarantined_supply = supply[quarantine_mask].copy()
quarantined_supply["quarantine_reason"] = ""
quarantined_supply.loc[bad_qty, "quarantine_reason"] += "non_positive_qty;"
quarantined_supply.loc[bad_date, "quarantine_reason"] += "invalid_harvest_date;"
quarantined_supply["quarantine_reason"] = quarantined_supply["quarantine_reason"].str.strip(";")

quarantined_supply.to_csv(sample_dir / "quarantine_log.csv", index=False)
print(quarantined_supply[["lot_id", "crop", "qty_kg", "harvest_date", "quarantine_reason"]])