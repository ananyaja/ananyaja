from pathlib import Path
import pandas as pd
import matplotlib.pyplot as plt

sample_dir = Path(".")  # adjust if your CSVs live in a subfolder like "sample"
supply = pd.read_csv(sample_dir / "supply.csv")
demand = pd.read_csv(sample_dir / "demand.csv")

# Deterministic quarantine rules (no silent drops)
bad_qty = supply["qty_kg"].fillna(0) <= 0
bad_date = pd.to_datetime(supply["harvest_date"], errors="coerce").isna()
quarantine_mask = bad_qty | bad_date

valid_supply = supply[~quarantine_mask]
quarantined_supply = supply[quarantine_mask]
matched_crops = set(valid_supply["crop"]).intersection(set(demand["crop"]))

counts = {
    "Supply Input": len(supply),
    "Passed Cleaning": len(valid_supply),
    "Quarantined": len(quarantined_supply),
    "Matched Crops": len(matched_crops),
}

fig, ax = plt.subplots(figsize=(7.5, 3.8))
labels = list(counts.keys())
values = list(counts.values())

bars = ax.barh(labels[::-1], values[::-1])
ax.set_title("Deterministic Audit Summary — Sample Reconciliation")
ax.set_xlabel("Records / Crops")
ax.set_xlim(0, max(values) + 1.5)
ax.bar_label(bars, padding=4)
ax.grid(axis="x", linestyle="--", alpha=0.4)
ax.set_axisbelow(True)

out_path = sample_dir / "audit_summary.png"
fig.savefig(out_path, dpi=250, bbox_inches="tight", pad_inches=0.15)
plt.close(fig)
print(f"Saved {out_path.resolve()}")