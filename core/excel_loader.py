import openpyxl


def clean_num(val):
    if val is None or val == "":
        return None
    if isinstance(val, (int, float)):
        return float(val)
    txt = str(val).replace(",", "").replace("$", "").replace("EGP", "").strip()
    try:
        return float(txt)
    except Exception:
        return None


def guess_col_type(txt):
    s = str(txt).lower().strip()
    if not s:
        return None

    # check desc first before item code so "item description" doesnt break
    if "desc" in s or "particular" in s or "scope" in s or "work item" in s:
        return "desc"
    if "rate" in s or "price" in s:
        return "rate"
    if "total" in s or "amount" in s:
        return "total"
    if "qty" in s or "quant" in s or "qnty" in s:
        return "qty"
    if s == "unit" or "uom" in s:
        return "unit"
    if "phase" in s or "categ" in s or "stage" in s or "trade" in s:
        return "phase"
    if "code" in s or s in ("item", "no", "no.", "item no", "id", "#"):
        return "code"
    return None


def load_boq_excel(filepath):
    my_wb = openpyxl.load_workbook(str(filepath), data_only=True)
    ws = my_wb.active

    hdr_row = None
    col_map = {}

    for r in range(1, min(20, ws.max_row + 1)):
        tmp_map = {}
        for c in range(1, ws.max_column + 1):
            v = ws.cell(row=r, column=c).value
            if v is None:
                continue
            k = guess_col_type(v)
            if k and k not in tmp_map:
                tmp_map[k] = c

        if "desc" in tmp_map and ("qty" in tmp_map or "rate" in tmp_map):
            hdr_row = r
            col_map = tmp_map
            break

    if not hdr_row:
        raise ValueError(f"cant find header row in {filepath.name}, check column names")


    stuff = []
    for r in range(hdr_row + 1, ws.max_row + 1):
        desc_v = ws.cell(row=r, column=col_map["desc"]).value if "desc" in col_map else None
        code_v = ws.cell(row=r, column=col_map["code"]).value if "code" in col_map else None
        unit_v = ws.cell(row=r, column=col_map["unit"]).value if "unit" in col_map else None
        qty_v = clean_num(ws.cell(row=r, column=col_map["qty"]).value) if "qty" in col_map else None
        rate_v = clean_num(ws.cell(row=r, column=col_map["rate"]).value) if "rate" in col_map else None
        tot_v = clean_num(ws.cell(row=r, column=col_map["total"]).value) if "total" in col_map else None
        phase_v = ws.cell(row=r, column=col_map["phase"]).value if "phase" in col_map else None

        desc_str = str(desc_v).strip() if desc_v is not None else ""
        code_str = str(code_v).strip() if code_v is not None else ""

        if not desc_str and qty_v is None and rate_v is None:
            continue

        # skip summary total rows at the bottom
        low_d = desc_str.lower()
        if any(w in low_d for w in ("grand total", "total amount", "sub-total", "subtotal")) and qty_v is None:
            continue
        if low_d == "total" and qty_v is None:
            continue

        stuff.append({
            "row_num": r,
            "code": code_str,
            "desc": desc_str,
            "unit": str(unit_v).strip() if unit_v else "",
            "qty": qty_v,
            "rate": rate_v,
            "stated_tot": tot_v,
            "phase": str(phase_v).strip() if phase_v else "",
        })

    return {"file": filepath, "items": stuff}