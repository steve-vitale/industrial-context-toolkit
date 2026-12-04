#!/usr/bin/env python3
"""A local workbench for one map: add documents, review, ask, export. One folder holds the whole job.

    python scripts/workbench.py PROJECT_DIR [--port 8765] [--new "Site name"] [--extension module.py] [--no-browser]

It is a small web page served from this machine only (127.0.0.1). Nothing is sent anywhere: sheets are read
from the PDF's own text layer, and no hosted reader is reachable from the page. It adds no new method: every screen calls
tools that already exist here.

  Add documents  files are copied into the project folder (the original bytes are kept under inbox/, named by
                 sha256) and entered in the project's site file (one-map-site-1) and drawing register.
  Read a sheet   a PDF page with a text layer becomes a sheet read through text_layer_sheet.py (tags only).
  Build          one_map.build(): the map, its conflicts and the review queue.
  Review         one list for every record type, red / amber / green. A ruling on a conflict is appended to
                 rulings.csv in the ruling template one_map already reads. A check of an amber or green row is
                 appended to review_log.csv. How long each item was open goes to timing.csv.
  Ask            the offline map explorer, `one_map.py ask`, and the read-only agent endpoint's start command.
  Export         CSV, Excel (xlsx_write.py), the map as JSON and JSON-LD.

The project folder is the database. Copy it to another machine and open it there: it is the same job.

An extension (--extension path.py, repeatable) is a Python file with `register(workbench)`. It can add document
kinds, review rows, export sheets, API routes and one extra tab. See docs/WORKBENCH.md.

Stdlib only. PyMuPDF is optional (text-layer sheet reads and page crops need it). Standard library server:
meant for one person on their own machine, not for a network.
"""
import argparse
import csv
import datetime as dt
import hashlib
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import one_map as om  # noqa: E402
import workbench_page  # noqa: E402

PROJECT_SCHEMA = "workbench-project-1"
RULING_COLS = ("ruling_id", "concerns", "attribute", "ruling", "chosen_source", "chosen_value", "reason", "by", "on",
               "authority", "evidence")
LOG_COLS = ("item", "kind", "tier", "decision", "note", "by", "on", "evidence", "why_sha")
TIMING_COLS = ("item", "tier", "kind", "opened_at", "seconds", "by", "action")
ACTIVITY_COLS = ("at", "by", "action", "target", "detail")
LOG_DECISIONS = ("confirm", "correct", "defer")
MAX_UPLOAD = 200 * 1024 * 1024
NAME_OK = re.compile(r"[^A-Za-z0-9._-]+")
ID_OK = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")

# what a person can add, and where it goes in the site file
DOC_KINDS = {
    "sheet_read": {"label": "P&ID sheet read (JSON)", "ext": (".json",), "needs": ("id", "rev", "plant")},
    "pid_pdf": {"label": "P&ID drawing (PDF)", "ext": (".pdf",), "needs": ("id", "rev", "plant")},
    "maintenance_export": {"label": "Maintenance equipment export", "ext": (".csv", ".xlsx"), "needs": ("rev",)},
    "instrument_index": {"label": "Instrument index", "ext": (".csv", ".xlsx"), "needs": ("rev",)},
    "datasheet": {"label": "Datasheet table", "ext": (".csv", ".xlsx"), "needs": ("id", "rev")},
    "loop_list": {"label": "Loop list", "ext": (".csv", ".xlsx"), "needs": ("id", "rev", "plant", "unit")},
    "record": {"label": "Other register (pick which)", "ext": (".csv", ".xlsx"), "needs": ("id", "rev", "register")},
    "document": {"label": "Other document (text is searched for tags)", "ext": (), "needs": ("id", "rev")},
}


class InputError(Exception):
    pass


def today():
    return dt.date.today().isoformat()


def now():
    return dt.datetime.now().replace(microsecond=0).isoformat()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def safe_name(name):
    name = NAME_OK.sub("_", Path(name or "file").name).strip("._") or "file"
    return name[:120]


def read_rows(path):
    if not path.exists():
        return []
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def append_row(path, cols, row):
    new = not path.exists()
    with path.open("a", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        if new:
            w.writerow(cols)
        w.writerow([row.get(c, "") for c in cols])


def write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    os.replace(tmp, path)


def table_to_csv(data, name):
    """A CSV stays as it is; the first sheet of an .xlsx becomes CSV text (extract_text.py reads the workbook)."""
    if not name.lower().endswith(".xlsx"):
        return data
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "book.xlsx"
        p.write_bytes(data)
        rows = xlsx_rows(p)
    if not rows:
        raise InputError(f"{name}: no rows found on the first sheet")
    buf = io.StringIO(newline="")
    csv.writer(buf, lineterminator="\n").writerows(rows)
    return buf.getvalue().encode("utf-8")


def xlsx_rows(path):
    """First worksheet of an .xlsx as rows of text (stdlib: zip + XML). Enough for register tables."""
    import zipfile
    import xml.etree.ElementTree as ET
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    with zipfile.ZipFile(path) as z:
        shared = []
        if "xl/sharedStrings.xml" in z.namelist():
            for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", ns):
                shared.append("".join(t.text or "" for t in si.iter("{%s}t" % ns["m"])))
        sheets = sorted(n for n in z.namelist() if re.match(r"xl/worksheets/sheet\d+\.xml$", n))
        if not sheets:
            return []
        root = ET.fromstring(z.read(sheets[0]))
    out = []
    for row in root.iter("{%s}row" % ns["m"]):
        cells = {}
        for c in row.findall("m:c", ns):
            ref = re.match(r"([A-Z]+)", c.get("r") or "A")
            col = 0
            for ch in ref.group(1):
                col = col * 26 + ord(ch) - 64
            v = c.find("m:v", ns)
            if c.get("t") == "s" and v is not None:
                text = shared[int(v.text)]
            elif c.get("t") == "inlineStr":
                text = "".join(t.text or "" for t in c.iter("{%s}t" % ns["m"]))
            else:
                text = v.text if v is not None else ""
            cells[col] = text or ""
        if cells:
            out.append([cells.get(i, "") for i in range(1, max(cells) + 1)])
    return out


class Project:
    """One job in one folder. Every write goes through here; every path stays inside the folder."""

    def __init__(self, root):
        self.root = Path(root).resolve()
        self.lock = threading.RLock()
        self.last_build = None
        self.extensions = []
        self.doc_kinds = dict(DOC_KINDS)
        self.routes = {}
        self.queue_sources = []
        self.export_sheets = []
        self.tabs = []
        self.rule_handlers = {}

    # ---- extension surface
    def add_doc_kind(self, key, label, handler, ext=(), needs=()):
        self.doc_kinds[key] = {"label": label, "ext": tuple(ext), "needs": tuple(needs), "handler": handler}

    def add_route(self, method, path, fn):
        self.routes[(method.upper(), path)] = fn

    def add_queue_source(self, fn):
        self.queue_sources.append(fn)

    def add_export_sheet(self, fn):
        self.export_sheets.append(fn)

    def add_tab(self, tab_id, title, html, script=""):
        self.tabs.append({"id": tab_id, "title": title, "html": html, "script": script})

    def on_rule(self, kind_prefix, fn):
        self.rule_handlers[kind_prefix] = fn

    # ---- files
    def path(self, rel):
        p = (self.root / rel).resolve()
        if p != self.root and self.root not in p.parents:
            raise InputError("that path is outside the project folder")
        return p

    @property
    def site_path(self):
        return self.root / "site.json"

    def site(self):
        return json.loads(self.site_path.read_text(encoding="utf-8"))

    def meta(self):
        p = self.root / "workbench.json"
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"schema": PROJECT_SCHEMA, "files": []}

    def create(self, name, site_id="S1", plant_id="P1", plant_name="Plant 1"):
        if self.site_path.exists():
            raise InputError("this folder already holds a project")
        self.root.mkdir(parents=True, exist_ok=True)
        for d in ("inbox", "sheets", "lists", "docs", "records", "evidence", "out", "exports"):
            (self.root / d).mkdir(exist_ok=True)
        site = {"schema": om.SITE_SCHEMA, "note": "Created by scripts/workbench.py.",
                "site": {"id": site_id, "name": name},
                "plants": [{"id": plant_id, "name": plant_name, "owner": "needs owner", "units": []}],
                "record_owners": {"pid": "Doc control", "maintenance_export": "Maintenance",
                                  "instrument_index": "I&C", "loop_list": "I&C", "datasheet": "Engineering"},
                "as_of": today(), "drawing_register": "drawing_register.csv"}
        write_json(self.site_path, site)
        (self.root / "drawing_register.csv").write_text("sheet,rev,plant,unit,owner,path,status\n",
                                                        encoding="utf-8", newline="\n")
        write_json(self.root / "workbench.json", {"schema": PROJECT_SCHEMA, "created": now(), "files": []})

    def ensure_unit(self, site, plant, unit):
        plants = {p["id"]: p for p in site.get("plants") or []}
        scopes = {s["id"] for s in site.get("scopes") or []}
        if plant not in plants and plant not in scopes:
            site.setdefault("plants", []).append({"id": plant, "name": plant, "owner": "needs owner", "units": []})
            plants[plant] = site["plants"][-1]
        if unit and plant in plants and unit not in {u["id"] for u in plants[plant].get("units") or []}:
            plants[plant].setdefault("units", []).append({"id": unit, "name": unit})

    def scopes_for(self, site, plant, unit):
        sid = site["site"]["id"]
        if not plant:
            return [f"{sid}/{p['id']}" for p in site.get("plants") or []]
        return [f"{sid}/{plant}/{unit}" if unit else f"{sid}/{plant}"]

    # ---- add documents
    def add_file(self, name, data, kind, f, log=True):
        """f: the fields the person typed (id, rev, plant, unit, register, owner, title)."""
        with self.lock:
            spec = self.doc_kinds.get(kind)
            if not spec:
                raise InputError(f"unknown document kind {kind!r}")
            name = safe_name(name)
            if spec["ext"] and not name.lower().endswith(spec["ext"]):
                raise InputError(f"{spec['label']}: expected a file ending in {', '.join(spec['ext'])}")
            missing = [k for k in spec["needs"] if not (f.get(k) or "").strip()]
            if missing:
                raise InputError(f"{spec['label']}: fill in {', '.join(missing)}")
            for k in ("id", "plant", "unit"):
                if f.get(k) and not ID_OK.match(f[k]):
                    raise InputError(f"{k} {f[k]!r}: use letters, digits, dot, dash or underscore, no spaces")
            digest = sha(data)
            original = f"inbox/{digest[:16]}-{name}"
            self.path(original).parent.mkdir(parents=True, exist_ok=True)
            self.path(original).write_bytes(data)
            entry = {"kind": kind, "name": name, "original": original, "sha256": digest, "bytes": len(data),
                     "added": now(), **{k: v for k, v in f.items() if v and k not in ("kind", "name", "by")}}
            if spec.get("handler"):
                entry["handler_kind"] = True
                entry.update(spec["handler"](self, name, data, f, entry) or {})
            else:
                entry.update(self._place(name, data, kind, f))
            meta = self.meta()
            meta["files"] = [x for x in meta["files"] if not (x["kind"] == kind and x.get("id") == entry.get("id")
                                                              and x.get("placed") == entry.get("placed"))]
            meta["files"].append(entry)
            write_json(self.root / "workbench.json", meta)
            if log:
                self.log(f.get("by", ""), "added document", entry.get("id") or name, {"kind": kind, "sha256": digest})
            return entry

    def _place(self, name, data, kind, f):
        site = self.site()
        plant, unit, rev = f.get("plant", ""), f.get("unit", ""), f.get("rev", "")
        if plant:
            self.ensure_unit(site, plant, unit)
        out = {}
        if kind == "pid_pdf":
            out = {"placed": "", "status": "not read yet"}
        elif kind == "sheet_read":
            try:
                model = json.loads(data.decode("utf-8-sig"))
            except (UnicodeDecodeError, ValueError):
                raise InputError(f"{name}: not JSON") from None
            if not isinstance(model, dict) or model.get("schema") != om.SHEET_SCHEMA:
                raise InputError(f"{name}: a sheet read needs schema {om.SHEET_SCHEMA}")
            out = self._register_sheet(f["id"], rev, plant, unit, f.get("owner") or "Doc control", data)
        else:
            text = table_to_csv(data, name)
            folder = "records" if kind == "record" else "lists"
            rel = f"{folder}/{safe_name(Path(name).stem)}.csv" if kind != "document" else f"docs/{name}"
            spec = {"id": f.get("id") or kind.upper().replace("_", "-"), "path": rel, "revision": rev,
                    "scopes": self.scopes_for(site, plant, unit)}
            if kind == "document":
                self.path(rel).write_bytes(data)
                self._add_document(site, f, rel, plant, unit)
            else:
                self.path(rel).write_bytes(text)
                # a register that names a plant or unit the site file does not have yet: add it, so the build
                # compares the rows instead of refusing the file
                for r in csv.DictReader(io.StringIO(text.decode("utf-8-sig", errors="replace"))):
                    p_, u_ = (r.get("plant") or "").strip(), (r.get("unit") or "").strip()
                    if p_ and ID_OK.match(p_) and (not u_ or ID_OK.match(u_)):
                        self.ensure_unit(site, p_, u_)
                if kind in ("maintenance_export", "instrument_index"):
                    site[kind] = spec
                elif kind == "datasheet":
                    site["datasheets"] = [d for d in site.get("datasheets") or [] if d["id"] != spec["id"]] + [spec]
                elif kind == "loop_list":
                    ll = {"id": spec["id"], "path": rel, "revision": rev, "scope": self.scopes_for(site, plant, unit)[0]}
                    site["loop_lists"] = [d for d in site.get("loop_lists") or [] if d["id"] != ll["id"]] + [ll]
                elif kind == "record":
                    spec["register"] = f["register"]
                    site.setdefault("record_owners", {}).setdefault(f["register"], f.get("owner") or "needs owner")
                    site["records"] = [d for d in site.get("records") or [] if d["id"] != spec["id"]] + [spec]
            out = {"placed": rel}
        site["as_of"] = today()
        write_json(self.site_path, site)
        return out

    def _add_document(self, site, f, rel, plant, unit):
        mpath = self.root / "documents.json"
        man = (json.loads(mpath.read_text(encoding="utf-8")) if mpath.exists()
               else {"schema": "context-sources-1", "documents": []})
        doc = {"id": f["id"], "title": f.get("title") or f["id"], "revision": f.get("rev", ""), "path": rel,
               "owner": f.get("owner") or "needs owner", "status": "released", "doc_type": f.get("doc_type") or "document",
               "covers": self.scopes_for(site, plant, unit), "locators": [{"id": "whole", "locator": "whole document"}]}
        man["documents"] = [d for d in man["documents"] if d["id"] != doc["id"]] + [doc]
        write_json(mpath, man)
        site["documents"] = "documents.json"

    def _register_sheet(self, sheet, rev, plant, unit, owner, data):
        rel = f"sheets/{safe_name(sheet)}.json"
        self.path(rel).write_bytes(data)
        reg = self.root / "drawing_register.csv"
        rows = [r for r in read_rows(reg) if r["sheet"] != sheet]
        rows.append({"sheet": sheet, "rev": rev, "plant": plant, "unit": unit, "owner": owner, "path": rel,
                     "status": "released"})
        cols = ("sheet", "rev", "plant", "unit", "owner", "path", "status")
        reg.write_text(om.csv_text(cols, rows), encoding="utf-8", newline="\n")
        return {"placed": rel, "status": "read"}

    def read_sheet(self, sheet_id, page, zones="8x12", zone_origin="bottom-right"):
        """A P&ID PDF page with a text layer -> a sheet read (text_layer_sheet.py; tags only, no connections)."""
        with self.lock:
            meta = self.meta()
            entry = next((x for x in meta["files"] if x["kind"] == "pid_pdf" and x.get("id") == sheet_id), None)
            if not entry:
                raise InputError(f"no P&ID drawing with id {sheet_id}")
            try:
                import text_layer_sheet as tls
            except ImportError:
                raise InputError("text_layer_sheet.py is not available in this checkout") from None
            try:
                conv = self.site()  # the site's own tag conventions, the same ones one_map classifies with
                model = tls.sheet_from_pdf(self.path(entry["original"]), page=int(page), sheet=sheet_id,
                                           revision=entry.get("rev", ""), plant=entry.get("plant", ""),
                                           unit=entry.get("unit", ""), zones=zones, zone_origin=zone_origin,
                                           tag_patterns=conv.get("tag_patterns"),
                                           equipment_prefixes=conv.get("equipment_prefixes"),
                                           letter_overrides=conv.get("letter_overrides"))
            except tls.InputError as exc:
                raise InputError(str(exc)) from None
            data = (json.dumps(model, indent=1, ensure_ascii=False) + "\n").encode("utf-8")
            site = self.site()
            self.ensure_unit(site, entry.get("plant", ""), entry.get("unit", ""))
            write_json(self.site_path, site)
            placed = self._register_sheet(sheet_id, entry.get("rev", ""), entry.get("plant", ""),
                                          entry.get("unit", ""), entry.get("owner") or "Doc control", data)
            entry.update(placed, page=int(page), reader="text layer (tags only)")
            write_json(self.root / "workbench.json", meta)
            return entry

    # ---- build and queue
    def build(self, full=False):
        with self.lock:
            decisions = [self.root / "rulings.csv"] if (self.root / "rulings.csv").exists() else None
            try:
                g, run, rows, reopened = om.build(self.site_path, self.root / "out", full=full, decisions=decisions)
            except om.InputError as exc:
                self.last_build = {"ok": False, "error": str(exc), "at": now()}
                raise InputError(str(exc)) from None
            self.last_build = {"ok": True, "at": now(), "nodes": g["counts"]["nodes"], "edges": g["counts"]["edges"],
                               "conflicts": g["counts"]["conflicts"], "tiers": {}, "reopened": reopened,
                               "rebuilt": run["rebuilt"], "reused": run["reused"]}
            self.count_open()
            return self.last_build

    def count_open(self):
        """The counts every screen shows: rows of the review list still to decide, by colour. One number, one
        meaning, so the Add screen and the Review screen cannot disagree."""
        if self.last_build and self.last_build.get("ok"):
            rows = self.queue()
            self.last_build["tiers"] = {t: sum(1 for r in rows if r["tier"] == t and not r.get("reviewed"))
                                        for t in ("red", "amber", "green")}
            self.last_build["checked"] = sum(1 for r in rows if r.get("reviewed"))

    def graph(self):
        p = self.root / "out" / "graph.json"
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None

    def queue(self):
        """The review list: one_map's queue plus any extension rows, each marked with what a person already did."""
        with self.lock:
            g = self.graph()
            rows = read_rows(self.root / "out" / "queues" / "review_queue.csv") if g else []
            rows = self.fewer_rows(rows, self.mention_rows())
            for src in self.queue_sources:
                rows.extend(src(self) or [])
            nodes = {n["id"]: n for n in (g or {}).get("nodes", [])}
            log = {}
            for r in read_rows(self.root / "review_log.csv"):
                log[(r["item"], r["why_sha"])] = r
            out = []
            for r in rows:
                why_sha = sha((r.get("why") or "").encode("utf-8"))[:12]
                row = dict(r, why_sha=why_sha)
                done = log.get((r["item"], why_sha))
                if done:
                    row["reviewed"] = {k: done[k] for k in ("decision", "note", "by", "on", "evidence")}
                n = nodes.get(r["item"])
                if n and n.get("kind") == "conflict":
                    c = n["conflict"]
                    row["conflict"] = {"id": c["id"], "type": c["type"], "subject": c["subject"],
                                       "attribute": c["attribute"], "status": c["status"], "history": c["history"],
                                       "sides": [{"says": c[s]["says"], "document": c[s]["source"].get("document"),
                                                  "revision": c[s]["source"].get("revision"),
                                                  "locator": c[s]["source"].get("locator"),
                                                  "path": c[s]["source"].get("path")} for s in ("source_a", "source_b")]}
                    n = nodes.get(c["subject"])
                    if r.get("mention") and not (n or {}).get("appearances"):
                        row["detail"] = {"tag": (n or {}).get("tag") or c["subject"].rsplit("/", 1)[-1],
                                         "name": (n or {}).get("name"), "appearances": [r["mention"]],
                                         "attributes": []}
                        n = None
                if n:
                    row["detail"] = {"tag": n.get("tag"), "name": n.get("name"), "kind": n.get("kind"),
                                     "class": n.get("class"), "listed_in": n.get("listed_in"),
                                     "appearances": n.get("appearances"),
                                     "attributes": [{"name": a["name"], "value": a["value"],
                                                     "document": (a.get("source") or {}).get("document"),
                                                     "locator": (a.get("source") or {}).get("locator")}
                                                    for a in n.get("attributes") or []]}
                if "detail" in r and isinstance(r["detail"], dict):
                    row["detail"] = r["detail"]
                out.append(row)
            return out

    def mention_rows(self):
        """Text a sheet reader found but would not call an item (a tag inside a note, a paired tag such as
        LE/LT-101): one_map's sheet parser does not read these, so they are listed here for a person to settle."""
        out = []
        for reg in read_rows(self.root / "drawing_register.csv"):
            p = self.root / reg["path"]
            try:
                model = json.loads(p.read_text(encoding="utf-8-sig"))
            except (OSError, ValueError):
                continue
            for pm in model.get("possible_mentions") or []:
                text = pm.get("text") or pm.get("tag") or ""
                out.append({"rank": "", "tier": "amber", "owner": reg.get("owner") or "Doc control",
                            "plant": reg.get("plant", ""), "unit": reg.get("unit", ""),
                            "item": f"{reg['sheet']}/MENTION/{text}", "kind": "possible mention on the drawing",
                            "why": f"Sheet {reg['sheet']} rev {reg['rev']}"
                                   + (f", zone {pm['zone']}" if pm.get("zone") else "")
                                   + f" prints {text!r}: {pm.get('why') or 'not clearly an item'}. Is it an item "
                                     "on this sheet, or a reference to one drawn elsewhere?",
                            "safety": "", "spot_check": "",
                            "detail": {"tag": text, "appearances": [{"sheet": reg["sheet"], "revision": reg["rev"],
                                                                     "zone": pm.get("zone"),
                                                                     "box": pm.get("box_0_1000")}]}})
        return out

    def fewer_rows(self, rows, mentions):
        """Ask each question once. Three joins, none of which decides anything:
        1. a tag that a list holds, that no sheet shows as an item, and that a sheet prints as a possible mention
           is one question, not two: the mention row is dropped and the conflict row says where it is printed;
        2. two conflicts whose tags differ only by dash or space (EP602 on the drawing, EP-602 on the list) point
           at each other;
        3. tag-like text in a document that is not on the map is one row per document, not one per string."""
        listed = {}
        for r in rows:
            m = re.match(r"(\S+) is listed for ", r.get("why") or "")
            if r["tier"] == "red" and m:
                listed[m.group(1)] = r
        kept = []
        for pm in mentions:
            hit = listed.get(pm["detail"]["tag"])
            if hit:
                a = pm["detail"]["appearances"][0]
                hit["note"] = (f"Sheet {a['sheet']} prints {pm['detail']['tag']} in zone {a.get('zone') or '?'}, "
                               "but the reader was not sure it is an item there (it sits in running text). "
                               "Look at the drawing below: if it is drawn there, this is not a real conflict.")
                hit["mention"] = a
            else:
                kept.append(pm)
        by_norm = {}
        for r in rows:
            m = re.match(r"(\S+) is (listed for|drawn on) ", r.get("why") or "")
            if r["tier"] == "red" and m:
                by_norm.setdefault(om.norm(m.group(1)), []).append((m.group(1), r))
        for group in by_norm.values():
            if len({t for t, _ in group}) > 1:
                for t, r in group:
                    other = sorted({x for x, _ in group} - {t})
                    r["note"] = (f"Another record prints this as {', '.join(other)}. They are probably the same "
                                 "item written two ways; settle both together.")
        out, docs = [], {}
        for r in rows:
            m = re.match(r"tag-like text not on the map: '(.*?)' at (.*?); not asserted", r.get("why") or "")
            if r.get("kind") == "mention" and m:
                d = docs.setdefault(r["item"], {"row": r, "seen": {}})
                seen = d["seen"].setdefault(m.group(1), [0, m.group(2)])
                seen[0] += 1
            else:
                out.append(r)
        for item, d in docs.items():
            n = len(d["seen"])
            out.append(dict(d["row"], kind="document text, not on the map",
                            why=f"{n} tag-like strings in this document are not on the map. None is asserted. "
                                "Are any of them items of this unit that the lists and drawings miss?",
                            fields=[{"field": text, "value": f"{c} time{'s' if c > 1 else ''}", "note": f"first at {where}"}
                                    for text, (c, where) in sorted(d["seen"].items())]))
        return out + kept

    def minutes(self):
        rows = read_rows(self.root / "timing.csv")
        secs = sum(float(r["seconds"] or 0) for r in rows)
        items = len({r["item"] for r in rows if r["action"] not in ("", "skip")})
        return {"seconds": round(secs, 1), "items_decided": items,
                "minutes_per_100": round(secs / 60 / items * 100, 1) if items else None}

    def next_ruling_id(self):
        nums = [int(m.group(1)) for r in read_rows(self.root / "rulings.csv")
                for m in [re.match(r"R-(\d+)$", r.get("ruling_id") or "")] if m]
        return f"R-{(max(nums) + 1 if nums else 1):04d}"

    def rule(self, body, rebuild=True, record=True):
        """One decision by a named person. A conflict gets a ruling row (the template one_map reads); any other
        row gets a review log row. A ruling, a correction and a deferral need a reason; "correct as shown" does
        not (the name and date are the record). A field verification needs evidence."""
        with self.lock:
            item, by, reason = body.get("item", ""), (body.get("by") or "").strip(), (body.get("reason") or "").strip()
            if not by:
                raise InputError("who is deciding? Enter your name or role first")
            plain_check = body.get("decision") == "confirm" and not body.get("ruling")
            if not reason and not plain_check:
                raise InputError("give a reason: the next person needs to know why")
            reason = reason or "Checked: correct as shown."
            evidence = (body.get("evidence") or "").strip()
            want = body.get("why_sha")  # the same item can be on the list more than once, for different reasons
            row = next((r for r in self.queue() if r["item"] == item and (not want or r["why_sha"] == want)), None)
            if not row:
                raise InputError(f"{item} is not on the review list any more; rebuild and look again")
            for prefix, fn in self.rule_handlers.items():
                if row["kind"].startswith(prefix):
                    result = fn(self, row, body)
                    self._time(row, body, body.get("decision") or body.get("ruling") or "decide")
                    if record:
                        self.log(by, "decided", item, {"decision": body.get("decision"), "reason": reason})
                    return result
            if row.get("conflict"):
                ruling = body.get("ruling", "")
                authority = body.get("authority") or "person"
                if ruling not in om.RULING_STATUS:
                    raise InputError(f"ruling must be one of {', '.join(om.RULING_STATUS)}")
                if authority == "field" and not evidence:
                    raise InputError("a field verification needs evidence: attach the photo or type the nameplate "
                                     "reading and where it is")
                if ruling == "accept_value" and not (body.get("chosen_value") or "").strip():
                    raise InputError("enter the value you are accepting")
                if ruling == "accept_source" and not (body.get("chosen_source") or "").strip():
                    raise InputError("pick which record is right")
                new = {"ruling_id": self.next_ruling_id(), "concerns": item, "attribute": "",
                       "ruling": ruling, "chosen_source": body.get("chosen_source", "") if ruling == "accept_source" else "",
                       "chosen_value": body.get("chosen_value", "") if ruling == "accept_value" else "",
                       "reason": reason, "by": by, "on": today(), "authority": authority, "evidence": evidence}
                path = self.root / "rulings.csv"
                before = path.read_bytes() if path.exists() else None
                append_row(path, RULING_COLS, new)
                if rebuild:
                    try:
                        self.build()
                    except InputError:
                        if before is None:
                            path.unlink()
                        else:
                            path.write_bytes(before)
                        raise
                self._time(row, body, ruling)
                if record:
                    self.log(by, "ruled", item, {"ruling_id": new["ruling_id"], "ruling": ruling, "reason": reason,
                                                 "evidence": evidence})
                return {"ruling_id": new["ruling_id"], "build": self.last_build,
                        "undo": {"rulings": [new["ruling_id"]], "checks": []}}
            decision = body.get("decision", "")
            if decision not in LOG_DECISIONS:
                raise InputError(f"decision must be one of {', '.join(LOG_DECISIONS)}")
            append_row(self.root / "review_log.csv", LOG_COLS,
                       {"item": item, "kind": row["kind"], "tier": row["tier"], "decision": decision, "note": reason,
                        "by": by, "on": today(), "evidence": evidence, "why_sha": row["why_sha"]})
            self._time(row, body, decision)
            if record:
                self.log(by, "checked", item, {"decision": decision, "reason": reason})
            return {"logged": decision, "undo": {"rulings": [], "checks": [[item, row["why_sha"]]]}}

    def _time(self, row, body, action):
        try:
            seconds = max(0.0, min(float(body.get("seconds") or 0), 3600.0))
        except (TypeError, ValueError):
            seconds = 0.0
        append_row(self.root / "timing.csv", TIMING_COLS,
                   {"item": row["item"], "tier": row["tier"], "kind": row["kind"], "opened_at": body.get("opened_at", ""),
                    "seconds": f"{seconds:.1f}", "by": body.get("by", ""), "action": action})

    def add_evidence(self, name, data):
        with self.lock:
            rel = f"evidence/{sha(data)[:12]}-{safe_name(name)}"
            self.path(rel).parent.mkdir(parents=True, exist_ok=True)
            self.path(rel).write_bytes(data)
            return {"path": rel, "sha256": sha(data)}

    # ---- activity: who did what, in order. Append-only; nothing in the page edits or deletes it
    def log(self, by, action, target="", detail=""):
        append_row(self.root / "activity.csv", ACTIVITY_COLS,
                   {"at": now(), "by": by or "", "action": action, "target": target,
                    "detail": detail if isinstance(detail, str) else json.dumps(detail, ensure_ascii=False)})

    def activity(self, limit=200):
        return read_rows(self.root / "activity.csv")[-limit:][::-1]

    # ---- several decisions at once, and taking one back
    def rule_many(self, body):
        """The same decision for several rows. Each row still gets its own ruling or log row; the map is rebuilt
        once. If any row is refused, nothing is written."""
        with self.lock:
            items = body.get("items") or []
            if not items:
                raise InputError("select at least one item")
            keep = {n: (self.root / n).read_bytes() if (self.root / n).exists() else None
                    for n in ("rulings.csv", "review_log.csv", "timing.csv")}
            share = round(float(body.get("seconds") or 0) / len(items), 1)
            done = {"rulings": [], "checks": []}
            try:
                for it in items:
                    one = dict(body, item=it["item"], why_sha=it.get("why_sha"), seconds=share)
                    r = self.rule(one, rebuild=False, record=False)
                    if r.get("ruling_id"):
                        done["rulings"].append(r["ruling_id"])
                    else:
                        done["checks"].append([it["item"], it.get("why_sha") or ""])
                if done["rulings"]:
                    self.build()
            except InputError:
                for n, data in keep.items():
                    if data is None:
                        (self.root / n).unlink(missing_ok=True)
                    else:
                        (self.root / n).write_bytes(data)
                raise
            self.log(body.get("by"), "decided", f"{len(items)} items",
                     dict(done, decision=body.get("ruling") or body.get("decision"), reason=body.get("reason", "")))
            return {"decided": len(items), "undo": done, "build": self.last_build}

    def withdraw(self, body):
        """Take decisions back: the rows leave rulings.csv / review_log.csv, the items return to the list, and
        the activity log keeps what was withdrawn, by whom and why. A full rebuild drops the old status."""
        with self.lock:
            by = (body.get("by") or "").strip()
            if not by:
                raise InputError("who is withdrawing this? Enter your name or role first")
            rulings = set(body.get("rulings") or [])
            checks = {(c[0], c[1]) for c in body.get("checks") or []}
            removed = []
            path = self.root / "rulings.csv"
            if rulings and path.exists():
                rows = read_rows(path)
                gone = [r for r in rows if r["ruling_id"] in rulings]
                removed += gone
                path.write_text(om.csv_text(RULING_COLS, [r for r in rows if r["ruling_id"] not in rulings]),
                                encoding="utf-8", newline="\n")
                if len(rows) == len(gone):
                    path.unlink()
            path = self.root / "review_log.csv"
            if checks and path.exists():
                rows = read_rows(path)
                gone = [r for r in rows if (r["item"], r["why_sha"]) in checks]
                removed += gone
                path.write_text(om.csv_text(LOG_COLS, [r for r in rows if (r["item"], r["why_sha"]) not in checks]),
                                encoding="utf-8", newline="\n")
            if not removed:
                raise InputError("nothing to withdraw: those decisions are not on file any more")
            self.log(by, "withdrew", f"{len(removed)} decision(s)", {"reason": body.get("reason", ""), "rows": removed})
            if rulings:
                self.build(full=True)
            return {"withdrawn": len(removed), "build": self.last_build}

    def decisions_for(self, item, why_sha):
        """What can be withdrawn for one row of the list."""
        rulings = [r["ruling_id"] for r in read_rows(self.root / "rulings.csv") if r["concerns"] == item]
        checks = [[r["item"], r["why_sha"]] for r in read_rows(self.root / "review_log.csv")
                  if r["item"] == item and r["why_sha"] == why_sha]
        return {"rulings": rulings[-1:], "checks": checks}

    # ---- removing or correcting a document
    def remove_files(self, originals, by, note=""):
        """Take documents out of the job. The original bytes move to removed/ (nothing is destroyed) and the
        activity log says who removed what."""
        with self.lock:
            if not (by or "").strip():
                raise InputError("who is removing this? Enter your name or role first")
            meta = self.meta()
            gone = [f for f in meta["files"] if f["original"] in set(originals)]
            if not gone:
                raise InputError("those documents are not in this project")
            site = self.site()
            for f in gone:
                self._unplace(site, f)
                src = self.path(f["original"])
                if src.exists():
                    (self.root / "removed").mkdir(exist_ok=True)
                    os.replace(src, self.root / "removed" / src.name)
                self.log(by, "removed document", f.get("id") or f["name"], {"kind": f["kind"], "note": note,
                                                                             "kept_at": f"removed/{src.name}"})
            meta["files"] = [f for f in meta["files"] if f["original"] not in set(originals)]
            write_json(self.site_path, site)
            write_json(self.root / "workbench.json", meta)
            self._rebuild_quietly()
            return {"removed": len(gone), "build": self.last_build}

    def _unplace(self, site, f):
        kind, placed, fid = f["kind"], f.get("placed") or "", f.get("id")
        if kind in ("sheet_read", "pid_pdf"):
            reg = self.root / "drawing_register.csv"
            rows = [r for r in read_rows(reg) if r["sheet"] != fid]
            reg.write_text(om.csv_text(("sheet", "rev", "plant", "unit", "owner", "path", "status"), rows),
                           encoding="utf-8", newline="\n")
        elif kind in ("maintenance_export", "instrument_index"):
            if (site.get(kind) or {}).get("path") == placed:
                site.pop(kind, None)
        elif kind == "datasheet":
            site["datasheets"] = [d for d in site.get("datasheets") or [] if d["path"] != placed]
        elif kind == "loop_list":
            site["loop_lists"] = [d for d in site.get("loop_lists") or [] if d["path"] != placed]
        elif kind == "record":
            site["records"] = [d for d in site.get("records") or [] if d["path"] != placed]
        elif kind == "document":
            mpath = self.root / "documents.json"
            if mpath.exists():
                man = json.loads(mpath.read_text(encoding="utf-8"))
                man["documents"] = [d for d in man["documents"] if d["path"] != placed]
                write_json(mpath, man)
                if not man["documents"]:
                    site.pop("documents", None)
        for key in ("datasheets", "loop_lists", "records"):
            if key in site and not site[key]:
                site.pop(key)
        if placed and self.path(placed).is_file():
            self.path(placed).unlink()

    def edit_files(self, originals, changes, by):
        """Correct what was typed when documents were added (revision, plant, unit, id, owner), one or many."""
        with self.lock:
            if not (by or "").strip():
                raise InputError("who is changing this? Enter your name or role first")
            changes = {k: v.strip() for k, v in (changes or {}).items()
                       if k in ("id", "rev", "plant", "unit", "owner") and (v or "").strip()}
            if not changes:
                raise InputError("nothing to change")
            if "id" in changes and len(originals) > 1:
                raise InputError("an id belongs to one document; change ids one at a time")
            files = [f for f in self.meta()["files"] if f["original"] in set(originals)]
            for f in files:
                if f.get("handler_kind"):
                    raise InputError(f"{f['name']}: change this one where it was added")
                data = self.path(f["original"]).read_bytes()
                fields = {k: f.get(k, "") for k in ("id", "rev", "plant", "unit", "owner", "register", "title")}
                before = {k: fields[k] for k in changes}
                fields.update(changes)
                site = self.site()
                self._unplace(site, f)
                write_json(self.site_path, site)
                meta = self.meta()
                meta["files"] = [x for x in meta["files"] if x["original"] != f["original"]]
                write_json(self.root / "workbench.json", meta)
                entry = self.add_file(f["name"], data, f["kind"], fields, log=False)
                if f["kind"] == "pid_pdf" and f.get("page"):
                    self.read_sheet(entry["id"], f["page"])
                self.log(by, "changed document", fields.get("id") or f["name"], {"from": before, "to": changes})
            self._rebuild_quietly()
            return {"changed": len(files), "build": self.last_build}

    def _rebuild_quietly(self):
        try:
            self.build()
        except InputError:
            pass  # the page shows why the map could not be built

    # ---- sign-off: a named person says the review is theirs, and the files they saw are fingerprinted
    def sign_off(self, body):
        with self.lock:
            by, statement = (body.get("by") or "").strip(), (body.get("statement") or "").strip()
            if not by:
                raise InputError("who is signing? Enter your name or role first")
            q = self.queue()
            prints = {n: sha((self.root / n).read_bytes()) if (self.root / n).exists() else None
                      for n in ("rulings.csv", "review_log.csv", "out/graph.json", "site.json")}
            entry = {"by": by, "at": now(), "statement": statement or "I reviewed the items marked checked.",
                     "checked": sum(1 for r in q if r.get("reviewed")), "open": sum(1 for r in q if not r.get("reviewed")),
                     "open_conflicts": sum(1 for r in q if r["tier"] == "red"), "files_sha256": prints}
            p = self.root / "signoff.json"
            doc = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"schema": "workbench-signoff-1", "signoffs": []}
            doc["signoffs"].append(entry)
            write_json(p, doc)
            self.log(by, "signed off", f"{entry['checked']} checked, {entry['open']} open", entry["statement"])
            return entry

    def signoffs(self):
        p = self.root / "signoff.json"
        if not p.exists():
            return []
        out = json.loads(p.read_text(encoding="utf-8"))["signoffs"]
        for e in out:  # has anything changed since this person signed?
            e["changed_since"] = sorted(n for n, h in e["files_sha256"].items()
                                        if (sha((self.root / n).read_bytes()) if (self.root / n).exists() else None) != h)
        return out

    # ---- ask
    def tool(self, script, *args):
        r = subprocess.run([sys.executable, "-B", str(HERE / script), *map(str, args)], capture_output=True,
                           text=True, encoding="utf-8", errors="replace", timeout=600)
        if r.returncode != 0:
            raise InputError((r.stderr or r.stdout or f"{script} failed").strip().splitlines()[-1])
        return r.stdout

    def ask(self, kind, item):
        g = self.root / "out" / "graph.json"
        if not g.exists():
            raise InputError("build the map first")
        return json.loads(self.tool("one_map.py", "ask", "--map", g, "--question-kind", kind, "--item", item, "--json"))

    def explorer(self):
        with self.lock:
            g = self.root / "out" / "graph.json"
            if not g.exists():
                raise InputError("build the map first")
            out = self.root / "out" / "explorer"
            if out.exists():
                shutil.rmtree(out)
            self.tool("map_explorer.py", "export", "--map", g, "--out", out)
            return {"path": "out/explorer/index.html"}

    def search(self, text):
        g = self.graph() or {"nodes": []}
        t = text.strip().lower()
        hits = [{"id": n["id"], "tag": n.get("tag"), "kind": n["kind"], "name": n.get("name")}
                for n in g["nodes"] if t and (t in (n.get("tag") or "").lower() or t in (n.get("name") or "").lower())
                and n["kind"] != "conflict"]
        return hits[:50]

    # ---- export
    def tables(self):
        g = self.graph()
        if not g:
            raise InputError("build the map first")
        equipment, instruments = [], []
        for n in sorted(g["nodes"], key=lambda n: n["id"]):
            if n["kind"] in om.ONE_MAP_KINDS or not n.get("tag") or n["kind"] in ("plant", "system", "loop"):
                continue
            attrs = {}
            for a in n.get("attributes") or []:
                attrs.setdefault(a["name"], []).append(str(a["value"]))
            where = "; ".join(f"{a.get('sheet', '')}" + (f":{a['zone']}" if a.get("zone") else "")
                              for a in n.get("appearances") or [])
            row = {"tag": n["tag"], "id": n["id"], "kind": n["kind"], "class": n.get("class", ""),
                   "description": n.get("name", ""), "scope": n.get("scope", ""), "owner": n.get("owner", ""),
                   "listed_in": "; ".join(n.get("listed_in") or []), "on_drawings": where,
                   "safety": n.get("safety", ""), "status": n.get("status", ""),
                   **{k: " | ".join(dict.fromkeys(attrs.get(k, []))) for k in
                      ("manufacturer", "model", "serial_number", "size")}}
            (instruments if n["kind"] in ("instrument", "controller", "final_element") else equipment).append(row)
        cols = ["tag", "kind", "class", "description", "manufacturer", "model", "serial_number", "size", "scope",
                "owner", "listed_in", "on_drawings", "safety", "status", "id"]
        queue = self.queue()
        qcols = ["rank", "tier", "owner", "plant", "unit", "item", "kind", "why", "safety", "spot_check", "reviewed"]
        qrows = [dict(r, reviewed=(f"{r['reviewed']['decision']} by {r['reviewed']['by']} on {r['reviewed']['on']}: "
                                   f"{r['reviewed']['note']}" if r.get("reviewed") else "")) for r in queue]
        tables = [("Equipment", cols, equipment), ("Instruments", cols, instruments), ("Review list", qcols, qrows),
                  ("Rulings", list(RULING_COLS), read_rows(self.root / "rulings.csv")),
                  ("Review log", list(LOG_COLS), read_rows(self.root / "review_log.csv"))]
        for fn in self.export_sheets:
            tables.extend(fn(self) or [])
        signs = [{"by": e["by"], "at": e["at"], "statement": e["statement"], "checked": e["checked"], "open": e["open"],
                  "open_conflicts": e["open_conflicts"],
                  "changed_since": ", ".join(e["changed_since"]) or "nothing"} for e in self.signoffs()]
        tables.append(("Sign-off", ["by", "at", "statement", "checked", "open", "open_conflicts", "changed_since"], signs))
        tables.append(("Activity", list(ACTIVITY_COLS), read_rows(self.root / "activity.csv")))
        return tables

    def export(self):
        with self.lock:
            tables = self.tables()
            out = self.root / "exports"
            out.mkdir(exist_ok=True)
            written, unavailable = [], []
            for name, cols, rows in tables:
                rel = f"exports/{om.slug(name)}.csv"
                self.path(rel).write_text(om.csv_text(cols, rows), encoding="utf-8-sig", newline="\n")
                written.append(rel)
            try:
                import xlsx_write
                xlsx_write.write_workbook(out / "workbook.xlsx",
                                          [(n, list(c), [[r.get(k, "") for k in c] for r in rows]) for n, c, rows in tables])
                written.append("exports/workbook.xlsx")
            except ImportError:
                unavailable.append("Excel workbook: xlsx_write.py is not in this checkout")
            shutil.copyfile(self.root / "out" / "graph.json", out / "map.json")
            written.append("exports/map.json")
            try:
                self.tool("one_map.py", "jsonld", "--map", self.root / "out" / "graph.json", "--out", out / "map.jsonld")
                written.append("exports/map.jsonld")
            except InputError as exc:
                unavailable.append(f"JSON-LD: {exc}")
            unavailable.append("Ignition tags and PI AF sheet: generate.py takes a process model, not this map; "
                               "no adapter exists yet, so nothing is written")
            return {"written": written, "unavailable": unavailable}

    def state(self):
        site = self.site()
        meta = self.meta()
        have = {"text_layer": (HERE / "text_layer_sheet.py").exists(), "pymupdf": importlib.util.find_spec("fitz") is not None,
                "xlsx": (HERE / "xlsx_write.py").exists(), "mcp": importlib.util.find_spec("mcp") is not None}
        registers = sorted(p.stem for p in (HERE.parent / "schemas" / "context-map" / "templates").glob("*.csv"))
        self.count_open()
        return {"project": str(self.root), "site": site["site"], "plants": site.get("plants") or [],
                "files": meta["files"], "sheets": read_rows(self.root / "drawing_register.csv"),
                "last_build": self.last_build, "built": (self.root / "out" / "graph.json").exists(),
                "doc_kinds": {k: {"label": v["label"], "ext": v["ext"], "needs": v["needs"]}
                              for k, v in self.doc_kinds.items()},
                "registers": registers, "have": have, "minutes": self.minutes(),
                "tabs": [{"id": t["id"], "title": t["title"]} for t in self.tabs],
                "signoffs": self.signoffs(), "activity": self.activity(40),
                "ruling_choices": list(om.RULING_STATUS), "question_kinds": sorted(om.onto_mod.QUESTION_KINDS),
                "agent": {"graph": str(self.root / "out" / "graph.json"),
                          "command": f'python scripts/one_map.py ask --map "{self.root / "out" / "graph.json"}" '
                                     "--question-kind KIND --item TAG --json"}}


def load_extension(project, path):
    spec = importlib.util.spec_from_file_location(f"workbench_ext_{len(project.extensions)}", path)
    if spec is None:
        raise InputError(f"can't load extension {path}")
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(Path(path).resolve().parent))
    spec.loader.exec_module(mod)
    if not hasattr(mod, "register"):
        raise InputError(f"{path}: an extension defines register(workbench)")
    mod.register(project)
    project.extensions.append(str(path))


MIME = {".html": "text/html; charset=utf-8", ".json": "application/json", ".csv": "text/csv; charset=utf-8",
        ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".pdf": "application/pdf",
        ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", ".txt": "text/plain; charset=utf-8",
        ".md": "text/plain; charset=utf-8", ".jsonld": "application/ld+json", ".bin": "application/octet-stream",
        ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".webp": "image/webp"}
CSP = "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; frame-src 'self'; object-src 'none'; base-uri 'none'"


def make_handler(project):
    class Handler(BaseHTTPRequestHandler):
        server_version = "workbench"

        def log_message(self, *a):
            pass

        def local(self):
            host = (self.headers.get("Host") or "").split(":")[0]
            return host in ("127.0.0.1", "localhost")

        def send(self, code, body, ctype="application/json", extra=None):
            if isinstance(body, (dict, list)):
                body = json.dumps(body, ensure_ascii=False).encode("utf-8")
            elif isinstance(body, str):
                body = body.encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def body(self):
            n = int(self.headers.get("Content-Length") or 0)
            if n > MAX_UPLOAD:
                raise InputError("that file is larger than 200 MB")
            return self.rfile.read(n)

        def handle_any(self, method):
            url = urllib.parse.urlsplit(self.path)
            q = {k: v[0] for k, v in urllib.parse.parse_qs(url.query).items()}
            path = urllib.parse.unquote(url.path)
            if not self.local():
                return self.send(403, {"error": "this page only answers on 127.0.0.1"})
            if method != "GET" and self.headers.get("X-Workbench") != "1":
                return self.send(403, {"error": "changes come from the workbench page only"})
            try:
                fn = project.routes.get((method, path))
                if fn:
                    data = self.body() if method != "GET" else b""
                    return self.send(200, fn(project, q, data))
                if method == "GET":
                    return self.get(path, q)
                if method == "PUT":
                    return self.put(path, q)
                if method == "POST":
                    return self.post(path, q)
                return self.send(405, {"error": "read-only"})
            except InputError as exc:
                return self.send(400, {"error": str(exc)})
            except (om.InputError, ValueError, KeyError, OSError) as exc:
                return self.send(400, {"error": f"{type(exc).__name__}: {exc}"})

        def do_GET(self):
            self.handle_any("GET")

        def do_PUT(self):
            self.handle_any("PUT")

        def do_POST(self):
            self.handle_any("POST")

        def do_DELETE(self):
            self.send(405, {"error": "nothing is deleted from here; remove files in the project folder yourself"})

        def get(self, path, q):
            if path == "/":
                return self.send(200, workbench_page.render(project.tabs), "text/html; charset=utf-8",
                                 {"Content-Security-Policy": CSP})
            if path == "/app.js":
                return self.send(200, workbench_page.script(project.tabs), MIME[".js"])
            if path == "/app.css":
                return self.send(200, workbench_page.STYLE, MIME[".css"])
            if path == "/api/state":
                return self.send(200, project.state())
            if path == "/api/queue":
                return self.send(200, {"rows": project.queue(), "minutes": project.minutes()})
            if path == "/api/ask":
                return self.send(200, project.ask(q.get("kind", ""), q.get("item", "")))
            if path == "/api/decisions":
                return self.send(200, project.decisions_for(q.get("item", ""), q.get("why_sha", "")))
            if path == "/api/activity":
                return self.send(200, project.activity(500))
            if path == "/api/search":
                return self.send(200, project.search(q.get("q", "")))
            if path == "/api/crop":
                return self.crop(q)
            if path.startswith("/files/"):
                p = project.path(path[len("/files/"):])
                if not p.is_file():
                    return self.send(404, {"error": "no such file in the project"})
                headers = {"Content-Security-Policy": "sandbox"} if p.suffix.lower() in (".html", ".htm", ".svg") else {}
                if p.parent.name == "explorer" and p.name == "index.html":
                    headers = {}  # the explorer page carries its own strict policy
                if q.get("download"):
                    headers["Content-Disposition"] = f'attachment; filename="{p.name}"'
                return self.send(200, p.read_bytes(), MIME.get(p.suffix.lower(), "application/octet-stream"), headers)
            return self.send(404, {"error": "not found"})

        def crop(self, q):
            """A PNG of the part of the page where a tag was read (needs PyMuPDF and a sheet read from a PDF here)."""
            try:
                import fitz
            except ImportError:
                return self.send(404, {"error": "PyMuPDF is not installed"})
            entry = next((x for x in project.meta()["files"] if x["kind"] == "pid_pdf" and x.get("id") == q.get("sheet")
                          and x.get("page")), None)
            if not entry:
                return self.send(404, {"error": "no PDF page for that sheet"})
            doc = fitz.open(project.path(entry["original"]))
            page = doc[int(entry["page"]) - 1]
            r = page.rect
            try:
                x0, y0, x1, y1 = [float(v) for v in (q.get("box") or "").split(",")]
                pad = 60
                clip = fitz.Rect(r.x0 + r.width * x0 / 1000 - pad, r.y0 + r.height * y0 / 1000 - pad,
                                 r.x0 + r.width * x1 / 1000 + pad, r.y0 + r.height * y1 / 1000 + pad) & r
                zoom = 3
            except ValueError:
                clip, zoom = r, 1.2
            png = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), clip=clip).tobytes("png")
            return self.send(200, png, "image/png")

        def put(self, path, q):
            data = self.body()
            if path == "/api/upload":
                return self.send(200, project.add_file(q.get("name", ""), data, q.get("kind", ""), q))
            if path == "/api/evidence":
                return self.send(200, project.add_evidence(q.get("name", ""), data))
            return self.send(404, {"error": "not found"})

        def post(self, path, q):
            raw = self.body()
            body = json.loads(raw.decode("utf-8")) if raw else {}
            if path == "/api/build":
                return self.send(200, project.build(full=bool(body.get("full"))))
            if path == "/api/read":
                return self.send(200, project.read_sheet(body.get("sheet", ""), body.get("page", 1),
                                                         body.get("zones") or "8x12",
                                                         body.get("zone_origin") or "bottom-right"))
            if path == "/api/rule":
                return self.send(200, project.rule(body))
            if path == "/api/rule-many":
                return self.send(200, project.rule_many(body))
            if path == "/api/withdraw":
                return self.send(200, project.withdraw(body))
            if path == "/api/files/remove":
                return self.send(200, project.remove_files(body.get("originals") or [], body.get("by"), body.get("note", "")))
            if path == "/api/files/edit":
                return self.send(200, project.edit_files(body.get("originals") or [], body.get("changes"), body.get("by")))
            if path == "/api/signoff":
                return self.send(200, project.sign_off(body))
            if path == "/api/timing":
                row = {"item": body.get("item", ""), "tier": body.get("tier", ""), "kind": body.get("kind", "")}
                project._time(row, body, "skip")
                return self.send(200, {"ok": True})
            if path == "/api/explorer":
                return self.send(200, project.explorer())
            if path == "/api/export":
                return self.send(200, project.export())
            return self.send(404, {"error": "not found"})

    return Handler


def serve(project, port=8765):
    return ThreadingHTTPServer(("127.0.0.1", port), make_handler(project))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("project", help="the project folder (created with --new)")
    ap.add_argument("--new", metavar="SITE_NAME", help="create an empty project in that folder first")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--extension", action="append", default=[], help="a Python file with register(workbench)")
    ap.add_argument("--no-browser", action="store_true")
    a = ap.parse_args(argv)
    project = Project(a.project)
    try:
        if a.new:
            project.create(a.new)
        if not project.site_path.exists():
            raise InputError(f"{project.root}: no site.json here. Use --new \"Site name\" to start a project")
        for ext in a.extension:
            load_extension(project, ext)
        if any(project.root.joinpath("sheets").glob("*.json")) or project.site().get("maintenance_export"):
            try:
                project.build()
            except InputError:
                pass  # the page shows the build error
        httpd = serve(project, a.port)
    except (InputError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    url = f"http://127.0.0.1:{httpd.server_address[1]}/"
    print(f"workbench: {project.root}\nopen {url}  (Ctrl+C to stop)")
    if not a.no_browser:
        threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
