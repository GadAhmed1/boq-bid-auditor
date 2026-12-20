def audit_bid(bid_name, master_items, bid_items, matches, extras):
    issues = []
    stated_tot = 0.0
    corr_tot = 0.0

    # check math on every single contractor row first
    for b in bid_items:
        q = b["qty"]
        r = b["rate"]
        st = b["stated_tot"]

        if st is not None:
            stated_tot += st

        if q is None or q <= 0:
            issues.append({
                "bidder": bid_name,
                "type": "INVALID_VALUE",
                "row": b["row_num"],
                "item": b["desc"],
                "details": f"bad or missing quantity ({q})",
            })

        if r is None or r <= 0:
            issues.append({
                "bidder": bid_name,
                "type": "MISSING_PRICE",
                "row": b["row_num"],
                "item": b["desc"],
                "details": f"blank/zero/negative unit rate ({r})",
            })

        if q is not None and r is not None and q > 0 and r > 0:
            exp = round(q * r, 2)
            corr_tot += exp
            if st is None or abs(st - exp) > 0.01:
                issues.append({
                    "bidder": bid_name,
                    "type": "MATH_ERROR",
                    "row": b["row_num"],
                    "item": b["desc"],
                    "details": f"stated={st}, expected={exp:.2f} (diff={round((st or 0) - exp, 2)})",
                })

    # check qty mismatch & omitted items against master boq
    for idx, m in enumerate(master_items):
        if idx not in matches:
            issues.append({
                "bidder": bid_name,
                "type": "OMITTED_ITEM",
                "row": "-",
                "item": f"{m['code']} {m['desc']}".strip(),
                "details": "missing from contractor bid!",
            })
            continue

        b = matches[idx]["bid"]
        if m["qty"] is not None and b["qty"] is not None:
            if abs(b["qty"] - m["qty"]) > 0.001:
                issues.append({
                    "bidder": bid_name,
                    "type": "QTY_MISMATCH",
                    "row": b["row_num"],
                    "item": m["desc"],
                    "details": f"bid qty={b['qty']} vs master qty={m['qty']}",
                })

    for ex in extras:
        issues.append({
            "bidder": bid_name,
            "type": "EXTRA_ITEM",
            "row": ex["row_num"],
            "item": ex["desc"],
            "details": "unrequested row added by contractor",
        })

    return {
        "bidder": bid_name,
        "stated_tot": round(stated_tot, 2),
        "corr_tot": round(corr_tot, 2),
        "issues": issues,
        "matches": matches,
    }