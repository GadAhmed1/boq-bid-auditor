import os
from typing import List
from dotenv import load_dotenv
from pydantic import BaseModel
from rapidfuzz import fuzz

load_dotenv()


class OneMatch(BaseModel):
    bid_row: int
    master_id: int
    confidence: float
    reason: str


class MatchOut(BaseModel):
    matches: List[OneMatch]


def match_items(master_items, bid_items, offline=False):
    matches = {}
    used_m = set()
    leftovers = []

    # try exact code + decent text similarity first
    for b in bid_items:
        got_it = False
        b_code = b["code"].lower().strip()
        b_desc = b["desc"].lower().strip()

        for idx, m in enumerate(master_items):
            if idx in used_m:
                continue
            m_code = m["code"].lower().strip()
            m_desc = m["desc"].lower().strip()

            sim = fuzz.token_sort_ratio(b_desc, m_desc)
            if b_code and m_code and b_code == m_code and sim >= 60:
                matches[idx] = {"bid": b, "conf": round(sim / 100, 2), "why": "exact code match", "how": "Exact"}
                used_m.add(idx)
                got_it = True
                break
            elif b_desc == m_desc and b_desc != "":
                matches[idx] = {"bid": b, "conf": 1.0, "why": "identical description", "how": "Exact"}
                used_m.add(idx)
                got_it = True
                break

        if not got_it:
            leftovers.append(b)


    if not leftovers:
        return matches, [], None

    key = os.getenv("GEMINI_API_KEY", "").strip()
    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()
    msg = None

    # if online, try gemini for the tricky reordered/renamed rows
    still_left = leftovers
    if not offline and key and key != "put_ur_key_here":
        try:
            from google import genai
            client = genai.Client(api_key=key)

            m_cat = [{"master_id": i, "code": m["code"], "desc": m["desc"], "unit": m["unit"]}
                     for i, m in enumerate(master_items) if i not in used_m]
            b_cat = [{"bid_row": b["row_num"], "code": b["code"], "desc": b["desc"], "unit": b["unit"]}
                     for b in leftovers]

            prompt = (
                "Match each contractor bid row to the best master_id from master catalog.\n"
                "If a bid row is a completely extra item not in master, use master_id = -1.\n"
                f"Master: {m_cat}\n"
                f"Contractor rows: {b_cat}"
            )

            resp = client.models.generate_content(
                model=model,
                contents=prompt,
                config={"response_mime_type": "application/json", "response_schema": MatchOut},
            )
            parsed = resp.parsed or MatchOut.model_validate_json(resp.text)

            row_lookup = {b["row_num"]: b for b in leftovers}
            matched_rows = set()

            for x in parsed.matches:
                if x.master_id >= 0 and x.master_id not in used_m and x.bid_row in row_lookup:
                    matches[x.master_id] = {
                        "bid": row_lookup[x.bid_row],
                        "conf": x.confidence,
                        "why": x.reason,
                        "how": f"AI ({model})",
                    }
                    used_m.add(x.master_id)
                    matched_rows.add(x.bid_row)

            still_left = [b for b in leftovers if b["row_num"] not in matched_rows]
        except Exception as e:
            msg = f"AI match failed ({e}), used rapidfuzz instead"
    else:
        msg = "Offline fuzzy matching (rapidfuzz)" if offline else "No API key, used rapidfuzz"

    # rapidfuzz fallback for anything still unmatched
    extras = []
    for b in still_left:
        best_i = -1
        best_s = 0
        for idx, m in enumerate(master_items):
            if idx in used_m:
                continue
            s = fuzz.token_sort_ratio(b["desc"].lower(), m["desc"].lower())
            if s > best_s:
                best_s = s
                best_i = idx

        if best_i >= 0 and best_s >= 55:
            matches[best_i] = {
                "bid": b,
                "conf": round(best_s / 100, 2),
                "why": f"fuzzy text match ({best_s}%)",
                "how": "Fuzzy",
            }
            used_m.add(best_i)
        else:
            extras.append(b)

    return matches, extras, msg