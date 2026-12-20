from datetime import datetime
from pathlib import Path
from typing import List, Optional
import typer
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich import box

from core.excel_loader import load_boq_excel
from core.ai_matcher import match_items
from core.math_auditor import audit_bid
from core.risk_analyzer import analyze_risks
from core.excel_exporter import make_report
from utils.sample_generator import build_samples


app = typer.Typer(add_completion=False)
console = Console()


@app.command("compare")
def compare(
    master_boq: Path = typer.Argument(..., help="Master BOQ excel file"),
    bid_files: List[Path] = typer.Argument(..., help="Contractor bid excel files"),
    high_threshold: float = typer.Option(0.35, "--high-threshold", help="+35% over median flag"),
    low_threshold: float = typer.Option(-0.30, "--low-threshold", help="-30% under median flag"),
    offline: bool = typer.Option(False, "--offline", help="Use rapidfuzz only (no AI)"),
    export: Optional[Path] = typer.Option(None, "--export", help="Output excel file"),
):
    if not master_boq.exists():
        console.print(f"[red]Missing master file: {master_boq}[/red]")
        raise typer.Exit(1)

    with console.status("Loading Master BOQ..."):
        master = load_boq_excel(master_boq)

    audits = []
    match_note = None

    for bf in bid_files:
        if not bf.exists():
            console.print(f"[red]Missing bid file: {bf}[/red]")
            raise typer.Exit(1)

        with console.status(f"Auditing {bf.name}..."):
            bid_data = load_boq_excel(bf)
            matches, extras, msg = match_items(master["items"], bid_data["items"], offline=offline)
            if msg:
                match_note = msg
            aud = audit_bid(bf.stem, master["items"], bid_data["items"], matches, extras)
            audits.append(aud)

    if match_note:
        console.print(f"[yellow]Matcher:[/yellow] {match_note}")

    with console.status("Running outlier & front-loading checks..."):
        risk = analyze_risks(
            master["items"], audits,
            high_th=high_threshold, low_th=low_threshold, offline=offline
        )

    # 1. Executive Ranking Table
    t1 = Table(title="1. Executive Bid Ranking & Risk Summary", box=box.ROUNDED)
    t1.add_column("Contractor", style="bold")
    t1.add_column("Stated Total", justify="right")
    t1.add_column("Corrected Total", justify="right", style="cyan")
    t1.add_column("Math Errs", justify="right")
    t1.add_column("Qty/Scope", justify="right")
    t1.add_column("Outliers", justify="right")
    t1.add_column("Front-Loading", justify="center")
    t1.add_column("Risk Score", justify="right")

    for b in sorted(risk["bidders"].values(), key=lambda x: x["corr_tot"]):
        fl_clr = "red" if "HIGH" in b["fl_flag"] else ("yellow" if "MOD" in b["fl_flag"] else "green")
        sc_clr = "red" if b["risk_score"] >= 50 else ("yellow" if b["risk_score"] >= 20 else "green")
        t1.add_row(
            b["name"],
            f"{b['stated_tot']:,.2f}",
            f"{b['corr_tot']:,.2f}",
            str(b["math_errs"]),
            str(b["qty_errs"]),
            str(b["outliers"]),
            f"[{fl_clr}]{b['fl_index']:.2f}x ({b['fl_flag']})[/{fl_clr}]",
            f"[{sc_clr}]{b['risk_score']}/100[/{sc_clr}]",
        )
    console.print(t1)

    # 2. Math & Qty Issues
    all_iss = [i for a in audits for i in a["issues"]]
    if all_iss:
        t2 = Table(title=f"2. Math & Quantity Audit ({len(all_iss)} issues)", box=box.SIMPLE)
        t2.add_column("Contractor")
        t2.add_column("Type")
        t2.add_column("Row")
        t2.add_column("Item")
        t2.add_column("Details")
        for i in all_iss:
            clr = "red" if i["type"] in ("MATH_ERROR", "OMITTED_ITEM", "MISSING_PRICE") else "yellow"
            t2.add_row(i["bidder"], f"[{clr}]{i['type']}[/{clr}]", str(i["row"]), i["item"], i["details"])
        console.print(t2)

    # 3. Outliers Table
    if risk["outliers"]:
        t3 = Table(title="3. Abnormal Outlier Prices", box=box.SIMPLE)
        t3.add_column("Contractor")
        t3.add_column("Item")
        t3.add_column("Bid Rate", justify="right")
        t3.add_column("Peer Median", justify="right")
        t3.add_column("Dev %", justify="right")
        t3.add_column("Flag")
        for o in risk["outliers"]:
            clr = "red" if o["flag"] == "ABNORMALLY_HIGH" else "yellow"
            t3.add_row(
                o["bidder"], o["item"], f"{o['rate']:,.2f}", f"{o['med']:,.2f}",
                f"{o['dev'] * 100:+.1f}%", f"[{clr}]{o['flag']}[/{clr}]"
            )
        console.print(t3)

    # 4. AI Procurement Advisory
    console.print(
        Panel("\n".join(f"- {t}" for t in risk["advice"]), title="4. Procurement Advisory", border_style="magenta")
    )

    ts = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    out_xlsx = export or Path("exports") / f"BidAudit_Report_{ts}.xlsx"

    saved = make_report(out_xlsx, master["items"], audits, risk)
    console.print(f"\n[bold green]Exported Audit Report ->[/bold green] {saved}")


@app.command("create-sample")
def create_sample(out_dir: Path = typer.Option(Path("./sample_tender"), "--out-dir")):
    res = build_samples(out_dir)
    console.print(f"[green]Sample tender files created in:[/green] {res}")
    console.print(
        f"Try: python bidaudit.py compare {res}/master_boq.xlsx "
        f"{res}/bid_Alpha.xlsx {res}/bid_Beta.xlsx {res}/bid_Gamma.xlsx --offline"
    )


if __name__ == "__main__":
    app()