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
:root{color-scheme:dark;--bg: #0a1119;--panel: #0f1923;--panel-2:#121c2d;--ink: #edf4f5;--muted: #bbcbd1;--line: #344d59;--blue: #a4d6e0;--green:#73e0b0;--red:#ff9b9b;--amber: #e8bc83;--grey:#a3b4cf;--mono:ui-monospace,SFMono-Regular,Consolas,Liberation Mono,monospace}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}
main{width:min(100%,1176px);margin:auto;padding:28px 34px 40px}
a{color:var(--blue)}.topbar{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:0 0 15px;border-bottom:1px solid var(--line);margin-bottom:26px}
.brand{font-weight:750;font-size:15px;letter-spacing:-.02em;display:flex;gap:10px;align-items:center}
.logo{width:28px;height:28px;display:grid;place-items:center;background:var(--panel-2);border:1px solid #44668e;border-radius:6px;color:var(--blue)}
.logo svg{width:17px;height:17px}.brand .version{font-size:11px;letter-spacing:.08em;text-transform:uppercase;color:var(--muted);font-family:var(--mono)}
.local{display:flex;align-items:center;gap:7px;letter-spacing:.07em;color:var(--muted);font:600 10px var(--mono);text-transform:uppercase}
.local::before{content:"";height:7px;width:7px;border-radius:50%;background:var(--green)}
.hero{display:flex;gap:20px;align-items:end;justify-content:space-between;margin-bottom:20px}
.kicker,.eyebrow{font:650 10px/1.5 var(--mono);letter-spacing:.12em;text-transform:uppercase;color:var(--blue)}
h1{font-size:clamp(34px,4.6vw,58px);letter-spacing:-.055em;line-height:1.04;margin:7px 0 8px;font-weight:650}
h2{font-size:19px;letter-spacing:-.03em;margin:0;font-weight:700}
.hero p{margin:0;color:var(--muted)}.scope{color:var(--muted);font:12px var(--mono);white-space:nowrap;margin-bottom:5px}
.summary{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px}
.metric{min-width:0;background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:14px 16px}
.metric-title{font-size:12px;color:var(--muted);display:flex;gap:5px;align-items:center}
.metric-main{font:650 35px/1.35 var(--mono);letter-spacing:-.09em;display:flex;align-items:baseline;gap:5px}
.metric-main small{font-size:15px;color:var(--muted);letter-spacing:-.04em;font-weight:500}
.metric .micro{color:var(--muted);font-size:11px;margin-top:3px}.metric.reg .metric-main strong{color:var(--red)}.metric.fix .metric-main strong{color:var(--green)}
.progress{height:5px;background:#1f2c3e;border-radius:2px;display:flex;margin-top:11px;overflow:hidden}.progress span{background:var(--blue);height:100%}.progress.candidate span{background:var(--green)}
.charts{display:grid;grid-template-columns:1.05fr 1fr;gap:10px;margin:12px 0 22px}
.panel{min-width:0;background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:15px 16px}
.panel-head{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:12px}.panel-title{font-size:13px;font-weight:700}
.panel-note{font:10px var(--mono);color:var(--muted);text-transform:uppercase;letter-spacing:.05em}
.run-row{display:grid;grid-template-columns:78px 1fr 54px;gap:8px;align-items:center;margin:8px 0;font-size:11px}
.run-row strong{font:600 11px var(--mono);color:var(--muted);text-align:right}
.bar{display:flex;gap:2px;width:100%;height:14px;overflow:hidden;border-radius:3px;background:#1b2737}
.bar span{display:block;min-width:0}.bar .pass{background:var(--green)}.bar .fail{background:var(--red)}.bar .error{background:var(--amber)}.bar .missing{background:#657994}
.bar .regressed{background:var(--red)}.bar .fixed{background:var(--green)}.bar .still_pass{background:var(--blue)}.bar .still_nonpass{background:#657994}
.legend{display:flex;flex-wrap:wrap;gap:7px 13px;font-size:10px;color:var(--muted);margin-top:11px}.legend span{display:inline-flex;align-items:center;gap:5px;white-space:nowrap}
.swatch{width:8px;height:8px;border-radius:2px;background:#657994}.swatch.pass,.swatch.fixed{background:var(--green)}.swatch.fail,.swatch.regressed{background:var(--red)}.swatch.error{background:var(--amber)}.swatch.still_pass{background:var(--blue)}
.legend b{color:var(--ink);font:700 11px var(--mono)}.changes .bar{height:14px;margin-top:11px}
.callout{font-size:12px;color:var(--muted);margin:10px 0 0;line-height:1.45}.callout strong{color:var(--ink)}
.ledger-header{display:flex;justify-content:space-between;gap:10px;align-items:center;margin-bottom:10px}.ledger-header p{margin:0;font:11px/1.4 var(--mono);color:var(--muted)}
fieldset{padding:0;margin:0;border:0;min-width:0}.filter-input{position:absolute;width:1px;height:1px;opacity:0;clip-path:inset(50%)}
.filters{display:flex;flex-wrap:wrap;gap:5px;margin-bottom:9px}
.filters label{cursor:pointer;display:inline-flex;align-items:center;gap:6px;border:1px solid var(--line);border-radius:4px;padding:6px 9px;color:var(--muted);font:600 11px var(--mono);background:var(--panel);line-height:1.6}
.filters label span{font-size:10px;color:var(--muted);border-radius:3px;padding:1px 4px;background:#1d293a}
.filters label:hover{border-color:var(--blue);color:var(--ink)}
#view-all:checked~.filters [for="view-all"],#view-regressed:checked~.filters [for="view-regressed"],#view-fixed:checked~.filters [for="view-fixed"],#view-still_pass:checked~.filters [for="view-still_pass"],#view-still_nonpass:checked~.filters [for="view-still_nonpass"]{border-color:#477caf;color:#bcddff;background:#172b44}
#view-all:focus-visible~.filters [for="view-all"],#view-regressed:focus-visible~.filters [for="view-regressed"],#view-fixed:focus-visible~.filters [for="view-fixed"],#view-still_pass:focus-visible~.filters [for="view-still_pass"],#view-still_nonpass:focus-visible~.filters [for="view-still_nonpass"]{outline:2px solid var(--blue);outline-offset:3px}
#view-regressed:checked~.table-wrap .case-row:not(.regressed),#view-fixed:checked~.table-wrap .case-row:not(.fixed),#view-still_pass:checked~.table-wrap .case-row:not(.still_pass),#view-still_nonpass:checked~.table-wrap .case-row:not(.still_nonpass){display:none}
.empty{display:none}.empty td{text-align:center;padding:24px;color:var(--muted)}#view-regressed:checked~.table-wrap .empty.regressed,#view-fixed:checked~.table-wrap .empty.fixed,#view-still_pass:checked~.table-wrap .empty.still_pass,#view-still_nonpass:checked~.table-wrap .empty.still_nonpass{display:table-row}
.table-wrap{border:1px solid var(--line);border-radius:8px;overflow:hidden;background:var(--panel)}
table{width:100%;border-collapse:collapse;table-layout:fixed;text-align:left}th,td{font-size:12px;padding:9px 13px;border-bottom:1px solid var(--line);vertical-align:middle}
thead{background:#142034}th{font:600 10px var(--mono);text-transform:uppercase;color:var(--muted);letter-spacing:.06em}
th:first-child{width:34%}th:nth-child(2){width:14%}th:nth-child(3),th:nth-child(4){width:16%}
td:first-child{font-family:var(--mono);font-weight:600;overflow-wrap:anywhere;letter-spacing:-.035em;color:#e0e9f8}
td:nth-child(2){font-family:var(--mono);color:var(--muted);letter-spacing:-.04em}
td{overflow-wrap:anywhere}tbody .case-row:last-of-type td{border-bottom:0}.case-row:hover{background:#152236}
.case-row.regressed td:first-child{box-shadow:inset 3px 0 var(--red)}.case-row.fixed td:first-child{box-shadow:inset 3px 0 var(--green)}
.badge{display:inline-flex;gap:5px;align-items:center;color:var(--grey);white-space:nowrap;font-size:11px;font-weight:650}
.badge::before{content:"";width:6px;height:6px;border-radius:50%;background:currentColor;flex:none}.badge.pass,.badge.fixed{color:var(--green)}.badge.fail,.badge.regressed{color:var(--red)}.badge.error{color:var(--amber)}.badge.still_pass{color:#8ac2ff}
footer{display:flex;justify-content:space-between;gap:15px;align-items:start;margin-top:15px;padding-top:13px;border-top:1px solid var(--line);font-size:11px;color:var(--muted)}
footer span:first-child{max-width:780px}.version-tag{font:10px var(--mono);white-space:nowrap;padding-top:2px}
.sr-only{position:absolute;width:1px;height:1px;padding:0;overflow:hidden;clip-path:inset(50%);white-space:nowrap}
@media(max-width:720px){main{padding:19px 15px 24px}.topbar{margin-bottom:20px}.hero{align-items:flex-start;flex-direction:column;gap:6px}.scope{display:none}.summary{grid-template-columns:repeat(2,minmax(0,1fr))}.metric{padding:10px 12px}.metric-main{font-size:30px}.charts{grid-template-columns:1fr;margin-bottom:20px}.panel{padding:13px}.ledger-header{align-items:flex-start;flex-direction:column;gap:3px}.filters{gap:4px}.filters label{padding:5px 7px;font-size:10px}.table-wrap{border-radius:7px}footer{flex-direction:column;gap:5px}}
@media(max-width:550px){table,tbody{display:block}thead{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}.case-row{display:grid;grid-template-columns:1fr 1fr;gap:0;position:relative;padding:0 11px 8px;border-bottom:1px solid var(--line)}.case-row td{display:block;border:0;padding:4px 0}.case-row td:first-child{grid-column:1/-1;padding:11px 0 4px;box-shadow:none!important;font-size:13px}.case-row.regressed::before,.case-row.fixed::before{content:"";position:absolute;top:10px;left:0;bottom:10px;width:3px;background:var(--red);border-radius:0 2px 2px 0}.case-row.fixed::before{background:var(--green)}.case-row td:nth-child(2){grid-column:1/-1;font-size:11px}.case-row td:nth-child(n+3)::before{content:attr(data-col);display:block;text-transform:uppercase;letter-spacing:.04em;font:9px var(--mono);color:var(--muted);margin-bottom:2px}.case-row td:last-child{grid-column:1/-1}.case-row td:last-child::before{display:inline;margin-right:8px}.empty td{display:block}.empty{width:100%}.panel-note{font-size:9px}.legend{gap:6px 10px}#view-regressed:checked~.table-wrap .empty.regressed,#view-fixed:checked~.table-wrap .empty.fixed,#view-still_pass:checked~.table-wrap .empty.still_pass,#view-still_nonpass:checked~.table-wrap .empty.still_nonpass{display:block}}

/* ONCILLA / Night Lab */
@media screen {
  html { isolation: isolate; background: #0a1119; }
  body { background: transparent; }
  header.top, header:not(.hero), .top {
    background: rgba(9, 17, 26, .91);
    border-color: #344d59;
  }
  h1 { color: #edf4f5; font-weight: 780; letter-spacing: -.045em; }
  .eyebrow, .kicker { color: #a4d6e0; }
  :focus-visible { outline: 2px solid #d5faff; outline-offset: 3px; }
}

@media screen {
  html { background: linear-gradient(135deg, #0a1119 30%, #112530) fixed; }
}
"""


STATUS_LABELS = {"pass": "Passed", "fail": "Mismatch", "error": "Error", "missing": "Missing"}
CHANGE_LABELS = {"still_pass": "Still passing", "still_nonpass": "Still not passing",
                 "regressed": "Regression", "fixed": "Fix"}
FILTER_LABELS = {"all": "All cases", "regressed": "Regressions", "fixed": "Fixes",
                 "still_pass": "Still passing", "still_nonpass": "Still not passing"}


def _badge(value, labels):
    return f'<span class="badge {escape(value)}">{escape(labels[value])}</span>'


def _bar(counts, labels):
    segments = "".join(
        f'<span class="{state}" style="flex:{count}" title="{escape(labels[state])}: {count}"></span>'
        for state, count in counts.items() if count
    )
    description = ", ".join(f"{labels[state]}: {count}" for state, count in counts.items())
    return f'<div class="bar" role="img" aria-label="{escape(description)}">{segments}</div>'


def _legend(counts, labels, numbers=False):
    return '<div class="legend">' + "".join(
        f'<span><i class="swatch {state}" aria-hidden="true"></i>{escape(labels[state])}'
        + (f' <b>{count}</b>' if numbers else "") + "</span>"
        for state, count in counts.items()
    ) + "</div>"


def html_page(result):
    s = result["summary"]
    total = s["total"]
    before, after = s["baseline"]["pass"], s["candidate"]["pass"]
    change = s["change"]
    delta = after - before
    net = f"{delta:+d}" if delta else "0"
    if change["regressed"] and delta == 0:
        note = "<strong>Same pass count, different cases.</strong> Fixes offset regressions; inspect the lost passes."
    elif change["regressed"]:
        note = "<strong>New regressions detected.</strong> Inspect the cases that previously passed."
    else:
        note = "<strong>No new regressions.</strong> Nonpassing cases may still need review."

    rows = priority(result["cases"])[:250]
    preview = {state: sum(row["change"] == state for row in rows) for state in CHANGE_LABELS}
    inputs = "".join(
        f'<input class="filter-input" type="radio" name="view" id="view-{state}"'
        + (' checked' if state == "all" else "") + '>'
        for state in FILTER_LABELS
    )
    filters = "".join(
        f'<label for="view-{state}">{label}<span>{len(rows) if state == "all" else preview[state]}</span></label>'
        for state, label in FILTER_LABELS.items()
    )
    body = "".join(
        f'<tr class="case-row {row["change"]}"><td>{escape(row["id"])}</td>'
        f'<td>{escape(row["rule"])}</td><td data-col="Baseline">{_badge(row["baseline"], STATUS_LABELS)}</td>'
        f'<td data-col="Candidate">{_badge(row["candidate"], STATUS_LABELS)}</td>'
        f'<td data-col="Change">{_badge(row["change"], CHANGE_LABELS)}</td></tr>'
        for row in rows
    )
    empty_text = {
        "regressed": "No regressions",
        "fixed": "No fixes",
        "still_pass": "No unchanged passing cases",
        "still_nonpass": "No unchanged nonpassing cases",
    }
    empty = "".join(
        f'<tr class="empty {state}"><td colspan="5">{message} in this preview.</td></tr>'
        for state, message in empty_text.items() if preview[state] == 0
    )
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>EvalLens | Run comparison</title><style>{STYLE}</style></head>
<body><main>
<div class="topbar"><div class="brand"><span class="logo" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M4 19V5M4 19h16M8 14l4-5 4 3 4-6"/><path d="M17 6h3v3"/></svg></span>EvalLens <span class="version">/ report</span></div><div class="local">Offline · no model calls</div></div>
<header class="hero"><div><div class="kicker">Evaluation / Regression review</div><h1>Run comparison</h1><p>Same reference cases. Two runs. What changed?</p></div><div class="scope">{total} reference cases / 2 runs</div></header>
<section class="summary" aria-label="Score summary">
<div class="metric"><div class="metric-title">Baseline passed</div><div class="metric-main"><strong>{before}</strong><small>/{total}</small></div><div class="micro">{100*before/total:.1f}% pass rate</div><div class="progress" aria-hidden="true"><span style="width:{100*before/total:.4f}%"></span></div></div>
<div class="metric"><div class="metric-title">Candidate passed</div><div class="metric-main"><strong>{after}</strong><small>/{total}</small></div><div class="micro">{100*after/total:.1f}% pass rate</div><div class="progress candidate" aria-hidden="true"><span style="width:{100*after/total:.4f}%"></span></div></div>
<div class="metric reg"><div class="metric-title">Regressions</div><div class="metric-main"><strong>{change['regressed']}</strong></div><div class="micro">Passed → nonpassing</div></div>
<div class="metric fix"><div class="metric-title">Fixes</div><div class="metric-main"><strong>{change['fixed']}</strong></div><div class="micro">Nonpassing → passed</div></div>
</section>
<section class="charts" aria-label="Run distribution and case transitions">
<div class="panel"><div class="panel-head"><span class="panel-title">Outcome distribution</span><span class="panel-note">All cases</span></div>
<div class="run-row"><span>Baseline</span>{_bar(s["baseline"], STATUS_LABELS)}<strong>{before}/{total}</strong></div>
<div class="run-row"><span>Candidate</span>{_bar(s["candidate"], STATUS_LABELS)}<strong>{after}/{total}</strong></div>
{_legend(s["candidate"], STATUS_LABELS)}
</div>
<div class="panel changes"><div class="panel-head"><span class="panel-title">Case transitions</span><span class="panel-note">Net pass Δ {net}</span></div>
{_bar(change, CHANGE_LABELS)}{_legend(change, CHANGE_LABELS, True)}
<p class="callout">{note}</p></div>
</section>
<section aria-label="Case ledger">
<div class="ledger-header"><h2>Case ledger</h2><p>Showing {len(rows)} of {total} · regressions first</p></div>
<fieldset><legend class="sr-only">Filter displayed cases by change</legend>{inputs}
<div class="filters">{filters}</div>
<div class="table-wrap">
<table aria-label="Case-by-case baseline and candidate comparison"><thead><tr><th scope="col">Case ID</th><th scope="col">Rule</th><th scope="col">Baseline</th><th scope="col">Candidate</th><th scope="col">Change</th></tr></thead><tbody>{body}{empty}</tbody></table>
</div></fieldset></section>
<footer><span>JSON and CSV include every case. The HTML preview and filters use only the first {len(rows)} prioritized rows. These checks measure agreement with your rules, not factual accuracy. Outputs and error details are omitted; case IDs are visible.</span><span class="version-tag">EVAL / LOCAL ARTIFACT</span></footer>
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
