from pathlib import Path
import openpyxl
from openpyxl.styles import Font


def write_sheet(path, rows, banners=None, headers=None):
    wb = openpyxl.Workbook()
    ws = wb.active

    r = 1
    if banners:
        for b in banners:
            ws.cell(row=r, column=1, value=b).font = Font(bold=True, size=12)
            r += 1

    hdrs = headers or ["Item Code", "Description", "Unit", "Quantity", "Unit Rate", "Total Amount", "Phase"]
    for c, h in enumerate(hdrs, 1):
        ws.cell(row=r, column=c, value=h).font = Font(bold=True)
    r += 1

    for row in rows:
        for c, val in enumerate(row, 1):
            ws.cell(row=r, column=c, value=val)
        r += 1

    wb.save(str(path))


def build_samples(out_dir):
    out_dir.mkdir(parents=True, exist_ok=True)

    master = [
        ("IT-01", "Site Clearing & Bulk Excavation", "m3", 450, 120.0, 54000.0, "Early_Works"),
        ("IT-02", "Backfilling & Compaction", "m3", 300, 95.0, 28500.0, "Early_Works"),
        ("IT-03", "Plain Concrete Blinding", "m3", 45, 1800.0, 81000.0, "Early_Works"),
        ("IT-04", "Reinforced Concrete for Substructure Footings", "m3", 110, 4200.0, 462000.0, "Early_Works"),
        ("IT-05", "Reinforced Concrete Columns & Shear Walls", "m3", 85, 4800.0, 408000.0, "Mid_Structure"),
        ("IT-06", "Reinforced Concrete Beams & Slabs", "m3", 190, 4500.0, 855000.0, "Mid_Structure"),
        ("IT-07", "25cm Masonry Brick Walls", "m2", 620, 320.0, 198400.0, "Mid_Structure"),
        ("IT-08", "Substructure Bituminous Waterproofing", "m2", 280, 180.0, 50400.0, "Late_Finishing"),
        ("IT-09", "Cement Sand Wall Plastering", "m2", 1240, 110.0, 136400.0, "Late_Finishing"),
        ("IT-10", "Ceramic & Porcelain Floor Tiling", "m2", 540, 380.0, 205200.0, "Late_Finishing"),
        ("IT-11", "Interior & Exterior Acrylic Painting", "m2", 1350, 95.0, 128250.0, "Late_Finishing"),
        ("IT-12", "MEP Rough-In & First Fix Package", "ls", 1, 220000.0, 220000.0, "Late_Finishing"),
    ]
    write_sheet(out_dir / "master_boq.xlsx", master)

    # Alpha: clean benchmark bidder
    alpha = []
    for c, d, u, q, r, _, ph in master:
        nr = round(r * 1.02, 2)
        alpha.append((c, d, u, q, nr, round(q * nr, 2), ph))
    write_sheet(out_dir / "bid_Alpha.xlsx", alpha)

    # Beta: front-loaded trap + 2 math errors + 1 altered qty
    beta = []
    for c, d, u, q, r, _, ph in master:
        if ph == "Early_Works":
            nr = round(r * 2.50, 2)  # +150% inflated early works
        elif ph == "Late_Finishing":
            nr = round(r * 0.55, 2)  # -45% underpriced finishing
        else:
            nr = round(r * 0.90, 2)

        nq = q
        if c == "IT-06":
            nq = 160  # sneaky qty change (master is 190!)

        tot = round(nq * nr, 2)
        if c == "IT-02":
            tot = tot - 5000.0  # math error 1
        if c == "IT-09":
            tot = tot + 12500.0  # math error 2

        beta.append((c, d, u, nq, nr, tot, ph))
    write_sheet(out_dir / "bid_Beta.xlsx", beta)

    # Gamma: 2 top banners + reordered/renamed rows + 1 low outlier on waterproofing
    gamma_rows = [
        ("G-06", "RC Beams & Slabs", "m3", 190, 4550.0, round(190 * 4550.0, 2)),
        ("G-04", "RC Substructure Footings", "m3", 110, 4300.0, round(110 * 4300.0, 2)),
        ("G-01", "Site Clearing & Excavation", "m3", 450, 125.0, round(450 * 125.0, 2)),
        ("G-07", "25cm Brick Walls", "m2", 620, 330.0, round(620 * 330.0, 2)),
        ("G-08", "Bituminous Waterproofing", "m2", 280, 45.0, round(280 * 45.0, 2)),  # abnormally low!
        ("G-05", "RC Columns & Shear Walls", "m3", 85, 4900.0, round(85 * 4900.0, 2)),
        ("G-02", "Backfilling & Compaction", "m3", 300, 100.0, round(300 * 100.0, 2)),
        ("G-03", "Plain Concrete Blinding", "m3", 45, 1850.0, round(45 * 1850.0, 2)),
        ("G-10", "Ceramic Floor Tiling", "m2", 540, 390.0, round(540 * 390.0, 2)),
        ("G-09", "Wall Plastering", "m2", 1240, 115.0, round(1240 * 115.0, 2)),
        ("G-12", "MEP Rough-In Package", "ls", 1, 225000.0, 225000.0),
        ("G-11", "Interior & Exterior Painting", "m2", 1350, 98.0, round(1350 * 98.0, 2)),
    ]
    write_sheet(
        out_dir / "bid_Gamma.xlsx",
        gamma_rows,
        banners=["GAMMA GENERAL CONTRACTING LLC", "TENDER BID SUBMISSION - REV 01"],
        headers=["Code", "Work Description", "UOM", "Qty", "Rate", "Amount"],
    )

    return out_dir