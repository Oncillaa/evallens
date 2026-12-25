![EvalLens — Oncilla Digital Archive, illustrative cover](docs/brand/cover.jpg)

**[Interactive sample report](https://oncillaa.github.io/evallens/index.html)** · **[Download release v0.1.0](https://github.com/Oncillaa/evallens/releases/tag/v0.1.0)** · [CI tests](https://github.com/Oncillaa/evallens/actions/workflows/test.yml)

# EvalLens
[Русский](README.ru.md) · Python 3.10+ · MIT · no runtime dependencies

A green average can hide a broken case. Compare two saved sets of model or agent outputs against the same assertions, locally, without running either model again. In the example both runs pass **5 of 8** cases, yet three previously passing cases broke.

## Report preview

![EvalLens desktop report with the actual eight-case synthetic comparison](docs/report-desktop.png)

The offline report shows pass rates, outcome distributions and case transitions. Its case ledger includes CSS-only filters for regressions, fixes, and unchanged cases. The counts come from the comparison itself; no model requests, scripts or external assets are used.

<details>
<summary>Mobile preview — regressions filter active</summary>

<img src="docs/report-mobile.png" width="300" alt="Mobile report with three regressions filtered from the eight-case comparison">

</details>

## Try it
From the repository root, no install or credentials required:

```sh
python -m evallens examples/cases.jsonl examples/baseline.jsonl examples/candidate.jsonl --gate none --out reports-demo
```

Open `reports-demo/index.html` in your browser, or download the [example report](examples/demo-report.html) generated from the included fixtures. The demo flags `inbox/urgent` (wrong label), `notes/actions` (absent), and `orders/refund` (run error). `report.json` includes summary and all per-case outcomes, and `cases.csv` is the complete flat ledger. Use a new directory each time; existing reports are never replaced. The terminal prints the top 12 cases; the static HTML displays the top 250, regressions first. The interactive ledger filters this preview, while the summary includes every case. Neither uses external assets. Windows: use `py -m evallens` if Python is available via the launcher.

## Bring your own runs
A UTF-8 JSON object per line. Order is irrelevant for matching; machine reports preserve gold-file order. Use anonymous stable IDs: one to 96 ASCII characters, starting with a letter/digit, followed by letters, digits or `_ . / : -`. Each ID may occur once per file.

```json
{"id":"route/returns","expected":{"queue":"returns","notify":false}}
{"id":"text/hours","rule":"contains","expected":"09:00"}
{"id":"price/tax","rule":"number","expected":8.10,"atol":0.01}
```

Each prediction file contains records such as `{"id":"price/tax","output":8.11}` or `{"id":"route/returns","error":"timeout"}`. An omitted case is **missing**, not zero; an explicit output of `null` is a real prediction.

| Rule | Contract |
|---|---|
| exact (default) | Full JSON equality. Object order is ignored, but array order, case and whitespace matter. Numbers compare by decimal value; booleans are not numbers. |
| contains | A case-sensitive literal substring, not a regular expression. Requires nonempty reference and a string output. |
| number | Inclusive absolute decimal tolerance. Both numbers must be numeric JSON literals, not quoted strings. |

Reports contain IDs, rules and statuses, not raw predictions, expected values or error messages. IDs can still identify people: anonymize them before sharing. Only use these rules when the reference is meaningful: a substring can occur in an answer that says the opposite. EvalLens is not a factuality, style, safety or semantic grader.

## CI gates
* Default `--gate regressions`: exit 1 if any baseline pass becomes fail, error or missing. A fix elsewhere never cancels a regression.
* `--gate all-pass`: exit 1 for any nonpassing candidate. Useful when the baseline is empty.
* `--gate none`: valid runs return 0 even with regressions.
* All gates: exit 2 on input, usage or filesystem errors. Unknown IDs, duplicate IDs/JSON keys, unsupported fields, invalid UTF-8 and nonfinite numbers are rejected. Blank lines are ignored. Invalid inputs produce no new report.

No regex, model calls, fuzzy matching or automatic field coercion. Limits per file: 16 MiB, 100,000 nonblank records, 256 KiB per line including terminator. Numbers: up to 48 coefficient digits and a decimal tuple exponent within ±100. Use an existing parent directory for `--out`; check for I/O errors before consuming a report.

## Why this scope?
[Stack Overflow's developer survey](https://survey.stackoverflow.co/2026/ai/data/ai-trust) documents conditional trust in model outputs. [OpenAI's evaluation migration guide](https://developers.openai.com/api/docs/guides/evals) recommends comparing individual results to hand-checked expectations. This tool addresses that narrow verification step for previously exported runs; neither source establishes demand for this particular project.

Run the offline test suite: `python -m unittest discover -s tests -v`. Project packaging is optional; from a checkout you can always run the module directly.

Optional browser smoke tests use a development-only Playwright installation and a local Chromium executable:

```sh
python tests/browser_smoke.py --chromium /path/to/chromium
```

Add `--screenshots` to refresh both documentation screenshots from the synthetic fixtures. The smoke checks validate all filters, keyboard navigation, horizontal overflow and the absence of HTTP requests on desktop and mobile.
