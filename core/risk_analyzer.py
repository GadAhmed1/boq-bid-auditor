import os
from typing import List
import numpy as np
from dotenv import load_dotenv
from pydantic import BaseModel

load_dotenv()


class AdviceOut(BaseModel):
    tips: List[str]


def guess_phase(item):
    p = (item.get("phase") or "").strip()
    if p in ("Early_Works", "Mid_Structure", "Late_Finishing"):
        return p

    txt = (p + " " + item.get("desc", "")).lower()

    if any(k in txt for k in ("excav", "earth", "backfill", "footing", "foundat", "substruct", "blind", "piling", "site clear")):
        return "Early_Works"
    if any(k in txt for k in ("paint", "tile", "tiling", "ceramic", "plaster", "waterproof", "mep", "electr", "plumb", "finish", "door", "window")):
        return "Late_Finishing"
    return "Mid_Structure"


def get_ai_advice(summary_dict, offline=False):
    key = os.getenv("GEMINI_API_KEY", "").strip()
    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()

    if not offline and key and key != "put_ur_key_here":
        try:
            from google import genai
            client = genai.Client(api_key=key)
            prompt = (
                "You are a senior construction contracts & cost engineer.\n"
                "Based ONLY on this tender audit summary, give 3 to 5 sharp procurement tips "
                "(who is the real lowest qualified bidder, cash-flow front-loading traps, negotiation points):\n"
                f"{summary_dict}"
            )
            resp = client.models.generate_content(
                model=model,
                contents=prompt,
                config={"response_mime_type": "application/json", "response_schema": AdviceOut},
            )
            parsed = resp.parsed or AdviceOut.model_validate_json(resp.text)
            if parsed and parsed.tips:
                return parsed.tips
        except Exception:
            pass

    # fallback tips if offline
    tips = []
    ranked = sorted(summary_dict["bidders"], key=lambda x: x["corr_tot"])
    if ranked:
        safe = [x for x in ranked if x["risk_score"] < 40]
        pick = safe[0] if safe else ranked[0]
        tips.append(f"Lowest qualified/safer pick looks like {pick['name']} (Corrected: {pick['corr_tot']:,.2f}, Risk: {pick['risk_score']}/100).")

    for b in summary_dict["bidders"]:
        if b["fl_flag"] == "HIGH_FRONT_LOADING_RISK":
            tips.append(f"Watch out for {b['name']}: heavy front-loading ({b['fl_index']:.2f}x early works). Request rate rebalancing or extra retention.")
        if b["math_errs"] > 0 or b["qty_errs"] > 0:
            tips.append(f"Send formal clarification to {b['name']} for {b['math_errs']} math error(s) and {b['qty_errs']} qty change(s).")

    tips.append("Check abnormally low rates before award - contractor might cut corners or claim variations later.")
    return tips[:5]


def analyze_risks(master_items, audits, high_th=0.35, low_th=-0.30, offline=False):
    matrix = []
    outliers = []
    bid_names = [a["bidder"] for a in audits]

    # 1. item by item stats & outliers
    for idx, m in enumerate(master_items):
        rates = []
        row_info = {
            "code": m["code"],
            "desc": m["desc"],
            "unit": m["unit"],
            "qty": m["qty"],
            "est_rate": m["rate"],
            "phase": guess_phase(m),
            "bids": {},
        }

        for a in audits:
            mt = a["matches"].get(idx)
            if mt and mt["bid"]["rate"] is not None:
                rates.append(mt["bid"]["rate"])

        med = float(np.median(rates)) if rates else 0.0
        avg = float(np.mean(rates)) if rates else 0.0
        row_info["median"] = round(med, 2)
        row_info["mean"] = round(avg, 2)

        for a in audits:
            bname = a["bidder"]
            mt = a["matches"].get(idx)
            if not mt or mt["bid"]["rate"] is None:
                row_info["bids"][bname] = {"rate": None, "dev": None, "flag": "MISSING"}
                continue

            r = mt["bid"]["rate"]
            dev = ((r - med) / med) if med > 0 else 0.0
            est_dev = ((r - m["rate"]) / m["rate"]) if (m["rate"] and m["rate"] > 0) else None

            flag = "OK"
            if dev > high_th:
                flag = "ABNORMALLY_HIGH"
                outliers.append({"bidder": bname, "item": m["desc"], "rate": r, "med": round(med, 2), "dev": dev, "flag": flag})
            elif dev < low_th:
                flag = "ABNORMALLY_LOW"
                outliers.append({"bidder": bname, "item": m["desc"], "rate": r, "med": round(med, 2), "dev": dev, "flag": flag})

            row_info["bids"][bname] = {
                "rate": r,
                "dev": round(dev, 4),
                "est_dev": round(est_dev, 4) if est_dev is not None else None,
                "flag": flag,
            }

        matrix.append(row_info)


    # 2. front-loading analysis by construction phase
    phases_data = {}
    for a in audits:
        bname = a["bidder"]
        p_cost = {"Early_Works": 0.0, "Mid_Structure": 0.0, "Late_Finishing": 0.0}

        for idx, m in enumerate(master_items):
            mt = a["matches"].get(idx)
            if not mt:
                continue
            b = mt["bid"]
            if b["qty"] and b["rate"]:
                ph = guess_phase(m)
                p_cost[ph] += round(b["qty"] * b["rate"], 2)

        tot_matched = sum(p_cost.values()) or 1.0
        phases_data[bname] = {
            "Early_Works": round(p_cost["Early_Works"], 2),
            "Mid_Structure": round(p_cost["Mid_Structure"], 2),
            "Late_Finishing": round(p_cost["Late_Finishing"], 2),
            "early_share": round(p_cost["Early_Works"] / tot_matched, 4),
            "mid_share": round(p_cost["Mid_Structure"] / tot_matched, 4),
            "late_share": round(p_cost["Late_Finishing"] / tot_matched, 4),
        }

    med_early = float(np.median([v["early_share"] for v in phases_data.values()])) if phases_data else 0.0
    med_late = float(np.median([v["late_share"] for v in phases_data.values()])) if phases_data else 0.0

    # 3. compute risk scores per bidder
    bidders_summary = {}
    for a in audits:
        bname = a["bidder"]
        ph = phases_data[bname]

        fl_idx = (ph["early_share"] / med_early) if med_early > 0 else 1.0
        late_idx = (ph["late_share"] / med_late) if med_late > 0 else 1.0

        if fl_idx > 1.25 and late_idx < 0.85:
            fl_flag = "HIGH_FRONT_LOADING_RISK"
        elif fl_idx > 1.20:
            fl_flag = "MODERATE_FRONT_LOADING"
        else:
            fl_flag = "BALANCED"

        ph["fl_index"] = round(fl_idx, 2)
        ph["late_index"] = round(late_idx, 2)
        ph["fl_flag"] = fl_flag

        math_cnt = len([i for i in a["issues"] if i["type"] == "MATH_ERROR"])
        qty_cnt = len([i for i in a["issues"] if i["type"] in ("QTY_MISMATCH", "OMITTED_ITEM", "EXTRA_ITEM")])
        miss_cnt = len([i for i in a["issues"] if i["type"] in ("MISSING_PRICE", "INVALID_VALUE")])
        out_cnt = len([o for o in outliers if o["bidder"] == bname])

        score = math_cnt * 8 + qty_cnt * 8 + miss_cnt * 10 + out_cnt * 5
        if fl_flag == "HIGH_FRONT_LOADING_RISK":
            score += 30
        elif fl_flag == "MODERATE_FRONT_LOADING":
            score += 15
        score = min(100, score)

        bidders_summary[bname] = {
            "name": bname,
            "stated_tot": a["stated_tot"],
            "corr_tot": a["corr_tot"],
            "math_errs": math_cnt,
            "qty_errs": qty_cnt,
            "miss_errs": miss_cnt,
            "outliers": out_cnt,
            "fl_index": round(fl_idx, 2),
            "fl_flag": fl_flag,
            "risk_score": score,
        }

    ai_payload = {
        "bidders": list(bidders_summary.values()),
        "top_outliers": outliers[:8],
    }
    advice = get_ai_advice(ai_payload, offline=offline)

    return {
        "matrix": matrix,
        "bidders": bidders_summary,
        "phases": phases_data,
        "outliers": outliers,
        "advice": advice,
        "med_early": round(med_early, 4),
        "med_late": round(med_late, 4),
    }