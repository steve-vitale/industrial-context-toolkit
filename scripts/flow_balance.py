"""Check whether the flow numbers already written on a set of documents add up at each node. A consistency check.

    python scripts/flow_balance.py streams.csv --out out/flow-balance
    python scripts/flow_balance.py streams.csv --out out/flow-balance --tolerance-pct 5

This is NOT an engineering calculation. It only adds up numbers a person has already copied from the documents
(a flow diagram's stream table, a datasheet, a line list) and says where the total into a node differs from the total
out of it. It computes no flow, converts no unit, assumes no density and decides nothing: an imbalance may be a typing
slip, a stream missing from the table, two documents at different revisions, or a real accumulation or reaction that
the table was never meant to balance. Every row it writes is a place for a person to look.

Input: a stream table CSV with the columns

    stream,from,to,flow,units[,source,locator]

- `stream`  the stream's id; each id may appear once.
- `from`, `to`  node ids (tags). A blank `from` is a feed into the system; a blank `to` is a product or outlet.
- `flow`  a plain number ("1200", "12.5", "1.2e3"). "1,200", "abt 40" or a blank are not read as numbers.
- `units`  as written. Units are compared as text (ignoring upper/lower case and spaces), never converted.
- `source`, `locator`  optional: the document and the place in it the number was read from; carried to the output.

What is compared:

- each node with at least one stream in and one stream out: total in against total out. They differ when
  |in - out| / max(in, out) x 100 is MORE than --tolerance-pct (default 2.0; exactly at the tolerance is balanced);
- the whole system: total of the feeds against total of the products/outlets.

What cannot be checked is reported with the reason, never skipped and never repaired: a flow that is not a number,
a negative flow, blank units, a stream id used twice, a stream with no `from` and no `to` or with the same node at
both ends, and a node whose streams are in more than one unit. A node touched by a stream that cannot be used is
itself "cannot check", because its total would be incomplete.

Output (in --out): `flow_balance_review.csv` with the rows that need a person,

    node,in_total,out_total,difference,difference_pct,units,status,why,streams

(status `imbalance` or `cannot check`; the `(system)` row is always there, with status `balanced`, `imbalance`,
`cannot check` or `not checked`), and `flow_balance_summary.json` with every node, balanced ones included.
Exit code 0 when the check ran, even with imbalances; 2 when the input cannot be read. Stdlib only.

    read_streams(path)                       rows from the CSV (line numbers kept)
    check(rows, tolerance_pct=2.0)           the result (a dict; see RESULT_SCHEMA)
    check_file(path, tolerance_pct=2.0)      read_streams + check, with the input file's name and hash
    review_rows(result)                      the review CSV's rows as dicts
    review_csv(result)                       the review CSV as text
    write_outputs(result, out_dir)           write both files; returns their paths
"""
import argparse
import csv
import hashlib
import io
import json
import re
import sys
from decimal import Decimal
from pathlib import Path

RESULT_SCHEMA = "flow-balance-1"
REQUIRED = ("stream", "from", "to", "flow", "units")
OPTIONAL = ("source", "locator")
REVIEW_COLS = ("node", "in_total", "out_total", "difference", "difference_pct", "units", "status", "why", "streams")
NUMBER = re.compile(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?")
SYSTEM = "(system)"
BALANCED, IMBALANCE, CANNOT, NOT_CHECKED = "balanced", "imbalance", "cannot check", "not checked"
NOTE = ("Consistency check only: adds up flow numbers already written on the documents and lists where they do not "
        "agree. Nothing is calculated, converted or decided; every row is for a person to look at.")


class InputError(Exception):
    pass


def read_streams(path):
    """The stream table as a list of dicts (text values, stripped), each with its CSV line number under 'line'."""
    try:
        text = Path(path).read_bytes().decode("utf-8-sig")
    except UnicodeDecodeError:
        raise InputError(f"{path}: not UTF-8 text") from None
    try:
        reader = csv.DictReader(io.StringIO(text, newline=""))
        fields = [(f or "").strip().lower() for f in (reader.fieldnames or [])]
        missing = [c for c in REQUIRED if c not in fields]
        if missing:
            raise InputError(f"{path}: the stream table needs the columns {','.join(REQUIRED)} "
                             f"(missing: {', '.join(missing)})")
        reader.fieldnames = fields
        rows = []
        for raw in reader:
            if not any((v or "").strip() for k, v in raw.items() if k is not None and isinstance(v, str)):
                continue  # an empty line
            row = {c: (raw.get(c) or "").strip() for c in REQUIRED + OPTIONAL}
            row["line"] = reader.line_num
            rows.append(row)
    except csv.Error as exc:
        raise InputError(f"{path}: not a readable CSV ({exc})") from None
    if not rows:
        raise InputError(f"{path}: the stream table has no rows")
    return rows


def _tolerance(value):
    try:
        tol = Decimal(str(value))
    except ArithmeticError:
        raise InputError(f"tolerance must be a number of percent (got {value!r})") from None
    if not tol.is_finite() or tol < 0:
        raise InputError(f"tolerance must be zero or more percent (got {value!r})")
    return tol


def _plain(number):
    """A Decimal as plain text: no exponent, no trailing zeros."""
    if number is None:
        return ""
    text = format(number.normalize(), "f")
    return "0" if text in ("-0", "") else text


def _unit_key(units):
    return re.sub(r"\s+", "", units).casefold()


def _name(row):
    return row["stream"] or f"(line {row['line']})"


def _row_problem(row, id_count):
    """Why this stream row cannot be used, or None."""
    if not row["stream"]:
        return "has no stream id"
    if id_count[row["stream"]] > 1:
        return f"stream id {row['stream']} is used {id_count[row['stream']]} times"
    if not row["from"] and not row["to"]:
        return "has no from and no to"
    if row["from"] and row["from"] == row["to"]:
        return f"has the same node ({row['from']}) at both ends"
    if not row["flow"]:
        return "has no flow"
    if not NUMBER.fullmatch(row["flow"]):
        return f"flow {row['flow']!r} is not a plain number"
    if Decimal(row["flow"]) < 0:
        return f"flow {row['flow']} is negative (the direction is unclear)"
    if not row["units"]:
        return "has no units"
    return None


def _compare(label, ins, outs, bad, tol):
    """One comparison (a node, or the whole system): totals, difference and status."""
    streams = [dict(direction=d, stream=_name(r), flow=r["flow"], units=r["units"], line=r["line"],
                    **{k: r[k] for k in OPTIONAL if r[k]})
               for d, group in (("in", ins), ("out", outs)) for r in group]
    entry = {"node": label, "in_total": None, "out_total": None, "difference": None, "difference_pct": None,
             "units": "", "status": NOT_CHECKED, "why": "", "streams": streams}
    unusable = [(r, bad[id(r)]) for r in ins + outs if id(r) in bad]
    if unusable:
        entry["status"] = CANNOT
        entry["why"] = "; ".join(f"stream {_name(r)} (line {r['line']}) {why}" for r, why in unusable) + \
                       "; the total would be incomplete"
        return entry
    if not ins or not outs:
        entry["why"] = ("no stream in and no stream out" if not ins and not outs else
                        f"only streams {'out' if not ins else 'in'}; nothing to compare")
        if ins or outs:
            keys = {_unit_key(r["units"]) for r in ins + outs}
            if len(keys) == 1:
                total = sum((Decimal(r["flow"]) for r in ins + outs), Decimal(0))
                entry["in_total" if ins else "out_total"] = _plain(total)
                entry["units"] = (ins + outs)[0]["units"]
        return entry
    by_unit = {}
    for r in ins + outs:
        by_unit.setdefault(_unit_key(r["units"]), []).append(r)
    if len(by_unit) > 1:
        entry["status"] = CANNOT
        entry["why"] = "streams are in more than one unit: " + " and ".join(
            f"{group[0]['units']} ({', '.join(_name(r) for r in group)})" for group in by_unit.values()) + \
            "; nothing is converted"
        return entry
    units = ins[0]["units"]
    total_in = sum((Decimal(r["flow"]) for r in ins), Decimal(0))
    total_out = sum((Decimal(r["flow"]) for r in outs), Decimal(0))
    diff = total_in - total_out
    larger = max(total_in, total_out)
    pct = abs(diff) / larger * 100 if larger else Decimal(0)
    shown = pct.quantize(Decimal("0.001"))
    entry.update(in_total=_plain(total_in), out_total=_plain(total_out), difference=_plain(diff),
                 difference_pct=_plain(shown), units=units)
    sides = (f"in {_plain(total_in)} {units} ({', '.join(_name(r) for r in ins)}) against out {_plain(total_out)} "
             f"{units} ({', '.join(_name(r) for r in outs)})")
    if pct > tol:
        entry["status"] = IMBALANCE
        entry["why"] = f"{sides}: differs by {_plain(abs(diff))} {units} ({_plain(shown)}%), more than {_plain(tol)}%"
    else:
        entry["status"] = BALANCED
        entry["why"] = f"{sides}: within {_plain(tol)}%"
    return entry


def check(rows, tolerance_pct=2.0):
    """Compare total in against total out at every node and for the whole system. rows: dicts with the stream table's
    columns (as read_streams returns them; 'line' is optional). Returns the result dict; nothing is written."""
    tol = _tolerance(tolerance_pct)
    table = []
    for n, raw in enumerate(rows, 2):
        if not isinstance(raw, dict):
            raise InputError("each stream row must be a dict of the stream table's columns")
        row = {c: str(raw.get(c) if raw.get(c) is not None else "").strip() for c in REQUIRED + OPTIONAL}
        row["line"] = raw.get("line") or n
        table.append(row)
    if not table:
        raise InputError("the stream table has no rows")
    id_count = {}
    for r in table:
        if r["stream"]:
            id_count[r["stream"]] = id_count.get(r["stream"], 0) + 1
    bad = {}
    for r in table:
        why = _row_problem(r, id_count)
        if why:
            bad[id(r)] = why
    order, ins, outs = [], {}, {}
    for r in table:
        for node in (r["from"], r["to"]):
            if node and node not in ins:
                order.append(node)
                ins[node], outs[node] = [], []
        if r["from"] and r["from"] == r["to"]:
            ins[r["from"]].append(r)  # a stream with the same node at both ends: listed once, the node cannot check
            continue
        if r["to"]:
            ins[r["to"]].append(r)
        if r["from"]:
            outs[r["from"]].append(r)
    nodes = [_compare(node, ins[node], outs[node], bad, tol) for node in order]
    feeds = [r for r in table if not r["from"] and (r["to"] or id(r) in bad)]
    products = [r for r in table if not r["to"] and r["from"]]
    system = _compare(SYSTEM, feeds, products, bad, tol)
    if system["status"] == NOT_CHECKED:
        system["why"] = ("the table has no feed (blank from) and no product or outlet (blank to)"
                         if not feeds and not products else
                         f"the table has no {'feed (blank from)' if not feeds else 'product or outlet (blank to)'}; "
                         "nothing to compare")
    cannot_rows = [{"stream": _name(r), "line": r["line"], "from": r["from"], "to": r["to"], "flow": r["flow"],
                    "units": r["units"], "why": why, **{k: r[k] for k in OPTIONAL if r[k]}}
                   for r in table for why in [bad.get(id(r))] if why]
    counts = {s: sum(1 for n in nodes if n["status"] == s) for s in (BALANCED, IMBALANCE, CANNOT, NOT_CHECKED)}
    return {"schema": RESULT_SCHEMA, "note": NOTE, "tolerance_pct": _plain(tol), "streams": len(table),
            "nodes_total": len(nodes),
            "counts": {"balanced": counts[BALANCED], "imbalance": counts[IMBALANCE], "cannot_check": counts[CANNOT],
                       "not_checked": counts[NOT_CHECKED], "streams_cannot_be_used": len(cannot_rows)},
            "system": system, "nodes": nodes, "cannot_check_streams": cannot_rows}


def check_file(path, tolerance_pct=2.0):
    """read_streams + check; the result also names the input file and its SHA-256."""
    rows = read_streams(path)
    result = check(rows, tolerance_pct)
    result["input"] = {"file": Path(path).name, "sha256": hashlib.sha256(Path(path).read_bytes()).hexdigest()}
    return result


def review_rows(result):
    """The rows that need a person: stream rows that cannot be used, nodes that differ or cannot be checked, and
    the whole-system row (always)."""
    out = []
    for s in result["cannot_check_streams"]:
        where = ", ".join(x for x in (s.get("source"), s.get("locator")) if x)
        out.append({"node": "", "in_total": "", "out_total": "", "difference": "", "difference_pct": "",
                    "units": s["units"], "status": CANNOT,
                    "why": f"stream {s['stream']} (line {s['line']}) {s['why']}" + (f" [{where}]" if where else ""),
                    "streams": s["stream"]})
    for entry in result["nodes"] + [result["system"]]:
        if entry["status"] in (IMBALANCE, CANNOT) or entry["node"] == SYSTEM:
            row = {c: entry[c] if entry[c] is not None else "" for c in REVIEW_COLS if c != "streams"}
            row["streams"] = " ".join(("+" if s["direction"] == "in" else "-") + s["stream"] for s in entry["streams"])
            out.append(row)
    return out


def review_csv(result):
    """The review CSV as text (LF line ends). In `streams`, +ID is a stream in and -ID a stream out."""
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=REVIEW_COLS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(review_rows(result))
    return buffer.getvalue()


def write_outputs(result, out_dir):
    """Write flow_balance_review.csv and flow_balance_summary.json into out_dir; returns (csv path, json path)."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    csv_path, json_path = out_dir / "flow_balance_review.csv", out_dir / "flow_balance_summary.json"
    csv_path.write_text(review_csv(result), encoding="utf-8", newline="\n")
    json_path.write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return csv_path, json_path


def summary_line(result):
    c, s = result["counts"], result["system"]
    return (f"{result['streams']} streams, {result['nodes_total']} nodes: {c['balanced']} balanced, "
            f"{c['imbalance']} differ by more than {result['tolerance_pct']}%, {c['cannot_check']} cannot check, "
            f"{c['not_checked']} with nothing to compare; {c['streams_cannot_be_used']} stream row(s) cannot be "
            f"used; system: {s['status']}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("streams", help="stream table CSV: stream,from,to,flow,units[,source,locator]")
    ap.add_argument("--out", required=True, help="folder for flow_balance_review.csv and flow_balance_summary.json")
    ap.add_argument("--tolerance-pct", default="2.0",
                    help="a node is reported when in and out differ by more than this percent (default 2.0)")
    a = ap.parse_args(argv)
    try:
        result = check_file(a.streams, a.tolerance_pct)
        csv_path, _ = write_outputs(result, a.out)
    except (InputError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(summary_line(result))
    print(f"wrote {csv_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
