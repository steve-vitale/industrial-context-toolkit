"""Tests for flow_balance.py: a consistency check of flow numbers already written on documents.

    python -B scripts/test_flow_balance.py
"""
import contextlib
import csv
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import flow_balance as fb  # noqa: E402


def rows(text):
    """'S1 FEED>TK-1 100 m3/h' lines -> stream rows; '-' is a blank end."""
    out = []
    for line in text.strip().splitlines():
        stream, ends, flow, *units = line.split()
        frm, to = ends.split(">")
        out.append({"stream": stream, "from": "" if frm == "-" else frm, "to": "" if to == "-" else to,
                    "flow": "" if flow == "?" else flow, "units": " ".join(units)})
    return out


def node(result, name):
    return next(n for n in result["nodes"] if n["node"] == name)


class FlowBalanceTests(unittest.TestCase):
    def test_balanced_table(self):
        r = fb.check(rows("""
            S1 ->TK-1 100 m3/h
            S2 TK-1>P-1 100 m3/h
            S3 P-1>- 60.5 m3/h
            S4 P-1>- 39.5 M3/H
        """))
        self.assertEqual(r["counts"], {"balanced": 2, "imbalance": 0, "cannot_check": 0, "not_checked": 0,
                                       "streams_cannot_be_used": 0})
        self.assertEqual(node(r, "P-1")["in_total"], "100")
        self.assertEqual(node(r, "P-1")["out_total"], "100")
        self.assertEqual(node(r, "P-1")["difference_pct"], "0")
        self.assertEqual(r["system"]["status"], "balanced")
        review = fb.review_rows(r)
        self.assertEqual([x["node"] for x in review], ["(system)"])   # only the system row when all agree

    def test_imbalance_is_reported_with_the_streams(self):
        r = fb.check(rows("""
            S1 ->TK-1 100 m3/h
            S2 TK-1>P-1 100 m3/h
            S3 P-1>- 90 m3/h
        """))
        p = node(r, "P-1")
        self.assertEqual((p["status"], p["in_total"], p["out_total"], p["difference"], p["difference_pct"]),
                         ("imbalance", "100", "90", "10", "10"))
        self.assertIn("more than 2%", p["why"])
        self.assertEqual(node(r, "TK-1")["status"], "balanced")
        self.assertEqual(r["system"]["status"], "imbalance")
        review = {x["node"]: x for x in fb.review_rows(r)}
        self.assertEqual(set(review), {"P-1", "(system)"})
        self.assertEqual(review["P-1"]["streams"], "+S2 -S3")

    def test_tolerance_edge(self):
        at_edge = rows("S1 ->N 100 kg/h\nS2 N>- 98 kg/h")
        self.assertEqual(node(fb.check(at_edge), "N")["status"], "balanced")        # exactly 2%: not more than 2%
        over = rows("S1 ->N 100 kg/h\nS2 N>- 97.99 kg/h")
        self.assertEqual(node(fb.check(over), "N")["status"], "imbalance")
        self.assertEqual(node(fb.check(over, tolerance_pct=5), "N")["status"], "balanced")
        self.assertEqual(node(fb.check(at_edge, tolerance_pct=0), "N")["status"], "imbalance")
        gain = rows("S1 ->N 98 kg/h\nS2 N>- 100 kg/h")                              # out larger than in
        n = node(fb.check(gain), "N")
        self.assertEqual((n["status"], n["difference"]), ("balanced", "-2"))
        self.assertEqual(node(fb.check(rows("S1 ->N 0.1 kg/h\nS2 N>M 0.2 kg/h\nS3 N>- -0.1 kg/h")), "M")["status"],
                         "not checked")
        for bad in (-1, "abc", float("nan")):
            with self.assertRaises(fb.InputError):
                fb.check(at_edge, tolerance_pct=bad)

    def test_decimal_sums_do_not_drift(self):
        r = fb.check(rows("S1 ->N 0.1 t/h\nS2 ->N 0.2 t/h\nS3 N>- 0.3 t/h"), tolerance_pct=0)
        self.assertEqual((node(r, "N")["status"], node(r, "N")["in_total"]), ("balanced", "0.3"))

    def test_mixed_units_are_not_converted(self):
        r = fb.check(rows("""
            S1 ->MIX 100 m3/h
            S2 ->MIX 5 kg/h
            S3 MIX>- 105 m3/h
        """))
        m = node(r, "MIX")
        self.assertEqual(m["status"], "cannot check")
        self.assertIn("more than one unit", m["why"])
        self.assertIn("kg/h (S2)", m["why"])
        self.assertIsNone(m["in_total"])
        self.assertEqual(r["system"]["status"], "cannot check")
        self.assertEqual(r["counts"]["streams_cannot_be_used"], 0)

    def test_rows_that_cannot_be_used_are_listed_with_reasons(self):
        r = fb.check(rows("""
            S1 ->A 100 m3/h
            S2 A>B abt-40 m3/h
            S3 A>C 60 m3/h
            S4 C>- 60 m3/h
            S5 B>- 1,200 m3/h
            S6 C>D ? m3/h
            S7 D>- 10
            S8 D>D 5 m3/h
            S9 ->- 5 m3/h
            S3 X>Y 1 m3/h
        """))
        why = {s["stream"] + ":" + str(s["line"]): s["why"] for s in r["cannot_check_streams"]}
        self.assertEqual(len(why), 8)
        self.assertIn("not a plain number", why["S2:3"])
        self.assertIn("not a plain number", why["S5:6"])
        self.assertIn("used 2 times", why["S3:4"])
        self.assertIn("used 2 times", why["S3:11"])
        self.assertIn("no flow", why["S6:7"])
        self.assertIn("no units", why["S7:8"])
        self.assertIn("same node", why["S8:9"])
        self.assertIn("no from and no to", why["S9:10"])
        for name in ("A", "B", "C", "D", "X", "Y"):   # every node a bad row touches cannot be checked
            self.assertEqual(node(r, name)["status"], "cannot check", name)
        self.assertIn("stream S2", node(r, "A")["why"])
        self.assertEqual(r["system"]["status"], "cannot check")
        review = fb.review_rows(r)
        self.assertEqual(sum(1 for x in review if x["node"] == ""), 8)       # one row per unusable stream row
        self.assertEqual({x["status"] for x in review}, {"cannot check"})
        self.assertEqual(r["counts"]["balanced"], 0)

    def test_recycle_loop(self):
        table = rows("""
            F1 ->MIX 100 kg/h
            F2 MIX>RX 150 kg/h
            F3 RX>SEP 150 kg/h
            R1 SEP>MIX 50 kg/h
            P1 SEP>- 100 kg/h
        """)
        r = fb.check(table)
        self.assertEqual([n["status"] for n in r["nodes"]], ["balanced"] * 3)
        self.assertEqual(node(r, "MIX")["in_total"], "150")
        self.assertEqual((r["system"]["in_total"], r["system"]["out_total"], r["system"]["status"]),
                         ("100", "100", "balanced"))
        table[3]["flow"] = "40"   # the recycle number disagrees with both ends
        r = fb.check(table)
        self.assertEqual({n["node"]: n["status"] for n in r["nodes"]},
                         {"MIX": "imbalance", "RX": "balanced", "SEP": "imbalance"})
        self.assertEqual(r["system"]["status"], "balanced")

    def test_nodes_with_one_side_only_and_tables_without_feeds(self):
        r = fb.check(rows("S1 A>B 10 l/min\nS2 B>C 10 l/min"))
        self.assertEqual({n["node"]: n["status"] for n in r["nodes"]},
                         {"A": "not checked", "B": "balanced", "C": "not checked"})
        self.assertEqual(r["system"]["status"], "not checked")
        self.assertIn("no feed", r["system"]["why"])
        self.assertEqual([x["node"] for x in fb.review_rows(r)], ["(system)"])

    def test_cli_files_and_exit_codes(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "s.csv").write_text("﻿Stream,From,To,Flow,Units,Source,Locator\n"
                                     "S1,,TK-1,100,m3/h,PFD-001 rev B,stream table row 1\n"
                                     "S2,TK-1,,90,m3/h,PFD-001 rev B,stream table row 2\n"
                                     ",,,,,,\n"
                                     "S3,TK-1,,n/a,m3/h,line list,row 14\n", encoding="utf-8")
            (d / "bad.csv").write_text("stream,from,to\nS1,A,B\n", encoding="utf-8")
            (d / "empty.csv").write_text("stream,from,to,flow,units\n", encoding="utf-8")
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                ok = fb.main([str(d / "s.csv"), "--out", str(d / "o")])
                codes = [fb.main([str(d / name), "--out", str(d / "x")]) for name in ("bad.csv", "empty.csv", "no.csv")]
                codes.append(fb.main([str(d / "s.csv"), "--out", str(d / "x"), "--tolerance-pct", "-3"]))
            self.assertEqual(ok, 0)   # ran, even though it found problems
            self.assertEqual(codes, [2, 2, 2, 2])
            self.assertEqual(err.getvalue().count("error: "), 4)
            self.assertIn("missing: flow, units", err.getvalue())
            self.assertFalse((d / "x").exists())
            self.assertIn("3 streams, 1 nodes", out.getvalue())
            data = (d / "o" / "flow_balance_review.csv").read_bytes()
            self.assertNotIn(b"\r", data)
            review = list(csv.DictReader(io.StringIO(data.decode("utf-8"))))
            self.assertEqual(tuple(review[0]), fb.REVIEW_COLS)
            self.assertEqual([(x["node"], x["status"]) for x in review],
                             [("", "cannot check"), ("TK-1", "cannot check"), ("(system)", "cannot check")])
            self.assertIn("[line list, row 14]", review[0]["why"])
            summary = json.loads((d / "o" / "flow_balance_summary.json").read_text(encoding="utf-8"))
            self.assertEqual(summary["schema"], "flow-balance-1")
            self.assertEqual(summary["input"]["file"], "s.csv")
            self.assertEqual(summary["nodes"][0]["streams"][0]["source"], "PFD-001 rev B")
            self.assertIn("decided", summary["note"])
            again = fb.check_file(d / "s.csv")
            self.assertEqual(fb.review_csv(again).encode("utf-8"), data)

    def test_docstring_says_what_it_is_not(self):
        self.assertIn("NOT an engineering calculation", fb.__doc__)
        self.assertIn("decides nothing", fb.__doc__)


if __name__ == "__main__":
    unittest.main()
