from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter


def autofit(ws):
    for c in range(1, ws.max_column + 1):
        let = get_column_letter(c)
        mx = 10
        for r in range(1, ws.max_row + 1):
            v = ws.cell(row=r, column=c).value
            if v is not None:
                mx = max(mx, len(str(v)))
        ws.column_dimensions[let].width = min(mx + 4, 48)


def hdr_row(ws, r_num, titles):
    fill = PatternFill("solid", fgColor="1F4E78")
    fnt = Font(bold=True, color="FFFFFF", size=11)
    thin = Side(style="thin", color="BFBFBF")
    bdr = Border(left=thin, right=thin, top=thin, bottom=thin)

    for i, t in enumerate(titles, 1):
        c = ws.cell(row=r_num, column=i, value=t)
        c.fill = fill
        c.font = fnt
        c.border = bdr
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)


def make_report(out_path, master_items, audits, risk_data):
    wb = Workbook()
    thin = Side(style="thin", color="BFBFBF")
    bdr = Border(left=thin, right=thin, top=thin, bottom=thin)

    red_fill = PatternFill("solid", fgColor="FCE4D6")
    yel_fill = PatternFill("solid", fgColor="FFF2CC")
    grn_fill = PatternFill("solid", fgColor="E2EFDA")

    # Sheet 1: Executive_Summary
    s1 = wb.active
    s1.title = "Executive_Summary"
    s1["A1"] = "BidAudit CLI - Executive Tender Audit Summary"
    s1["A1"].font = Font(size=14, bold=True, color="1F4E78")

    hdr_row(s1, 3, [
        "Contractor", "Stated Total", "Corrected Total", "Math Errors",
        "Qty/Scope Issues", "Outlier Prices", "Front-Loading Index", "Front-Loading Status", "Risk Score (0-100)"
    ])

    ranked = sorted(risk_data["bidders"].values(), key=lambda x: x["corr_tot"])
    r = 4
    for b in ranked:
        vals = [
            b["name"], b["stated_tot"], b["corr_tot"], b["math_errs"],
            b["qty_errs"], b["outliers"], b["fl_index"], b["fl_flag"], b["risk_score"]
        ]
        for col, v in enumerate(vals, 1):
            c = s1.cell(row=r, column=col, value=v)
            c.border = bdr
            if col in (2, 3):
                c.number_format = "#,##0.00"
            if col == 8:
                c.fill = red_fill if "HIGH" in str(v) else (yel_fill if "MOD" in str(v) else grn_fill)
            if col == 9:
                c.fill = red_fill if v >= 50 else (yel_fill if v >= 20 else grn_fill)
                c.font = Font(bold=True)
        r += 1

    r += 2
    s1.cell(row=r, column=1, value="Procurement & Risk Advisory:").font = Font(bold=True, size=12)
    for tip in risk_data["advice"]:
        r += 1
        s1.cell(row=r, column=1, value=f"- {tip}")
    autofit(s1)


    # Sheet 2: Price_Comparison_Matrix
    s2 = wb.create_sheet("Price_Comparison_Matrix")
    s2["A1"] = "Item-by-Item Price Comparison Matrix"
    s2["A1"].font = Font(size=13, bold=True, color="1F4E78")

    bid_names = [a["bidder"] for a in audits]
    cols2 = ["Code", "Description", "Unit", "Master Qty", "Est. Rate", "Peer Median"]
    for bn in bid_names:
        cols2.extend([f"{bn} Rate", f"{bn} % vs Med", f"{bn} Status"])

    hdr_row(s2, 3, cols2)

    r2 = 4
    for row in risk_data["matrix"]:
        vals = [row["code"], row["desc"], row["unit"], row["qty"], row["est_rate"] or "-", row["median"]]
        for bn in bid_names:
            bi = row["bids"][bn]
            dev_pct = f"{bi['dev'] * 100:+.1f}%" if bi["dev"] is not None else "-"
            vals.extend([bi["rate"] if bi["rate"] is not None else "MISSING", dev_pct, bi["flag"]])

        for col, v in enumerate(vals, 1):
            c = s2.cell(row=r2, column=col, value=v)
            c.border = bdr
            if col in (4, 5, 6) and isinstance(v, (int, float)):
                c.number_format = "#,##0.00"
            if col > 6 and (col - 7) % 3 == 0 and isinstance(v, (int, float)):
                c.number_format = "#,##0.00"
            if col > 6 and (col - 7) % 3 == 2:
                if v == "ABNORMALLY_HIGH":
                    c.fill = red_fill
                elif v == "ABNORMALLY_LOW":
                    c.fill = yel_fill
                elif v == "MISSING":
                    c.fill = red_fill
                else:
                    c.fill = grn_fill
        r2 += 1
    autofit(s2)


    # Sheet 3: Math_&_Qty_Audit
    s3 = wb.create_sheet("Math_&_Qty_Audit")
    s3["A1"] = "Math, Missing Price & Quantity Audit Log"
    s3["A1"].font = Font(size=13, bold=True, color="1F4E78")
    hdr_row(s3, 3, ["Contractor", "Issue Type", "Excel Row", "Item", "Details"])

    all_iss = []
    for a in audits:
        all_iss.extend(a["issues"])

    if not all_iss:
        s3.cell(row=4, column=1, value="ALL CLEAN").fill = grn_fill
    else:
        for idx, iss in enumerate(all_iss, 4):
            vals = [iss["bidder"], iss["type"], iss["row"], iss["item"], iss["details"]]
            for col, v in enumerate(vals, 1):
                c = s3.cell(row=idx, column=col, value=v)
                c.border = bdr
                if col == 2:
                    c.fill = red_fill if v in ("MATH_ERROR", "OMITTED_ITEM", "MISSING_PRICE") else yel_fill
                    c.font = Font(bold=True)
    autofit(s3)


    # Sheet 4: Front_Loading_Analysis
    s4 = wb.create_sheet("Front_Loading_Analysis")
    s4["A1"] = "Construction Phase Cost & Front-Loading Analysis"
    s4["A1"].font = Font(size=13, bold=True, color="1F4E78")
    hdr_row(s4, 3, [
        "Contractor", "Early Works ($)", "Early %", "Mid Structure ($)", "Mid %",
        "Late Finishing ($)", "Late %", "Front-Loading Index", "Risk Flag"
    ])

    r4 = 4
    for bn, ph in risk_data["phases"].items():
        vals = [
            bn, ph["Early_Works"], ph["early_share"],
            ph["Mid_Structure"], ph["mid_share"],
            ph["Late_Finishing"], ph["late_share"],
            ph["fl_index"], ph["fl_flag"]
        ]
        for col, v in enumerate(vals, 1):
            c = s4.cell(row=r4, column=col, value=v)
            c.border = bdr
            if col in (2, 4, 6):
                c.number_format = "#,##0.00"
            elif col in (3, 5, 7):
                c.number_format = "0.0%"
            elif col == 9:
                c.fill = red_fill if "HIGH" in str(v) else (yel_fill if "MOD" in str(v) else grn_fill)
        r4 += 1

    autofit(s4)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(str(out_path))
    return out_path