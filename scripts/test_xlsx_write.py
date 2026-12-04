"""Tests for xlsx_write.py: the written file is read back with zipfile + xml.etree and with extract_text.py.

    python -B scripts/test_xlsx_write.py
"""
import contextlib
import io
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent))
import extract_text  # noqa: E402
import xlsx_write as xw  # noqa: E402

M = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"


def read_back(data):
    """{sheet name: [[(type, value), ...] per row]} with shared strings resolved; type is 's', 'n' or 'b'."""
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        for name in zf.namelist():
            if name.endswith((".xml", ".rels")):
                ET.fromstring(zf.read(name))  # every part is well-formed XML
        shared = ["".join(t.text or "" for t in si.iter(M + "t"))
                  for si in ET.fromstring(zf.read("xl/sharedStrings.xml")).findall(M + "si")]
        rels = {r.get("Id"): r.get("Target") for r in ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))}
        book = {}
        for sheet in ET.fromstring(zf.read("xl/workbook.xml")).find(M + "sheets"):
            root = ET.fromstring(zf.read("xl/" + rels[sheet.get(R + "id")]))
            rows = []
            for row in root.find(M + "sheetData"):
                cells = {}
                for c in row:
                    kind = c.get("t") or "n"
                    value = c.find(M + "v").text
                    cells[c.get("r")] = (kind, shared[int(value)] if kind == "s" else value, c.get("s"))
                rows.append(cells)
            book[sheet.get("name")] = (rows, root)
    return book


class XlsxWriteTests(unittest.TestCase):
    def test_round_trip_text_numbers_and_empty_cells(self):
        data = xw.workbook_bytes([("Tags", ["tag", "count", "share", "note"],
                                   [["FIT-101", 3, 0.25, None], ["0012", -7, 1e-9, ""], ["1E5", 0, 2.5, "ok"]])])
        rows, root = read_back(data)["Tags"]
        self.assertEqual([rows[0][r][1] for r in ("A1", "B1", "C1", "D1")], ["tag", "count", "share", "note"])
        self.assertEqual(rows[1], {"A2": ("s", "FIT-101", None), "B2": ("n", "3", None), "C2": ("n", "0.25", None)})
        self.assertEqual(rows[2]["A3"], ("s", "0012", None))   # a string that looks like a number stays text
        self.assertEqual(rows[3]["A4"], ("s", "1E5", None))
        self.assertEqual(rows[2]["B3"], ("n", "-7", None))
        self.assertEqual(float(rows[2]["C3"][1]), 1e-9)
        self.assertNotIn("D2", rows[1])                          # None and "" leave the cell empty
        self.assertNotIn("D3", rows[2])
        self.assertEqual(rows[3]["D4"][1], "ok")

    def test_header_is_bold_and_frozen_and_columns_have_widths(self):
        data = xw.workbook_bytes([("S", ["a", "b"], [["x" * 200, 1]])])
        rows, root = read_back(data)["S"]
        self.assertEqual({c[2] for c in rows[0].values()}, {"1"})
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            styles = ET.fromstring(zf.read("xl/styles.xml"))
        fonts = styles.find(M + "fonts").findall(M + "font")
        xf = styles.find(M + "cellXfs").findall(M + "xf")[1]
        self.assertIsNotNone(fonts[int(xf.get("fontId"))].find(M + "b"))
        pane = root.find(f"{M}sheetViews/{M}sheetView/{M}pane")
        self.assertEqual((pane.get("ySplit"), pane.get("state"), pane.get("topLeftCell")), ("1", "frozen", "A2"))
        widths = [float(c.get("width")) for c in root.find(M + "cols")]
        self.assertEqual(widths, [xw.MAX_WIDTH, xw.MIN_WIDTH])

    def test_escaping_and_illegal_characters(self):
        nasty = 'a < b & c > "d" \'e\' </t><x>'
        data = xw.workbook_bytes([("S", ["h"], [[nasty], ["bell\x07 null\x00 ok\x0b￾"], ["line1\r\nline2\rline3"],
                                                ["  padded  "], ["_x000D_ as typed"], ["é中\U0001f600"]])])
        rows, _ = read_back(data)["S"]
        got = [next(iter(r.values()))[1] for r in rows[1:]]
        self.assertEqual(got[0], nasty)
        self.assertEqual(got[1], "bell null ok")
        self.assertEqual(got[2], "line1\nline2\nline3")
        self.assertEqual(got[3], "  padded  ")
        self.assertEqual(got[4], "_x005F_x000D_ as typed")   # the escape a spreadsheet reads back as "_x000D_"
        self.assertEqual(got[5], "é中\U0001f600")

    def test_special_values(self):
        data = xw.workbook_bytes([("S", ["h"], [[True], [False], [float("nan")], [float("inf")], [10 ** 20]])])
        rows, _ = read_back(data)["S"]
        got = [next(iter(r.values()))[:2] for r in rows[1:]]
        self.assertEqual(got, [("b", "1"), ("b", "0"), ("s", "nan"), ("s", "inf"), ("s", str(10 ** 20))])
        with self.assertRaises(xw.InputError):
            xw.workbook_bytes([("S", ["h"], [[object()]])])
        with self.assertRaises(xw.InputError):
            xw.workbook_bytes([("S", ["h"], [["x" * (xw.MAX_CELL_CHARS + 1)]])])
        with self.assertRaises(xw.InputError):
            xw.workbook_bytes([])
        with self.assertRaises(xw.InputError):
            xw.workbook_bytes([("S", ["h"], ["not a list of cells"])])

    def test_sheet_name_rules(self):
        names = xw.sheet_names(["a/b\\c:d*e?f[g]h", "", "'quoted'", "x" * 40, "x" * 40, "Data", "data", "History",
                                None, "Tom & <Jerry>"])
        self.assertEqual(names[0], "a_b_c_d_e_f_g_h")
        self.assertEqual(names[1], "Sheet")
        self.assertEqual(names[2], "quoted")
        self.assertEqual(names[3], "x" * 31)
        self.assertEqual(names[4], "x" * 27 + " (2)")
        self.assertEqual(names[5:7], ["Data", "data (2)"])
        self.assertEqual(names[7], "History_")
        self.assertEqual(names[8], "Sheet (2)")
        self.assertTrue(all(len(n) <= 31 for n in names))
        self.assertEqual(len({n.lower() for n in names}), len(names))
        book = read_back(xw.workbook_bytes([(n, ["h"], []) for n in ["Tom & <Jerry>", 'say "hi"']]))
        self.assertEqual(list(book), ["Tom & <Jerry>", 'say "hi"'])

    def test_same_input_same_bytes(self):
        sheets = [("A", ["x", "y"], [["p", 1], ["q", 2.5]]), ("B", ["z"], [["p"]])]
        first = xw.workbook_bytes(sheets)
        self.assertEqual(first, xw.workbook_bytes(sheets))
        with zipfile.ZipFile(io.BytesIO(first)) as zf:
            self.assertIsNone(zf.testzip())
            self.assertEqual({i.date_time for i in zf.infolist()}, {xw.ZIP_TIME})
            self.assertEqual(zf.namelist()[0], "[Content_Types].xml")
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(xw.write_workbook(Path(d) / "a.xlsx", sheets), ["A", "B"])
            self.assertEqual((Path(d) / "a.xlsx").read_bytes(), first)

    def test_extract_text_reads_the_workbook(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "book.xlsx"
            xw.write_workbook(path, [("Tags", ["tag", "n"], [["0012", 5], ["A & B", 1.5]]), ("It's", ["k"], [["v"]])])
            result = extract_text.extract(path)
        self.assertEqual(result.status, "ok", result.warnings)
        self.assertEqual(result.format, "xlsx")
        got = dict(result.segments)
        self.assertEqual(got["sheet 'Tags' cell A2"], "0012")
        self.assertEqual(got["sheet 'Tags' cell B2"], "5")
        self.assertEqual(got["sheet 'Tags' cell A3"], "A & B")
        self.assertEqual(got["sheet 'Tags' cell B3"], "1.5")
        self.assertEqual(got["sheet 'It''s' cell A2"], "v")

    def test_cli_writes_csv_values_as_text(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "a.csv").write_text("tag,value\n0012,1E5\n\"FIT-101, spare\",7\n", encoding="utf-8", newline="")
            (d / "b.csv").write_text("﻿only\n", encoding="utf-8")
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = xw.main(["--out", str(d / "o.xlsx"), "--sheet", f"First={d / 'a.csv'}",
                                "--sheet", f"First={d / 'b.csv'}"])
                bad = xw.main(["--out", str(d / "p.xlsx"), "--sheet", "no-equals-sign"])
                missing = xw.main(["--out", str(d / "p.xlsx"), "--sheet", f"X={d / 'none.csv'}"])
            self.assertEqual((code, bad, missing), (0, 2, 2))
            self.assertIn("error:", err.getvalue())
            self.assertFalse((d / "p.xlsx").exists())
            book = read_back((d / "o.xlsx").read_bytes())
        self.assertEqual(list(book), ["First", "First (2)"])
        rows, _ = book["First"]
        self.assertEqual([rows[1][r][:2] for r in ("A2", "B2")], [("s", "0012"), ("s", "1E5")])
        self.assertEqual([rows[2][r][:2] for r in ("A3", "B3")], [("s", "FIT-101, spare"), ("s", "7")])
        self.assertEqual(book["First (2)"][0][0]["A1"][1], "only")


if __name__ == "__main__":
    unittest.main()
