"""Match two prediction runs against a frozen set of deterministic cases."""
from __future__ import annotations

import json
import re
from collections import Counter
from decimal import Decimal, DecimalException, localcontext
from pathlib import Path

MAX_LINE = 256 * 1024
MAX_BYTES = 16 * 1024 * 1024
MAX_ROWS = 100_000
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_./:-]{0,95}\Z")
STATES = ("pass", "fail", "missing", "error")
CHANGES = ("regressed", "fixed", "still_pass", "still_nonpass")


class InputError(ValueError):
    """Malformed inputs, as distinct from a legitimately failing evaluation."""


def _pairs(items):
    mapping = {}
    for key, value in items:
        if key in mapping:
            raise InputError("duplicate JSON key")
        mapping[key] = value
    return mapping


def _number(text):
    number = Decimal(text)
    if not number.is_finite() or len(number.as_tuple().digits) > 48 or abs(number.as_tuple().exponent) > 100:
        raise InputError("number exceeds limits (48 digits, exponent ±100)")
    return number


def _bad_constant(_):
    raise InputError("nonfinite JSON number")


def _row(file, line_no, raw):
    try:
        row = json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs, parse_int=_number,
                         parse_float=_number, parse_constant=_bad_constant)
    except InputError as exc:
        raise InputError(f"{file.name}:{line_no}: {exc}") from None
    except (UnicodeError, ValueError, RecursionError, DecimalException):
        raise InputError(f"{file.name}:{line_no}: invalid or excessively nested UTF-8 JSON") from None
    if not isinstance(row, dict):
        raise InputError(f"{file.name}:{line_no}: expected a JSON object")
    return row


def _valid_shape(row, gold):
    key = row.get("id")
    if not isinstance(key, str) or not ID.fullmatch(key):
        raise InputError("id must be 1–96 ASCII identifier characters starting with a letter or digit")
    if not gold:
        if set(row) not in ({"id", "output"}, {"id", "error"}):
            raise InputError("prediction requires id and exactly one of output or error")
        if "error" in row and (not isinstance(row["error"], str) or not row["error"]):
            raise InputError("error must be a nonempty string")
        return key
    if "expected" not in row:
        raise InputError("case is missing expected")
    rule = row.get("rule", "exact")
    if rule not in ("exact", "contains", "number"):
        raise InputError("rule must be exact, contains, or number")
    allowed = {"id", "expected", "rule"}
    if rule == "contains" and (not isinstance(row["expected"], str) or row["expected"] == ""):
        raise InputError("contains requires a nonempty string as expected")
    if rule == "number":
        allowed.add("atol")
        if not isinstance(row["expected"], Decimal) or not isinstance(row.get("atol"), Decimal) or row["atol"] < 0:
            raise InputError("number requires numeric expected and nonnegative numeric atol")
    if row.keys() - allowed:
        raise InputError("unexpected field for this case/rule")
    return key


def load_rows(file, gold=False):
    """Validate a JSONL file; retain input order and reject duplicate IDs."""
    file = Path(file)
    rows = {}
    size = 0
    with file.open("rb") as stream:
        n = 0
        while raw := stream.readline(MAX_LINE + 1):
            n += 1
            size += len(raw)
            if len(raw) > MAX_LINE or size > MAX_BYTES:
                raise InputError(f"{file.name}:{n}: input exceeds byte limits")
            if not raw.strip():
                continue
            if len(rows) >= MAX_ROWS:
                raise InputError(f"{file.name}:{n}: too many records")
            row = _row(file, n, raw)
            try:
                key = _valid_shape(row, gold)
            except InputError as exc:
                raise InputError(f"{file.name}:{n}: {exc}") from None
            if key in rows:
                raise InputError(f"{file.name}:{n}: duplicate id {key!r}")
            rows[key] = row
    if gold and not rows:
        raise InputError(f"{file.name}: gold file must have at least one case")
    return rows


def _exact(a, b):
    # Compare iteratively so nested JSON booleans do not equal 1 or 0.
    pending = [(a, b)]
    while pending:
        left, right = pending.pop()
        if type(left) is not type(right):
            return False
        if isinstance(left, dict):
            if left.keys() != right.keys():
                return False
            pending.extend((v, right[k]) for k, v in left.items())
        elif isinstance(left, list):
            if len(left) != len(right):
                return False
            pending.extend(zip(left, right))
        elif left != right:
            return False
    return True


def score(case, prediction):
    if prediction is None:
        return "missing"
    if "error" in prediction:
        return "error"
    expected, actual, rule = case["expected"], prediction["output"], case.get("rule", "exact")
    if rule == "exact":
        ok = _exact(expected, actual)
    elif rule == "contains":
        ok = isinstance(actual, str) and expected in actual
    else:
        # Valid numbers have at most 48 coefficient digits and exponent in ±100.
        with localcontext() as ctx:
            ctx.prec = 256
            ok = isinstance(actual, Decimal) and abs(actual - expected) <= case["atol"]
    return "pass" if ok else "fail"


def compare(gold_file, baseline_file, candidate_file):
    gold = load_rows(gold_file, gold=True)
    before, after = load_rows(baseline_file), load_rows(candidate_file)
    for name, run in (("baseline", before), ("candidate", after)):
        unexpected = run.keys() - gold.keys()
        if unexpected:
            raise InputError(f"{name}: {len(unexpected)} unknown id(s); first: {min(unexpected)!r}")
    rows = []
    for key, case in gold.items():
        b, c = score(case, before.get(key)), score(case, after.get(key))
        outcome = ("still_pass" if c == "pass" else "regressed") if b == "pass" else (
            "fixed" if c == "pass" else "still_nonpass")
        rows.append({"id": key, "rule": case.get("rule", "exact"), "baseline": b, "candidate": c,
                     "change": outcome})
    summary = {"total": len(rows)}
    for field, categories in (("baseline", STATES), ("candidate", STATES), ("change", CHANGES)):
        counts = Counter(row[field] for row in rows)
        summary[field] = {state: counts[state] for state in categories}
    return {"schema_version": 1, "summary": summary, "cases": rows}
