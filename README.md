# BidAudit CLI

**Smart Construction BOQ Auditor, Contractor Bid Comparator & Anomaly Detector**

---

## Quick Overview (What This Tool Does)

When civil, cost, or technical office engineers evaluate 3 to 5 contractor Excel bids for a tender, doing it manually with VLOOKUP is exhausting and risky:
1. Contractors reorder rows, abbreviate item descriptions, or put company banners at the top of Excel sheets.
2. Hidden math errors (`Qty × Unit Rate ≠ Stated Total`) or altered tender quantities easily slip past manual checks.
3. **Front-loaded (unbalanced) bids** inflate early excavation/foundation rates and slash late finishing prices so the total looks cheapest on paper—exposing the owner to cash-flow risk and contractor default mid-project.

**BidAudit CLI** ingests a Master BOQ and multiple contractor `.xlsx` bid files, aligns messy items (using Gemini AI or offline fuzzy matching), audits every single row mathematically, runs statistical outlier and front-loading analysis, displays a color-coded terminal report, and exports a 4-sheet Excel audit workbook into `exports/`.

---

## Screenshots

### Terminal Output (`cmder`)
![Terminal Output](images/5.JPG)

### Exported Excel Workbook (4 Sheets)

| Sheet 1: `Executive_Summary` | Sheet 2: `Price_Comparison_Matrix` |
| :---: | :---: |
| ![Executive Summary](images/1.JPG) | ![Price Comparison Matrix](images/2.JPG) |

| Sheet 3: `Math_&_Qty_Audit` | Sheet 4: `Front_Loading_Analysis` |
| :---: | :---: |
| ![Math & Qty Audit](images/3.JPG) | ![Front Loading Analysis](images/4.JPG) |
---

## Project Structure

```text
boq-bid-auditor/
├── bidaudit.py                  # Main Typer CLI entry point & Rich terminal UI
├── core/
│   ├── __init__.py
│   ├── excel_loader.py          # Auto-detects header row & normalizes messy columns
│   ├── ai_matcher.py            # Semantic item matching (Gemini AI + rapidfuzz fallback)
│   ├── math_auditor.py          # Row math, missing prices, qty mismatches & omitted items
│   ├── risk_analyzer.py         # Outliers, Front-Loading Index, Risk Score & AI advice
│   └── excel_exporter.py        # Builds styled 4-sheet .xlsx audit report
├── utils/
│   ├── __init__.py
│   └── sample_generator.py      # Generates Master BOQ + 3 realistic trapped bids
├── images/                      # README screenshots (1.JPG - 4.JPG)
│   ├── 1.JPG
│   ├── 2.JPG
│   ├── 3.JPG
│   └── 4.JPG
├── exports/                     # Auto-created folder for timestamped Excel reports
├── requirements.txt
├── .env.example
└── README.md