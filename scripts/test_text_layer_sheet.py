"""Tests for text_layer_sheet.py: a PDF page's text layer -> a one-map sheet read with tags only.

    python -B scripts/test_text_layer_sheet.py

The PDF is made in the test with PyMuPDF (the tests that need it are skipped when it is not installed). The page is
stored turned by 270 degrees, the way many CAD exports store a landscape sheet, so the tests also prove that zones
and boxes are those of the page as displayed.
"""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import one_map as om  # noqa: E402
import text_layer_sheet as tls  # noqa: E402

try:
    import pymupdf as fitz
except ImportError:
    try:
        import fitz
    except ImportError:
        fitz = None

W, H, SIZE, STEP = 1224, 792, 8, 13
FILLER = "THE CONTRACTOR SHALL CHECK ALL FIELD DIMENSIONS AND REPORT ANY DIFFERENCE BEFORE WORK"


def quiet(fn, *a, **k):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        return fn(*a, **k)


def make_pdf(path):
    """Page 1: a small drawing with a text layer. Page 2: a title-block-only page (too few words)."""
    doc = fitz.open()
    page = doc.new_page(width=H, height=W)
    page.set_rotation(270)

    def put(x, y, text, sideways=False):  # x, y: the text's baseline start on the page as displayed
        page.insert_text(fitz.Point(x, y) * page.derotation_matrix, text, fontsize=SIZE,
                         rotate=0 if sideways else 270)

    def bubble(x, y, letters, number):  # letters over a centred number
        shift = (fitz.get_text_length(letters, fontsize=SIZE) - fitz.get_text_length(number, fontsize=SIZE)) / 2
        put(x, y, letters)
        put(x + shift, y + STEP, number)

    bubble(280, 200, "FIT", "101")            # a tag split over two lines
    bubble(500, 200, "PSV", "301")
    bubble(700, 200, "TE", "410")             # the same bubble twice in the drawing
    bubble(700, 300, "TE", "410")
    put(300, 400, "660-TK-001")               # an area-numbered tag with its name under it
    put(300, 400 + STEP, "REACTION")
    put(300, 400 + 2 * STEP, "TANK")
    put(400, 440, "660-BX-003")               # area-numbered, letters the repo has no rule for
    put(500, 400, "P-101")
    put(500, 440, "P-2-3-1")                  # letters and several short number groups
    put(600, 440, "LE/LT-2-1-1")              # two letter codes sharing one number
    put(800, 440, "BF-600")                   # a site's own valve letters
    put(600, 400, "LT 205")                   # letters then number on one line
    put(700, 400, "MB-01")                    # letters the repo has no rule for
    put(800, 400, "P-102A/B")                 # names two tags
    put(900, 400, "PI")                       # instrument letters with no number
    put(950, 400, "NC")                       # a valve position, not instrument letters
    put(500, 500, '4"-PW-100-012-CS')         # a line number: not a tag, and not taken apart
    put(60, 300, "TK-777", sideways=True)     # a tag printed sideways
    put(1000, 120, "TO CLARIFIER")            # an off-page connector label: a drawing number and a tag from there
    put(1000, 120 + STEP, "100-PI-002")
    put(1000, 120 + 2 * STEP, "100-TK-005")
    put(60, 560, "NOTES:")
    put(60, 560 + STEP, "1. VERIFY THE RANGE OF FIT-101 WITH THE VENDOR BEFORE START UP.")
    put(60, 560 + 2 * STEP, "2. HAND VALVE HV-900 IS LOCKED OPEN, Suite 101 HOLDS THE KEY.")
    for n in range(11):
        put(60, 560 + (3 + n) * STEP, f"{n + 3}. {FILLER}.")
    put(1000, 700, "PROJECT: EXAMPLE PLANT")  # title block
    put(1000, 715, "TITLE: SMALL DRAWING")
    put(1000, 730, "SCALE: NTS")
    put(1000, 745, "DATE: 2026")
    put(1000, 760, "REV. 0")
    put(1100, 760, "SHEET NO.")
    put(1100, 775, "100-PI-001")
    page = doc.new_page(width=W, height=H)
    page.insert_text((1000, 700), "PROJECT: EXAMPLE PLANT TITLE: COVER SHEET SCALE: NTS DATE: 2026 REV. 0 FIT-101",
                     fontsize=SIZE)
    doc.save(str(path))
    doc.close()


def build_site(tmp, read, sheet, **conventions):
    """A one-unit site around one sheet read, built by one_map itself; returns (graph, review rows)."""
    (tmp / "sheets").mkdir()
    (tmp / "sheets" / "s.json").write_text(json.dumps(read), encoding="utf-8")
    (tmp / "register.csv").write_text("sheet,rev,plant,unit,owner,path\n"
                                      f"{sheet},0,P1,U1,Doc control,sheets/s.json\n", encoding="utf-8")
    (tmp / "site.json").write_text(json.dumps({
        "schema": "one-map-site-1", "site": {"id": "S", "name": "small"},
        "plants": [{"id": "P1", "units": [{"id": "U1"}]}], "record_owners": {"pid": "Doc control"},
        "drawing_register": "register.csv", **conventions}), encoding="utf-8")
    g, _, rows, _ = quiet(om.build, tmp / "site.json", tmp / "out")
    return g, rows


@unittest.skipUnless(fitz, "PyMuPDF is not installed")
class FromAPdf(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.dir = Path(cls.tmp.name)
        cls.pdf = cls.dir / "set.pdf"
        make_pdf(cls.pdf)
        cls.read = tls.text_layer_sheet(cls.pdf, page=1, sheet="100-PI-001", revision="0", plant="P1", unit="U1")
        cls.items = {s: {} for s in ("equipment", "instruments")}
        for s in cls.items:
            for it in cls.read[s]:
                cls.items[s].setdefault(it["tag"], []).append(it)
        cls.mentions = {}
        for m in cls.read["possible_mentions"]:
            cls.mentions.setdefault(m["text"], []).append(m)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_tags_are_joined_and_put_in_their_sections(self):
        self.assertEqual(set(self.items["equipment"]), {"660-TK-001", "660-BX-003", "P-101", "P-2-3-1", "TK-777"})
        self.assertEqual(set(self.items["instruments"]), {"FIT-101", "PSV-301", "TE-410", "LT-205", "MB-01", "BF-600"})
        fit = self.items["instruments"]["FIT-101"][0]
        self.assertEqual((fit["printed_tag"], fit["tag_status"]), ("FIT 101", "as_extracted"))
        self.assertIn("bubble", fit["how_found"])
        self.assertIn("letters then number", self.items["instruments"]["LT-205"][0]["how_found"])
        self.assertIn("equipment prefix", self.items["equipment"]["660-TK-001"][0]["how_found"])
        self.assertIn("area-numbered", self.items["equipment"]["660-BX-003"][0]["how_found"])
        self.assertIn("section unclear", self.items["equipment"]["660-BX-003"][0]["review_note"])
        self.assertIn("equipment prefix", self.items["equipment"]["P-101"][0]["how_found"])
        self.assertIn("section unclear", self.items["instruments"]["MB-01"][0]["review_note"])
        self.assertEqual(self.read["conversion"]["section_unclear"], ["660-BX-003", "BF-600", "MB-01"])
        every = [it["tag"] for s in self.items.values() for group in s.values() for it in group]
        self.assertFalse([t for t in every if "PW" in t or t.startswith(("NC", "PI", "SUITE"))])

    def test_zones_and_boxes_are_those_of_the_page_as_displayed(self):
        fit = self.items["instruments"]["FIT-101"][0]
        self.assertEqual(fit["zone"], "F-10")   # x 280 of 1224: third column from the left; y 200 of 792: third row
        x0, y0, x1, y1 = fit["box_0_1000"]
        self.assertTrue(225 < x0 < 232 and 236 < x1 < 243 and 235 < y0 < 245 and 265 < y1 < 275, fit["box_0_1000"])
        self.assertEqual(self.items["equipment"]["660-TK-001"][0]["zone"], "D-9")
        self.assertEqual(self.read["zone_grid"]["rows"], 8)
        iso = tls.text_layer_sheet(self.pdf, page=1, sheet="100-PI-001", revision="0", plant="P1", rows=4, cols=6,
                                   origin="top-left", frame=(0.0, 0.0, 1000.0, 1000.0))
        self.assertEqual(next(i for i in iso["instruments"] if i["tag"] == "FIT-101")["zone"], "B-2")
        self.assertEqual(iso["zone_grid"]["origin"], "top-left")

    def test_a_tag_printed_twice_in_the_drawing_stays_twice(self):
        self.assertEqual(len(self.items["instruments"]["TE-410"]), 2)
        self.assertIn("printed 2 times", self.items["instruments"]["TE-410"][1]["review_note"])
        self.assertEqual(self.read["conversion"]["duplicate_tags"], ["TE-410"])

    def test_ambiguous_text_is_a_possible_mention_not_an_item(self):
        note = self.mentions["FIT-101"][0]                  # the same tag again, inside a note
        self.assertIn("running text", note["why"])
        self.assertEqual(note["also_an_item_at"], ["F-10"])
        self.assertEqual(len(self.items["instruments"]["FIT-101"]), 1)
        self.assertIn("running text", self.mentions["HV-900"][0]["why"])    # only ever named in a note
        self.assertIn("drawing reference", self.mentions["100-PI-002"][0]["why"])
        self.assertIn("next to the drawing reference 100-PI-002", self.mentions["100-TK-005"][0]["why"])
        self.assertIn("title block", self.mentions["100-PI-001"][0]["why"])
        two = self.mentions["P-102A/B"][0]
        self.assertEqual((two["tag"], two["candidates"]), (None, ["P-102A", "P-102B"]))
        self.assertIn("no number", self.mentions["PI"][0]["why"])
        pair = self.mentions["LE/LT-2-1-1"][0]             # kept once, as printed; never split into items
        self.assertEqual((pair["tag"], pair["candidates"]), (None, ["LE-2-1-1", "LT-2-1-1"]))
        self.assertIn("kept as printed", pair["why"])
        self.assertEqual(set(self.mentions), {"FIT-101", "HV-900", "100-PI-002", "100-TK-005", "100-PI-001",
                                              "P-102A/B", "PI", "LE/LT-2-1-1"})
        self.assertEqual(self.read["conversion"]["possible_mentions"], 8)
        self.assertTrue(all(m["zone"] and len(m["box_0_1000"]) == 4 for m in self.read["possible_mentions"]))

    def test_no_connections_and_the_output_says_so(self):
        for key in ("lines", "signal_lines", "offpage", "untagged"):
            self.assertEqual(self.read[key], [])
        self.assertIn("NO connections", self.read["note"])
        self.assertTrue(self.read["conversion"]["not_converted"][0].startswith("connections: none"))
        self.assertFalse(any("on" in it or "on_line" in it for s in ("equipment", "instruments")
                             for it in self.read[s]))
        self.assertEqual(self.read["source"]["kind"], "pdf_text_layer")
        self.assertEqual((self.read["source"]["path"], self.read["source"]["page"]), ("set.pdf", 1))
        self.assertIn("NO CONNECTIONS ARE PRODUCED", tls.__doc__)

    def test_the_sheet_read_loads_through_one_map_build(self):
        self.assertEqual(self.read["schema"], om.SHEET_SCHEMA)
        with tempfile.TemporaryDirectory() as tmp:
            g, rows = build_site(Path(tmp), self.read, "100-PI-001")
        nodes = {n["id"]: n for n in g["nodes"]}
        for tag, kind in (("660-TK-001", "equipment"), ("P-101", "equipment"), ("TK-777", "equipment"),
                          ("660-BX-003", "equipment"), ("P-2-3-1", "equipment"), ("BF-600", "instrument"),
                          ("FIT-101", "instrument"), ("PSV-301", "relief_device"), ("TE-410", "instrument"),
                          ("LT-205", "instrument"), ("MB-01", "instrument")):
            self.assertEqual(nodes[f"S/P1/U1/{tag}"]["kind"], kind, tag)
        self.assertEqual(sum(1 for n in nodes.values() if n["kind"] in om.ITEM_KINDS), 11)   # mentions are not items
        self.assertNotIn("S/P1/U1/HV-900", nodes)
        where = nodes["S/P1/U1/FIT-101"]["appearances"][0]
        self.assertEqual((where["sheet"], where["zone"], where["printed_tag"]), ("100-PI-001", "F-10", "FIT 101"))
        self.assertFalse([n for n in nodes if n.endswith(("LE-2-1-1", "LT-2-1-1"))])
        self.assertFalse([e for e in g["edges"] if e["type"] in ("connects", "signal_line", "measures", "acts_on",
                                                                  "protects")])
        self.assertTrue(any(r["kind"] == "duplicate tag" and r["item"].endswith("TE-410") for r in rows))
        self.assertEqual(om.problems(g), [])

    def test_site_conventions_and_tag_patterns(self):
        base = dict(page=1, sheet="100-PI-001", revision="0", plant="P1", unit="U1")
        site = tls.sheet_from_pdf(self.pdf, zones="8x12", **base, tag_patterns=[r"(?P<letters>HV)-9\d\d", r"MB-\d+"],
                                  equipment_prefixes={"P": "pump", "TK": "tank", "BX": "vessel"},
                                  letter_overrides={"BF": "manual_valve", "MB": "indicator"})
        section = {it["tag"]: s for s in ("equipment", "instruments") for it in site[s]}
        self.assertEqual(section["BF-600"], "equipment")       # a manual valve is not an instrument
        self.assertEqual(section["660-BX-003"], "equipment")
        self.assertEqual(section["MB-01"], "instruments")
        self.assertEqual(section["FIT-101"], "instruments")
        self.assertEqual(site["conversion"]["section_unclear"], [])
        bf = next(it for it in site["equipment"] if it["tag"] == "BF-600")
        self.assertIn("site letter override BF = manual_valve", bf["how_found"])
        self.assertNotIn("review_note", bf)
        self.assertEqual(site["conversion"]["letter_overrides"], {"BF": "manual_valve", "MB": "indicator"})
        self.assertEqual(site["conversion"]["tag_patterns"], [r"(?P<letters>HV)-9\d\d", r"MB-\d+"])
        self.assertEqual({k: v for k, v in site.items() if k not in ("equipment", "instruments", "conversion")},
                         {k: v for k, v in self.read.items() if k not in ("equipment", "instruments", "conversion")})
        with tempfile.TemporaryDirectory() as tmp:     # one_map, given the same conventions, agrees on the kinds
            tmp = Path(tmp)
            g, _ = build_site(tmp, site, "100-PI-001", equipment_prefixes={"P": "pump", "TK": "tank", "BX": "vessel"},
                              letter_overrides={"BF": "manual_valve", "MB": "indicator"})
            nodes = {n["id"]: n for n in g["nodes"]}
            self.assertEqual((nodes["S/P1/U1/BF-600"]["kind"], nodes["S/P1/U1/BF-600"].get("class")),
                             ("equipment", "manual_valve"))
            self.assertEqual(om.problems(g), [])
            (tmp / "site.json").write_text(json.dumps({"equipment_prefixes": {"BF": "valve"}}), encoding="utf-8")
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                codes = [tls.main([str(self.pdf), "--page", "1", "--sheet", "100-PI-001", "--rev", "0", "--plant",
                                   "P1", "--out", str(tmp / f"{n}.json")] + extra) for n, extra in enumerate((
                                       ["--equipment-prefix", "BF=valve", "--letter-override", "MB=indicator",
                                        "--tag-pattern", r"XYZ\d"],
                                       ["--site", str(tmp / "site.json")],
                                       ["--equipment-prefix", "BF"], ["--letter-override", "BF=no_such_class"],
                                       ["--tag-pattern", "(unclosed"]))]
            self.assertEqual(codes, [0, 0, 2, 2, 2])
            self.assertEqual(err.getvalue().count("error: "), 3)
            for n in (0, 1):
                cli = json.loads((tmp / f"{n}.json").read_text(encoding="utf-8"))
                self.assertIn("BF-600", [it["tag"] for it in cli["equipment"]])
                self.assertNotIn("P-101", [it["tag"] for it in cli["equipment"]])   # the prefixes given replace P
        unnamed = tls.sheet_from_pdf(self.pdf, **base, tag_patterns=[r"HV-9\d\d/X"])
        self.assertEqual(unnamed["equipment"], self.read["equipment"])

    def test_same_page_same_output(self):
        again = tls.text_layer_sheet(self.pdf, page=1, sheet="100-PI-001", revision="0", plant="P1", unit="U1")
        self.assertEqual(json.dumps(again, sort_keys=True), json.dumps(self.read, sort_keys=True))

    def test_refusals(self):
        with self.assertRaisesRegex(tls.InputError, "no usable text layer.*fewer than 150"):
            tls.text_layer_sheet(self.pdf, page=2, sheet="X", revision="0", plant="P1")
        for page in (0, 3):
            with self.assertRaisesRegex(tls.InputError, "numbered 1 to 2"):
                tls.text_layer_sheet(self.pdf, page=page, sheet="X", revision="0", plant="P1")
        with self.assertRaisesRegex(tls.InputError, "sheet must be"):
            tls.text_layer_sheet(self.pdf, page=1, sheet="A/B", revision="0", plant="P1")
        with self.assertRaisesRegex(tls.InputError, "zone grid"):
            tls.text_layer_sheet(self.pdf, page=1, sheet="X", revision="0", plant="P1", rows=99)
        with self.assertRaisesRegex(tls.InputError, "cannot be opened"):
            tls.text_layer_sheet(self.dir / "missing.pdf", page=1, sheet="X", revision="0", plant="P1")

    def test_cli(self):
        out, err = io.StringIO(), io.StringIO()
        target = self.dir / "cli" / "sheet.json"
        base = [str(self.pdf), "--sheet", "100-PI-001", "--rev", "0", "--plant", "P1", "--unit", "U1"]
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            ok = tls.main(base + ["--page", "1", "--zones", "8x12", "--zone-origin", "bottom-right",
                                  "--out", str(target)])
            few = tls.main(base + ["--page", "2", "--out", str(self.dir / "cli" / "few.json")])
            grid = tls.main(base + ["--page", "1", "--zones", "big", "--out", str(self.dir / "cli" / "grid.json")])
        self.assertEqual((ok, few, grid), (0, 2, 2))
        self.assertEqual(json.loads(target.read_text(encoding="utf-8")), self.read)
        self.assertNotIn(b"\r", target.read_bytes())
        self.assertFalse((self.dir / "cli" / "few.json").exists())
        line = out.getvalue().strip()
        self.assertEqual(len(line.splitlines()), 1)
        self.assertIn("tags found: 5 equipment, 7 instruments (3 section unclear, 1 printed more than once); "
                      "8 possible mentions; no connections", line)
        self.assertRegex(line, r"sheet 100-PI-001 \(page 1\): \d+ words;")
        self.assertIn("error: no usable text layer", err.getvalue())
        self.assertEqual(err.getvalue().count("error: "), 2)


class FromWords(unittest.TestCase):
    """The rules on words given directly: runs without PyMuPDF."""

    def words(self, extra):
        out = []
        for n in range(160):  # filler: a paragraph of running text along the bottom of a 1000 x 1000 page
            x, y = 50 + 40 * (n % 20), 900 + 12 * (n // 20)
            out.append((x, y, x + 30, y + 8, "WORD", 900, n // 20, True))
        for n, (x, y, text) in enumerate(extra):
            out.append((x, y, x + 4 * len(text), y + 8, text, n, 0, True))
        return out

    def read(self, extra, **kw):
        return tls.sheet_from_words(self.words(extra), (1000, 1000), sheet=kw.pop("sheet", "D1"), revision="A",
                                    plant="P1", **kw)

    def test_bubble_and_one_word_tags(self):
        r = self.read([(100, 100, "TIC"), (100, 110, "204"), (300, 100, "P-17"), (500, 100, "(FV-204A)"),
                       (700, 100, "V101"), (800, 100, "Fit"), (800, 110, "999")])
        self.assertEqual([i["tag"] for i in r["instruments"]], ["TIC-204", "FV-204A"])
        self.assertEqual([i["tag"] for i in r["equipment"]], ["P-17"])
        self.assertEqual(r["possible_mentions"], [])
        self.assertEqual(r["source"], {"kind": "pdf_text_layer", "sheet": "D1", "revision": "A", "plant": "P1",
                                       "unit": ""})

    def test_letters_over_two_numbers_are_not_guessed(self):
        r = self.read([(100, 100, "ZSO"), (90, 110, "500,"), (108, 110, "101")])
        self.assertEqual(r["instruments"], [])
        m = r["possible_mentions"][0]
        self.assertEqual((m["tag"], m["candidates"]), (None, ["ZSO-500", "ZSO-101"]))
        self.assertIn("more than one number", m["why"])

    def test_the_sheet_argument_marks_drawing_references(self):
        r = self.read([(100, 100, "PID-1002"), (300, 100, "FT-10")], sheet="PID-1001")
        self.assertEqual([i["tag"] for i in r["instruments"]], ["FT-10"])
        self.assertIn("drawing reference", r["possible_mentions"][0]["why"])

    def test_number_groups_slash_pairs_and_site_patterns(self):
        extra = [(100, 100, "AIT-2-2-1"), (300, 100, "LSHH-2-1-1"), (500, 100, "M-2-4-1"), (700, 100, "EP602"),
                 (100, 200, "LE/LT-2-1-1"), (300, 200, "XX_7"), (500, 200, "P-2"), (700, 200, "A-2-3")]
        r = self.read(extra)
        self.assertEqual([i["tag"] for i in r["instruments"]], ["AIT-2-2-1", "LSHH-2-1-1", "EP602"])
        self.assertEqual(r["conversion"]["section_unclear"], ["EP602"])
        self.assertEqual([(m["text"], m["tag"]) for m in r["possible_mentions"]],   # a lone letter is not trusted
                         [("M-2-4-1", "M-2-4-1"), ("LE/LT-2-1-1", None), ("A-2-3", "A-2-3")])
        r = self.read(extra, tag_patterns=[r"XX_\d", r"[A-Z]-\d"], letter_overrides={"M": "equipment", "EP": "valve"},
                      equipment_prefixes={"XX": "tank"})
        self.assertEqual([i["tag"] for i in r["equipment"]], ["M-2-4-1", "EP602", "XX_7"])
        self.assertEqual([i["tag"] for i in r["instruments"]], ["AIT-2-2-1", "LSHH-2-1-1", "P-2"])
        self.assertEqual(r["conversion"]["section_unclear"], ["P-2"])
        self.assertIn("site tag pattern", r["equipment"][2]["how_found"])
        for bad in ({"tag_patterns": ["(x"]}, {"letter_overrides": {"M": "no_such_class"}},
                    {"equipment_prefixes": ["P"]}):
            with self.assertRaises(tls.InputError):
                self.read(extra, **bad)

    def test_too_few_words_is_refused(self):
        with self.assertRaisesRegex(tls.InputError, "140 words"):
            tls.sheet_from_words(self.words([])[:140], (1000, 1000), sheet="D1", revision="A", plant="P1")

    def test_missing_pymupdf_is_a_clear_error(self):
        with mock.patch.dict(sys.modules, {"pymupdf": None, "fitz": None}):
            with self.assertRaisesRegex(tls.InputError, "needs PyMuPDF.*pip install pymupdf"):
                tls.read_page_words("any.pdf", 1)
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                code = tls.main(["any.pdf", "--page", "1", "--sheet", "S", "--rev", "0", "--plant", "P",
                                 "--out", "never.json"])
        self.assertEqual(code, 2)
        self.assertIn("error: text_layer_sheet.py needs PyMuPDF", err.getvalue())
        self.assertFalse(Path("never.json").exists())


if __name__ == "__main__":
    unittest.main()
