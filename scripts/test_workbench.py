#!/usr/bin/env python3
"""workbench.py: the local page's API on the fictional pasteurizer example, over a real socket."""
import csv
import json
import shutil
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import one_map as om  # noqa: E402
import workbench as wb  # noqa: E402

PAST = HERE.parent / "examples" / "one-map" / "inputs" / "pasteurizer"


class Client:
    def __init__(self, project):
        self.httpd = wb.serve(project, 0)
        self.base = f"http://127.0.0.1:{self.httpd.server_address[1]}"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def call(self, method, path, body=None, raw=None, headers=None):
        data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
        h = {"X-Workbench": "1"} if method != "GET" else {}
        h.update(headers or {})
        req = urllib.request.Request(self.base + path, data=data, method=method, headers=h)
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                raw_out = r.read()
                ctype = r.headers.get("Content-Type", "")
                return r.status, (json.loads(raw_out) if "json" in ctype else raw_out), r.headers
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"{}"), e.headers

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()


class ExistingSite(unittest.TestCase):
    """Open a folder that already holds a site file (the MOC-close pasteurizer, which has one conflict)."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.root = self.tmp / "job"
        shutil.copytree(PAST, self.root)
        shutil.copyfile(self.root / "site-moc-close.json", self.root / "site.json")
        (self.root / "walkdown_rulings.csv").unlink()
        self.project = wb.Project(self.root)
        self.c = Client(self.project)

    def tearDown(self):
        self.c.close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_build_rule_rebuild_export(self):
        code, b, _ = self.c.call("POST", "/api/build", {})
        self.assertEqual(code, 200, b)
        self.assertEqual(b["tiers"]["red"], 1)
        code, q, _ = self.c.call("GET", "/api/queue")
        red = [r for r in q["rows"] if r["tier"] == "red"]
        self.assertEqual(len(red), 1)
        self.assertEqual(len(red[0]["conflict"]["sides"]), 2)
        item = red[0]["item"]
        # no name, no reason, field verification without evidence: each refused, nothing written
        for body, word in (({"item": item, "ruling": "accept_value", "chosen_value": "AV-88412", "reason": "x"}, "who"),
                           ({"item": item, "by": "Planner", "ruling": "accept_value", "chosen_value": "AV-88412"}, "reason"),
                           ({"item": item, "by": "Planner", "ruling": "accept_value", "chosen_value": "AV-88412",
                             "reason": "nameplate", "authority": "field"}, "evidence")):
            code, r, _ = self.c.call("POST", "/api/rule", body)
            self.assertEqual(code, 400)
            self.assertIn(word, r["error"])
        self.assertFalse((self.root / "rulings.csv").exists())
        code, ev, _ = self.c.call("PUT", "/api/evidence?name=FDV-2210%20nameplate.jpg", raw=b"\xff\xd8fake")
        self.assertEqual(code, 200)
        self.assertTrue((self.root / ev["path"]).is_file())
        code, r, _ = self.c.call("POST", "/api/rule", {
            "item": item, "by": "Maintenance planner (fictional)", "ruling": "accept_value", "chosen_value": "AV-88412",
            "reason": "Walkdown: the nameplate on the installed valve reads AV-88412.", "authority": "field",
            "evidence": ev["path"], "seconds": 42})
        self.assertEqual(code, 200, r)
        self.assertEqual(r["ruling_id"], "R-0001")
        # the file is the ruling template one_map reads, and the ruling settled the conflict
        rows = om.read_decisions(self.root / "rulings.csv", "S1")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][1]["authority"], "field")
        self.assertEqual(r["build"]["tiers"]["red"], 0)
        _, q, _ = self.c.call("GET", "/api/queue")
        self.assertTrue(any("ruled AV-88412" in x["why"] for x in q["rows"]), "record owner is asked to update")
        self.assertEqual(q["minutes"]["items_decided"], 1)
        # an amber row: a check goes to the review log and stays done until the row's wording changes
        amber = next(x for x in q["rows"] if x["tier"] == "amber")
        code, r, _ = self.c.call("POST", "/api/rule", {"item": amber["item"], "by": "Planner", "decision": "confirm",
                                                       "reason": "Checked against the sheet.", "seconds": 10})
        self.assertEqual(code, 200, r)
        _, q, _ = self.c.call("GET", "/api/queue")
        self.assertEqual(next(x for x in q["rows"] if x["item"] == amber["item"])["reviewed"]["decision"], "confirm")
        # export
        code, e, _ = self.c.call("POST", "/api/export", {})
        self.assertEqual(code, 200, e)
        self.assertIn("exports/equipment.csv", e["written"])
        self.assertIn("exports/map.json", e["written"])
        with (self.root / "exports" / "equipment.csv").open(encoding="utf-8-sig", newline="") as f:
            eq = list(csv.DictReader(f))
        self.assertTrue(any(r["tag"] == "FDV-2210" for r in eq))
        if (HERE / "xlsx_write.py").exists():
            self.assertIn("exports/workbook.xlsx", e["written"])
        self.assertTrue(any("Ignition" in u for u in e["unavailable"]), "says what it cannot export")
        # ask, read-only
        code, a, _ = self.c.call("GET", "/api/search?q=FDV-2210")
        self.assertEqual(code, 200)
        self.assertTrue(a)

    def test_many_at_once_undo_and_sign_off(self):
        self.c.call("POST", "/api/build", {})
        _, q, _ = self.c.call("GET", "/api/queue")
        green = [{"item": r["item"], "why_sha": r["why_sha"]} for r in q["rows"] if r["tier"] == "green"][:5]
        # "correct as shown" needs a name but no typed reason; one refused row means nothing is written
        code, r, _ = self.c.call("POST", "/api/rule-many", {"items": green + [{"item": "nope"}], "by": "Planner",
                                                            "decision": "confirm"})
        self.assertEqual(code, 400)
        self.assertFalse((self.root / "review_log.csv").exists())
        code, r, _ = self.c.call("POST", "/api/rule-many", {"items": green, "by": "Planner", "decision": "confirm",
                                                            "seconds": 50})
        self.assertEqual((code, r["decided"]), (200, 5), r)
        code, bad, _ = self.c.call("POST", "/api/rule-many", {"items": green[:1], "by": "Planner", "decision": "defer"})
        self.assertEqual(code, 400, "a deferral needs a reason")
        _, q, _ = self.c.call("GET", "/api/queue")
        self.assertEqual(sum(1 for x in q["rows"] if x.get("reviewed")), 5)
        # one ruling, then take everything back: the conflict is open again and the log says who withdrew what
        red = next(x for x in q["rows"] if x["tier"] == "red")
        code, one, _ = self.c.call("POST", "/api/rule", {"item": red["item"], "why_sha": red["why_sha"], "by": "Planner",
                                                         "ruling": "defer", "reason": "Needs the valve vendor."})
        self.assertEqual(code, 200, one)
        _, d, _ = self.c.call("GET", "/api/decisions?item=" + urllib.parse.quote(red["item"]) + "&why_sha=x")
        self.assertEqual(d["rulings"], one["undo"]["rulings"])
        code, w, _ = self.c.call("POST", "/api/withdraw", dict(one["undo"], by="Planner", reason="Wrong item."))
        self.assertEqual((code, w["withdrawn"]), (200, 1), w)
        self.assertFalse((self.root / "rulings.csv").exists())
        code, w, _ = self.c.call("POST", "/api/withdraw", dict(r["undo"], by="Planner"))
        self.assertEqual(w["withdrawn"], 5)
        _, q, _ = self.c.call("GET", "/api/queue")
        self.assertEqual(sum(1 for x in q["rows"] if x.get("reviewed")), 0)
        self.assertEqual(next(x for x in q["rows"] if x["tier"] == "red")["conflict"]["status"], "open")
        code, so, _ = self.c.call("POST", "/api/signoff", {"by": "Planner"})
        self.assertEqual(code, 200, so)
        self.assertEqual(so["open_conflicts"], 1)
        _, st, _ = self.c.call("GET", "/api/state")
        self.assertEqual(st["signoffs"][0]["changed_since"], [])
        self.c.call("POST", "/api/rule-many", {"items": green[:1], "by": "Planner", "decision": "confirm"})
        _, st, _ = self.c.call("GET", "/api/state")
        self.assertEqual(st["signoffs"][0]["changed_since"], ["review_log.csv"], "a later change shows on the sign-off")
        actions = [a["action"] for a in st["activity"]]
        for word in ("decided", "ruled", "withdrew", "signed off"):
            self.assertIn(word, actions)
        _, e, _ = self.c.call("POST", "/api/export", {})
        self.assertIn("exports/activity.csv", e["written"])
        self.assertIn("exports/sign-off.csv", e["written"])

    def test_a_bad_ruling_is_rolled_back(self):
        self.c.call("POST", "/api/build", {})
        _, q, _ = self.c.call("GET", "/api/queue")
        item = next(r for r in q["rows"] if r["tier"] == "red")["item"]
        code, r, _ = self.c.call("POST", "/api/rule", {"item": item, "by": "P", "ruling": "nonsense", "reason": "r"})
        self.assertEqual(code, 400)
        self.assertFalse((self.root / "rulings.csv").exists())

    def test_guards(self):
        code, r, _ = self.c.call("POST", "/api/build", {}, headers={"X-Workbench": "0"})
        self.assertEqual(code, 403)
        code, r, _ = self.c.call("GET", "/api/state", headers={"Host": "evil.example"})
        self.assertEqual(code, 403)
        code, r, _ = self.c.call("GET", "/files/" + urllib.parse.quote("../../etc/passwd"))
        self.assertIn(code, (400, 404))
        code, r, _ = self.c.call("DELETE", "/files/site.json")
        self.assertEqual(code, 405)
        code, page, h = self.c.call("GET", "/")
        self.assertEqual(code, 200)
        self.assertIn("default-src 'self'", h.get("Content-Security-Policy", ""))

    def test_copy_reopens_the_same(self):
        self.c.call("POST", "/api/build", {})
        _, q1, _ = self.c.call("GET", "/api/queue")
        copy = self.tmp / "copy"
        shutil.copytree(self.root, copy)
        p2 = wb.Project(copy)
        p2.build()
        strip = lambda rows: [{k: v for k, v in r.items()} for r in rows]
        self.assertEqual(strip(q1["rows"]), strip(p2.queue()))


class NewProject(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.project = wb.Project(self.tmp / "job")
        self.project.create("Test site")
        self.c = Client(self.project)

    def tearDown(self):
        self.c.close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def put(self, path, kind, **f):
        q = urllib.parse.urlencode({"kind": kind, "name": path.name, **f})
        return self.c.call("PUT", "/api/upload?" + q, raw=path.read_bytes())

    def test_add_then_build(self):
        code, r, _ = self.put(PAST / "sheets" / "PAST1-01.json", "sheet_read", rev="C", plant="P1", unit="PAST1")
        self.assertEqual(code, 400, "a sheet needs its id")
        code, r, _ = self.put(PAST / "sheets" / "PAST1-01.json", "sheet_read", id="PAST1-01", rev="C", plant="P1",
                              unit="PAST1")
        self.assertEqual(code, 200, r)
        self.assertTrue((self.project.root / r["original"]).is_file(), "original bytes are kept")
        code, r, _ = self.put(PAST / "lists" / "maintenance_equipment.csv", "maintenance_export", rev="2026-10-01")
        self.assertEqual(code, 200, r)
        code, r, _ = self.put(PAST / "lists" / "pump_datasheets.csv", "datasheet", id="PUMP-DATASHEETS", rev="1")
        self.assertEqual(code, 200, r)
        code, r, _ = self.put(PAST / "lists" / "maintenance_equipment.csv", "maintenance_export", rev="1",
                              plant="bad id")
        self.assertEqual(code, 400)
        code, b, _ = self.c.call("POST", "/api/build", {})
        self.assertEqual(code, 200, b)
        self.assertGreater(b["nodes"], 5)
        _, st, _ = self.c.call("GET", "/api/state")
        self.assertEqual(len(st["files"]), 3)
        self.assertTrue(st["built"])
        site = json.loads((self.project.root / "site.json").read_text(encoding="utf-8"))
        self.assertEqual(site["schema"], om.SITE_SCHEMA)

    def test_correct_and_remove_documents(self):
        self.put(PAST / "sheets" / "PAST1-01.json", "sheet_read", id="PAST1-01", rev="B", plant="P1", unit="PAST1")
        self.put(PAST / "lists" / "maintenance_equipment.csv", "maintenance_export", rev="2026-10-01")
        self.put(PAST / "lists" / "pump_datasheets.csv", "datasheet", id="PUMP-DATASHEETS", rev="1")
        _, st, _ = self.c.call("GET", "/api/state")
        sheet = next(f for f in st["files"] if f["kind"] == "sheet_read")
        code, r, _ = self.c.call("POST", "/api/files/edit", {"originals": [sheet["original"]], "changes": {"rev": "C"}})
        self.assertEqual(code, 400, "a name is needed")
        code, r, _ = self.c.call("POST", "/api/files/edit", {"originals": [sheet["original"]], "changes": {"rev": "C"},
                                                             "by": "Doc control"})
        self.assertEqual(code, 200, r)
        _, st, _ = self.c.call("GET", "/api/state")
        self.assertEqual([s["rev"] for s in st["sheets"]], ["C"])
        self.assertEqual(len(st["files"]), 3)
        ds = next(f for f in st["files"] if f["kind"] == "datasheet")
        code, r, _ = self.c.call("POST", "/api/files/remove", {"originals": [ds["original"]], "by": "Doc control"})
        self.assertEqual((code, r["removed"]), (200, 1), r)
        site = json.loads((self.project.root / "site.json").read_text(encoding="utf-8"))
        self.assertNotIn("datasheets", site)
        self.assertTrue(any((self.project.root / "removed").iterdir()), "the original is kept, not destroyed")
        self.assertTrue(r["build"]["ok"])
        _, st, _ = self.c.call("GET", "/api/state")
        self.assertEqual({a["action"] for a in st["activity"]} >= {"added document", "changed document", "removed document"}, True)

    def test_extension(self):
        ext = self.tmp / "ext.py"
        ext.write_text(
            "def register(w):\n"
            "    w.add_tab('x', 'Extra', '<p>hi</p>')\n"
            "    w.add_queue_source(lambda p: [{'rank': '', 'tier': 'amber', 'owner': 'Me', 'plant': '', 'unit': '',\n"
            "        'item': 'EXT/1', 'kind': 'ext: thing', 'why': 'look', 'safety': '', 'spot_check': ''}])\n"
            "    w.on_rule('ext:', lambda p, row, body: {'handled': body['decision']})\n"
            "    w.add_export_sheet(lambda p: [('Extra', ['a'], [{'a': 1}])])\n"
            "    w.add_route('GET', '/api/x', lambda p, q, data: {'x': 1})\n", encoding="utf-8")
        wb.load_extension(self.project, ext)
        _, q, _ = self.c.call("GET", "/api/queue")
        self.assertEqual([r["item"] for r in q["rows"]], ["EXT/1"])
        code, r, _ = self.c.call("POST", "/api/rule", {"item": "EXT/1", "by": "P", "reason": "r", "decision": "yes"})
        self.assertEqual((code, r), (200, {"handled": "yes"}))
        self.assertEqual(self.c.call("GET", "/api/x")[1], {"x": 1})
        code, page, _ = self.c.call("GET", "/")
        self.assertIn(b'id="tab-x"', page)


if __name__ == "__main__":
    unittest.main()
