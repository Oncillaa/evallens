"""Human-sized summaries and machine-readable reports, without prediction bodies."""
from __future__ import annotations

import csv
from html import escape
import json
from pathlib import Path

FIELDS = ["id", "rule", "baseline", "candidate", "change"]
ORDER = {"regressed": 0, "fixed": 1, "still_nonpass": 2, "still_pass": 3}


def priority(rows):
    return sorted(rows, key=lambda row: ORDER[row["change"]])


def console(result, limit=12):
    s = result["summary"]
    lines = [
        f"EvalLens | {s['total']} cases",
        f"Passed: {s['baseline']['pass']} -> {s['candidate']['pass']}     "
        f"Regressed: {s['change']['regressed']}     Fixed: {s['change']['fixed']}",
        f"Candidate: {s['candidate']['fail']} mismatched, {s['candidate']['error']} errors, "
        f"{s['candidate']['missing']} missing",
        "",
    ]
    rows = priority(result["cases"])
    shown = rows[:limit]
    width = max([len("case")] + [len(row['id']) for row in shown])
    lines.append(f"{'case':<{width}}  {'baseline':8}  {'candidate':9}  change")
    lines.extend(f"{row['id']:<{width}}  {row['baseline']:8}  {row['candidate']:9}  {row['change']}"
                 for row in shown)
    if len(shown) < len(rows):
        lines.append(f"... {len(rows) - len(shown)} more; JSON/CSV contain all rows.")
    return "\n".join(lines)


STYLE = """
:root{color-scheme:light dark;--paper:#f6f7f8;--card:#fff;--ink:#17263a;--sub:#435467;--line:#c6d0dc}
@media(prefers-color-scheme:dark){:root{--paper:#0e1620;--card:#182330;--ink:#e7edf4;--sub:#b0c1d5;--line:#3a495b}}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.5 system-ui,sans-serif}
main{max-width:970px;margin:auto;padding:3rem 1rem}header{border-top:5px solid #578abc;padding:1rem 0}
h1{font-size:clamp(2rem,7vw,3.8rem);letter-spacing:-.05em;line-height:1.04;margin:.4rem 0}
label,.muted,.kicker{color:var(--sub)}.kicker{font-size:.8rem;letter-spacing:.13em;text-transform:uppercase}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:.6rem;margin:1.2rem 0}
.card{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:.7rem 1rem}
.card strong{display:block;font:600 1.65rem ui-monospace,monospace}.scroll{overflow:auto}
table{width:100%;border-collapse:collapse;text-align:left;background:var(--card)}
th,td{font-size:.9rem;border-bottom:1px solid var(--line);padding:.55rem .65rem}
th{white-space:nowrap}td:first-child{font-family:ui-monospace,monospace;overflow-wrap:anywhere}
td b{white-space:nowrap}footer{margin-top:1.5rem;color:var(--sub);font-size:.86rem}
"""


def html_page(result):
    s = result["summary"]
    cards = [("Baseline passed", s["baseline"]["pass"]), ("Candidate passed", s["candidate"]["pass"]),
             ("Regressions", s["change"]["regressed"]), ("Fixes", s["change"]["fixed"])]
    badges = "".join(f'<div class="card"><span>{title}</span><strong>{num}</strong></div>' for title, num in cards)
    rows = priority(result["cases"])[:250]
    labels = {"still_pass": "Still passing", "still_nonpass": "Still not passing",
              "regressed": "Regression", "fixed": "Fix"}
    body = "".join("<tr>" + "".join(f"<td>{escape(row[field])}</td>" for field in FIELDS[:-1])
                   + f"<td><b>{labels[row['change']]}</b></td></tr>" for row in rows)
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>EvalLens | Run comparison</title><style>{STYLE}</style></head>
<body><main><header><span class="kicker">EvalLens · Offline report</span><h1>Run comparison</h1>
<p>Same {s['total']} reference cases. Two runs. What changed?</p></header>
<section class="cards" aria-label="Score summary">{badges}</section>
<p>Candidate: {s['candidate']['fail']} mismatched · {s['candidate']['error']} errors · {s['candidate']['missing']} missing.</p>
<h2>Case ledger</h2><p class="muted">Regressions first. Showing {len(rows)} of {s['total']}; JSON and CSV include every case.</p>
<div class="scroll"><table><thead><tr><th>Case</th><th>Rule</th><th>Baseline</th><th>Candidate</th><th>Change</th></tr></thead>
<tbody>{body}</tbody></table></div>
<footer>These checks measure agreement with your rules, not factual accuracy. Outputs and error details are omitted; case IDs are visible.</footer>
</main></body></html>
"""


def write_reports(result, dest):
    """Only create new directories. Exclusive file creation never replaces an existing report."""
    dest = Path(dest)
    dest.mkdir(exist_ok=False)
    with (dest / "report.json").open("x", encoding="utf-8", newline="\n") as out:
        json.dump(result, out, ensure_ascii=False, indent=2)
        out.write("\n")
    with (dest / "cases.csv").open("x", encoding="utf-8", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(result["cases"])
    with (dest / "index.html").open("x", encoding="utf-8", newline="\n") as out:
        out.write(html_page(result))
