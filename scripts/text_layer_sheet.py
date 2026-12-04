"""Turn one PDF page that has a text layer into a one-map sheet read (`one-map-sheet-1`): tags only, no connections.

    python scripts/text_layer_sheet.py set.pdf --page 48 --sheet 660-PI-200 --rev 0 --plant WTP --unit 660 \
        --out my-site/sheets/660-PI-200.json
    python scripts/text_layer_sheet.py set.pdf --page 48 --sheet 660-PI-200 --rev 0 --plant WTP \
        --zones 8x12 --zone-frame 20,25,930,975 --zone-origin bottom-right --out sheet.json

`--page` is the 1-based PDF page number (the first page is 1), the same counting scripts/pdf_tag_check.py uses.

A P&ID exported from CAD usually keeps its text: every tag is in the PDF as words with positions. This reads those
words and writes the tags it can stand behind into the two item sections of a sheet read, each with its sheet zone
and box, so `one_map.py build` can place them like any other sheet read. It reads no lines and no symbols.

NO CONNECTIONS ARE PRODUCED. A text layer holds words, not pipes or signal lines: `lines`, `signal_lines`, `offpage`
and `untagged` are written empty, no instrument is placed on a vessel or a line, and the output says so in `note`
and in `conversion.not_converted`. Connections come from a drawing reader's prediction (one_map.py
sheet-from-prediction) or from a person.

How tags are found (general rules; nothing here is tuned to one drawing):

- one word that is a tag: letters and a number, with or without an area number in front (`FIT-101`, `P101`,
  `660-TK-001`), or letters and two to four short number groups (`P-2-3-1`, `AIT-2-2-1`). A pipe line number such
  as `14"-TW-660-001-CSG-NA` is one word and is not taken apart;
- an instrument bubble with the letters printed over the number (`FIT` over `101`): joined as `FIT-101` with the
  rule scripts/pdf_tag_check.py already uses (the number sits centred on the next line);
- letters followed by the number on the same line (`FIT 101`): joined as `FIT-101`;
- a site's own one-word tag forms: `--tag-pattern REGEX` (repeatable; `tag_patterns` in code), each tried on a
  whole word after the built-in forms. A named group `letters` in the pattern says which part is the letter code.

Letters must be printed in capitals. Text that is not upright on the page as displayed is read for one-word tags
only (a bubble is not joined from sideways text).

Sections follow the Ontology one_map builds with (ontology.py, schemas/context-map/classes.json), in its order: the
site's `letter_overrides`, the tag letter rules, the `equipment_prefixes`. Pass the site file's two keys
(`--site site.json`, or `--letter-override BF=manual_valve` / `--equipment-prefix PP=pump`; given at all, the
prefixes replace the repo's defaults, as in a site file) and a tag lands where the site's conventions put it:
letters overridden to an instrument class and letters matching a letter rule go to `instruments`; letters overridden
to any other class (a pump, a manual valve) and equipment prefixes go to `equipment`. A bubble with unknown letters
is an instrument. Any other tag whose letters the Ontology cannot tell is still written (an area-numbered tag such
as `660-PP-002` under `equipment`, the rest under `instruments`, where the format puts items a person still has to
place) with a `review_note` that starts "section unclear", and is listed in `conversion.section_unclear`. Every item
carries `how_found`.

What is NOT turned into an item is kept under `possible_mentions` with the text, the place and the reason, for a
person to decide:

- a tag inside the title block, or inside a line of running text (a note, a description);
- a tag with the same form as this sheet's own drawing number (`660-PI-201` on sheet `660-PI-200`): a drawing
  reference such as an off-page connector label, not an indicator;
- a tag printed right next to such a drawing reference (a connector label often names an item on another sheet);
- text naming more than one tag (`660-PP-017/018`, `LE/LT-2-1-1`): kept once, as printed, with the tags it may
  mean under `candidates`. It is not split into items, and it cannot be one item, because a tag in a sheet read
  cannot hold "/";
- letters over more than one number, instrument letters with no number (valve positions such as `NC` and `FO` are
  left out), and a one-letter code that is not an equipment prefix or a site letter override.

A tag printed twice in the drawing itself stays twice in its section: that is the format's own `duplicate tag`
review item. A tag that is an item once and is also printed in a note or the title block is one item plus a possible
mention. `possible_mentions` is an addition to the sheet read that one_map's sheet parser ignores; it is listed and
counted in `conversion` so nothing is dropped without a trace.

A page with fewer than 150 words has no usable text layer (outlined CAD text, or a scan): it is refused, with the
same threshold as pdf_tag_check.py. Needs PyMuPDF (pip install pymupdf); everything else is stdlib.

    read_page_words(pdf_path, page)   -> (words, (width, height)) in the page as displayed
    sheet_from_words(words, page_size, *, sheet, revision, plant, unit="", rows=None, cols=None, frame=None,
                     origin="bottom-right", source=None, tag_patterns=None, equipment_prefixes=None,
                     letter_overrides=None)                -> the sheet read (a dict)
    text_layer_sheet(pdf_path, *, page, sheet, revision, plant, unit="", rows=None, cols=None, frame=None,
                     origin="bottom-right", tag_patterns=None, equipment_prefixes=None, letter_overrides=None)
    sheet_from_pdf(pdf_path, *, page, sheet, revision, plant, unit="", zones="8x12", zone_origin="bottom-right",
                   frame=None, tag_patterns=None, equipment_prefixes=None, letter_overrides=None)
                                      the same, with the zone grid as "ROWSxCOLS" text
    summary_line(read)                -> the one-line summary the CLI prints
"""
import argparse
import hashlib
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ontology as onto_mod  # noqa: E402
import pdf_tag_check as ptc  # noqa: E402
import sheet_zone as sz  # noqa: E402

SHEET_SCHEMA = "one-map-sheet-1"  # one_map.SHEET_SCHEMA; the test loads the output through one_map itself
MIN_WORDS = ptc.MIN_WORDS_FOR_TEXT_LAYER
# AREA-LETTERS-NUMBER or LETTERS-NUMBER in one word; a suffix letter or two may follow the number
# or LETTERS followed by two to four short number groups (P-2-3-1, AIT-2-2-1)
SINGLE_TAG = re.compile(r"(?:(\d{1,4})-)?([A-Z]{1,5})(?:(-?)(\d{2,6})([A-Z]{0,2})|((?:-\d{1,4}){2,4})([A-Z]?))")
# two or more letter codes sharing one number (LE/LT-2-1-1)
SLASH_LETTERS = re.compile(r"((?:\d{1,4}-)?)([A-Z]{1,5}(?:/[A-Z]{1,5})+)"
                           r"(-?\d{2,6}[A-Z]{0,2}|(?:-\d{1,4}){2,4}[A-Z]?)")
MULTI_TAG = re.compile(r"((?:\d{1,4}-)?[A-Z]{1,5}-?)(\d{2,6}[A-Z]{0,2})((?:/(?:\d{1,6}[A-Z]{0,2}|[A-Z]{1,2}))+)")
ONE_NUMBER = re.compile(r"\d{2,6}[A-Z]?")
# words that are not instrument letters even when a number is printed under or after them
NOT_LETTERS = ptc.STOP | {"TANK", "PUMP", "LINE", "NOTE", "NOTES", "TYP", "MIN", "MAX", "AREA", "UNIT", "ZONE",
                          "TRAIN", "STAGE", "PHASE", "ITEM", "DETAIL", "SEE", "AND", "THE", "TO", "FROM", "AT", "EL",
                          "ELEV", "DIA", "QTY", "TOTAL", "SUITE", "BOX", "TEL", "FAX", "PH"}
# valve positions printed beside a valve (normally closed, fail open, locked open, ...): not instrument letters
VALVE_STATES = {"NC", "NO", "FC", "FO", "FL", "FI", "LC", "LO", "CSC", "CSO"}
TITLE_WORDS = {"SHEET", "REV", "DATE", "SCALE", "TITLE", "PROJECT", "DWG", "DRAWING", "DRAWN", "CHECKED", "APPROVED",
               "CLIENT", "REVISION"}
RUNNING_LINE_WORDS = 5    # a line with this many words is running text (a note), not a label
RUNNING_BLOCK_WORDS = 12  # so is a block of text with this many words
NEAR_REFERENCE = 3.2      # "next to" a drawing reference: within this many text heights
PAIR_GAP = 1.0            # letters and number on one line: at most this many text heights apart


class InputError(Exception):
    pass


def _fitz():
    try:
        import pymupdf
        return pymupdf
    except ImportError:
        try:
            import fitz
            return fitz
        except ImportError:
            raise InputError("text_layer_sheet.py needs PyMuPDF to read a PDF's text layer: "
                             "pip install pymupdf") from None


def read_page_words(pdf_path, page):
    """Words of one PDF page (1-based) with their boxes in the page AS DISPLAYED (rotation applied, y downward).
    Returns (words, (width, height)); a word is (x0, y0, x1, y1, text, block, line, upright)."""
    fitz = _fitz()
    try:
        doc = fitz.open(str(pdf_path))
    except Exception as exc:  # noqa: BLE001  PyMuPDF raises its own error types for a missing or broken file
        raise InputError(f"{pdf_path}: cannot be opened as a PDF ({exc})") from None
    try:
        if not isinstance(page, int) or isinstance(page, bool) or not 1 <= page <= doc.page_count:
            raise InputError(f"page {page} is outside the PDF (pages are numbered 1 to {doc.page_count})")
        p = doc[page - 1]
        m = p.rotation_matrix
        turn = fitz.Matrix(m.a, m.b, m.c, m.d, 0, 0)
        lines = []
        for block in p.get_text("dict").get("blocks", []):
            for line in block.get("lines", []) if block.get("type") == 0 else []:
                d = fitz.Point(line["dir"][0], line["dir"][1]) * turn
                lines.append((line["bbox"], abs(d.x - 1) < 0.02 and abs(d.y) < 0.02))
        words = []
        for w in p.get_text("words"):
            cx, cy = (w[0] + w[2]) / 2, (w[1] + w[3]) / 2
            holding = [(b[2] - b[0]) * (b[3] - b[1]) for b, _ in lines if b[0] <= cx <= b[2] and b[1] <= cy <= b[3]]
            if holding:
                best = min(holding)
                upright = next(up for b, up in lines if b[0] <= cx <= b[2] and b[1] <= cy <= b[3]
                               and (b[2] - b[0]) * (b[3] - b[1]) == best)
            else:
                upright = True
            a, b = fitz.Point(w[0], w[1]) * m, fitz.Point(w[2], w[3]) * m
            words.append((min(a.x, b.x), min(a.y, b.y), max(a.x, b.x), max(a.y, b.y), w[4], w[5], w[6], upright))
        return words, (p.rect.width, p.rect.height)
    finally:
        doc.close()


def _core(text):
    """A word without the brackets and punctuation around it."""
    return text.strip().lstrip("([{").rstrip(")]},.;:")


def _union(boxes):
    return [min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)]


def _height(box):
    return max(0.1, min(box[2] - box[0], box[3] - box[1]))


def _gap(a, b):
    """How far apart two boxes are (0 when they touch or overlap): the larger of the gaps along x and y."""
    return max(0.0, a[0] - b[2], b[0] - a[2], a[1] - b[3], b[1] - a[3])


def title_block(words, page_size):
    """The title block's box, found from its printed field names (SHEET, REV, DATE, SCALE, ...): the cluster of at
    least three different ones, padded, and run out to the page edges it sits against. None when there is none."""
    w, h = page_size
    hits = [x for x in words if _core(x[4]).upper().rstrip(".:") in TITLE_WORDS]
    if len(hits) < 3:
        return None
    xs, ys = sorted((x[0] + x[2]) / 2 for x in hits), sorted((x[1] + x[3]) / 2 for x in hits)
    mx, my = xs[len(xs) // 2], ys[len(ys) // 2]
    reach = 0.3 * (w * w + h * h) ** 0.5
    hits = [x for x in hits if abs((x[0] + x[2]) / 2 - mx) <= reach and abs((x[1] + x[3]) / 2 - my) <= reach]
    if len({_core(x[4]).upper().rstrip(".:") for x in hits}) < 3:
        return None
    box = _union(hits)
    box = [box[0] - 0.015 * w, box[1] - 0.015 * h, box[2] + 0.015 * w, box[3] + 0.015 * h]
    if box[0] < 0.1 * w:
        box[0] = 0.0
    if box[1] < 0.1 * h:
        box[1] = 0.0
    if box[2] > 0.9 * w:
        box[2] = w
    if box[3] > 0.9 * h:
        box[3] = h
    if (box[2] - box[0]) * (box[3] - box[1]) > 0.4 * w * h:
        return None  # field names all over the page: not one title block
    return box


def _inside(box, region):
    cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    return region is not None and region[0] <= cx <= region[2] and region[1] <= cy <= region[3]


def _parts(tag):
    """(has area number, letters, has several number groups) of a one-word tag, or None."""
    m = SINGLE_TAG.fullmatch(tag or "")
    return (bool(m.group(1)), m.group(2), bool(m.group(6))) if m else None


def _convention(value, what):
    if value is None:
        return None
    if not isinstance(value, dict) or not all(isinstance(k, str) and k and isinstance(v, str) for k, v in
                                              value.items()):
        raise InputError(f"{what} must map tag letters to a class id, e.g. {{\"PP\": \"pump\"}}")
    return dict(value)


class _Rules:
    """Tag letters -> section, with the Ontology one_map itself uses (ontology.py, schemas/context-map/classes.json).
    equipment_prefixes and letter_overrides are a site file's keys of the same names, passed straight through."""

    def __init__(self, equipment_prefixes=None, letter_overrides=None):
        try:
            self.onto = onto_mod.Ontology.load(
                letter_overrides=_convention(letter_overrides, "letter_overrides"),
                equipment_prefixes=_convention(equipment_prefixes, "equipment_prefixes"))
        except onto_mod.OntologyError as exc:
            raise InputError(str(exc)) from None
        except (OSError, ValueError, KeyError) as exc:
            raise InputError(f"the repo's tag letter rules could not be loaded ({exc})") from None
        self.prefixes = set(self.onto.prefixes)

    def instrument(self, letters):
        return any(pat.match(letters) for pat, _ in self.onto.letter_rules)

    def section(self, letters, area, form):
        """(section, how, review note or None) for a tag's letters, in the order ontology.Ontology.infer uses: the
        site's letter overrides, the letter rules, the equipment prefixes. An override to an instrument class goes
        to `instruments`, to any other class (a pump, a manual valve) to `equipment`; the letter rules are
        instrument and instrumented-valve codes, which the sheet format keeps under `instruments`."""
        onto = self.onto
        if letters in onto.letter_overrides:
            cid = onto.letter_overrides[letters]
            return ("instruments" if onto.root(cid) == "instrument" else "equipment",
                    f"site letter override {letters} = {cid}", None)
        for pat, rule in onto.letter_rules:
            if pat.match(letters):
                return "instruments", f"letters {letters} match a tag letter rule ({rule['class']})", None
        if letters in onto.prefixes:
            return "equipment", f"letters {letters} are an equipment prefix ({onto.prefixes[letters]})", None
        if form == "bubble":
            return "instruments", "letters printed over a number (an instrument bubble)", None
        note = (f"section unclear: {letters} is in no tag letter rule, letter override or equipment prefix; a "
                "person says whether this is equipment or an instrument (a site's own letters go in "
                "equipment_prefixes / letter_overrides)")
        if area:
            return "equipment", f"area-numbered tag; letters {letters} are not a known letter code", note
        return "instruments", f"letters {letters} are not a known letter code", note


def find_occurrences(words, rules, patterns=()):
    """Every tag-shaped piece of text on the page, before any decision: a list of dicts with `tag` (None for text
    that names no single tag), `printed`, `box`, `form` and, when it cannot be one tag, `partial` (the reason)."""
    found, used = [], set()
    upright = [w for w in words if w[7]]
    by_line = defaultdict(list)
    for i, w in enumerate(words):
        by_line[(w[5], w[6])].append(i)
    index = {id(w): i for i, w in enumerate(words)}
    for i, w in enumerate(words):  # one word
        core = _core(w[4])
        m = SINGLE_TAG.fullmatch(core)
        if m:
            area, letters, hyphen = m.group(1), m.group(2), m.group(3)
            if len(letters) == 1 and not hyphen and not m.group(6):
                continue  # "A12", "V101" without a hyphen: grid references and codes, not read as tags
            occ = {"tag": core, "printed": w[4], "box": list(w[:4]), "form": "one word", "letters": letters,
                   "area": bool(area), "word": i}
            if (len(letters) == 1 and not area and letters not in rules.prefixes
                    and letters not in rules.onto.letter_overrides):
                occ["partial"] = (f"one-letter code {letters} is not an equipment prefix or a site letter "
                                  "override")
            found.append(occ)
            used.add(i)
            continue
        m = SLASH_LETTERS.fullmatch(core)
        if m:
            names = [m.group(1) + code + m.group(3) for code in m.group(2).split("/")]
            found.append({"tag": None, "printed": w[4], "box": list(w[:4]), "form": "one word", "word": i,
                          "candidates": names, "letters": m.group(2).split("/")[0], "area": bool(m.group(1)),
                          "partial": f"names more than one tag sharing one number ({core}); kept as printed, not "
                                     "split: a sheet read's tag cannot hold '/', so a person enters each"})
            used.add(i)
            continue
        m = MULTI_TAG.fullmatch(core)
        if m:
            head, first, rest = m.group(1), m.group(2), m.group(3).strip("/").split("/")
            stem = re.match(r"\d*", first).group(0)
            names = [head + first]
            for part in rest:
                if part.isalpha():
                    names.append(head + stem + part)
                elif len(re.match(r"\d*", part).group(0)) >= len(stem):
                    names.append(head + part)
                else:
                    names.append(None)
            names = [n for n in names if n]
            found.append({"tag": None, "printed": w[4], "box": list(w[:4]), "form": "one word", "word": i,
                          "candidates": names, "letters": _parts(names[0])[1] if _parts(names[0]) else "",
                          "area": bool(_parts(names[0]) and _parts(names[0])[0]),
                          "partial": f"names more than one tag ({core}); each needs confirming"})
            used.add(i)
            continue
        for pattern in patterns:  # a site's own tag forms (tag_patterns), tried after the built-in ones
            m = pattern.fullmatch(core)
            if not m:
                continue
            lead = re.match(r"(\d+-)?([A-Za-z]*)", core)
            letters = (m.groupdict().get("letters") or lead.group(2) or "").upper()
            occ = {"tag": core, "printed": w[4], "box": list(w[:4]), "form": "one word (site tag pattern)",
                   "letters": letters, "area": bool(lead.group(1)), "word": i}
            if "/" in core:
                occ.update(tag=None, candidates=[],
                           partial=f"matches a site tag pattern but holds '/' ({core}); kept as printed, not "
                                   "split: a sheet read's tag cannot hold '/', so a person enters each")
            found.append(occ)
            used.add(i)
            break
    for w in upright:  # letters over a number (a bubble), then letters followed by a number on the same line
        i = index[id(w)]
        text = _core(w[4])
        if i in used or not ptc.LETTERS.fullmatch(text) or text in NOT_LETTERS:
            continue
        below = ptc.number_below(w, upright)
        if below and ptc.NUMBER.fullmatch(below[4].upper()):
            box = [min(w[0], below[0]), w[1], max(w[2], below[2]), below[3]]
            numbers = [n for n in re.split(r"[\s,]+", below[4]) if n]
            occ = {"printed": f"{text} {below[4]}", "box": box, "form": "bubble", "letters": text, "area": False,
                   "word": i}
            if len(numbers) == 1 and "," not in below[4] and ONE_NUMBER.fullmatch(numbers[0].upper()):
                occ["tag"] = f"{text}-{numbers[0].upper()}"
            else:
                occ.update(tag=None, partial=f"letters {text} over more than one number, or a number that is not "
                                             f"one loop number ({below[4]})",
                           candidates=[f"{text}-{n.upper()}" for n in numbers if ONE_NUMBER.fullmatch(n.upper())])
            found.append(occ)
            used.add(i)
            continue
        line = by_line[(w[5], w[6])]
        pos = line.index(i)
        nxt = words[line[pos + 1]] if pos + 1 < len(line) else None
        if (nxt is not None and nxt[7] and line[pos + 1] not in used and ONE_NUMBER.fullmatch(_core(nxt[4]).upper())
                and 0 <= nxt[0] - w[2] <= PAIR_GAP * _height(w) and abs(nxt[1] - w[1]) < 0.5 * _height(w)):
            found.append({"tag": f"{text}-{_core(nxt[4]).upper()}", "printed": f"{text} {_core(nxt[4])}",
                          "box": _union([w, nxt]), "form": "letters then number", "letters": text, "area": False,
                          "word": i})
            used.update((i, line[pos + 1]))
            continue
        if rules.instrument(text) and len(line) == 1 and text not in VALVE_STATES:
            found.append({"tag": None, "printed": w[4], "box": list(w[:4]), "form": "letters only", "letters": text,
                          "area": False, "word": i, "candidates": [],
                          "partial": f"instrument letters {text} with no number found under or after them"})
    return found


def sheet_from_words(words, page_size, *, sheet, revision, plant, unit="", rows=None, cols=None, frame=None,
                     origin="bottom-right", source=None, tag_patterns=None, equipment_prefixes=None,
                     letter_overrides=None):
    """Words of one page (as read_page_words returns them) -> a one-map-sheet-1 read with tags only.
    tag_patterns: extra regular expressions for a site's own one-word tag forms, tried after the built-in ones.
    equipment_prefixes, letter_overrides: the site file's keys of those names (letters -> class id), so sections
    follow the same Ontology one_map builds with."""
    ids = [(sheet, "sheet"), (revision, "revision"), (plant, "plant")] + ([(unit, "unit")] if unit else [])
    for value, what in ids:
        if not isinstance(value, str) or not value or value != value.strip() or "/" in value:
            raise InputError(f"{what} must be nonempty text without '/' or surrounding spaces (got {value!r})")
    if len(words) < MIN_WORDS:
        raise InputError(f"no usable text layer: the page has {len(words)} words (fewer than {MIN_WORDS}); the "
                         "drawing text is outlined or scanned and needs a drawing reader or OCR. Nothing is read "
                         "from this page.")
    grid = {"rows": sz.DEFAULT_ROWS if rows is None else rows, "cols": sz.DEFAULT_COLS if cols is None else cols,
            "frame": tuple(frame or sz.WHOLE_SHEET), "origin": origin}
    try:
        sz.zone_at(0, 0, **grid)
    except ValueError as exc:
        raise InputError(str(exc)) from None
    width, height = page_size

    def scaled(box):
        return [round(box[0] * 1000 / width, 1), round(box[1] * 1000 / height, 1),
                round(box[2] * 1000 / width, 1), round(box[3] * 1000 / height, 1)]

    rules = _Rules(equipment_prefixes, letter_overrides)
    patterns = []
    for text in tag_patterns or []:
        try:
            patterns.append(re.compile(text))
        except (re.error, TypeError) as exc:
            raise InputError(f"tag pattern {text!r} is not a regular expression ({exc})") from None
    occurrences = find_occurrences(words, rules, patterns)
    region = title_block(words, page_size)
    line_count, block_count = defaultdict(int), defaultdict(int)
    for w in words:
        line_count[(w[5], w[6])] += 1
        block_count[w[5]] += 1
    # the form of this sheet's own drawing number: from --sheet and from tags printed in the title block
    reference_forms = {_parts(sheet.upper())} - {None}
    for occ in occurrences:
        occ["in_title_block"] = _inside(occ["box"], region)
        if occ["in_title_block"] and occ["tag"] and occ["form"] == "one word" and _parts(occ["tag"]):
            reference_forms.add(_parts(occ["tag"]))
    for occ in occurrences:
        names = [occ["tag"]] if occ["tag"] else occ.get("candidates") or []
        occ["reference"] = bool(names) and occ["form"] == "one word" and all(
            _parts(n) in reference_forms for n in names)
    references = [o for o in occurrences if o["reference"] and not o["in_title_block"]]
    for occ in occurrences:
        w = words[occ["word"]]
        reasons = []
        if occ.get("partial"):
            reasons.append(occ["partial"])
        if occ["in_title_block"]:
            reasons.append("printed in the title block")
        elif occ["reference"]:
            reasons.append(f"has the form of this sheet's drawing number ({occ['letters']}): a drawing reference "
                           "such as an off-page connector label, not an item")
        else:
            near = [r for r in references
                    if _gap(occ["box"], r["box"]) <= NEAR_REFERENCE * _height(words[r["word"]][:4])]
            if near:
                reasons.append(f"printed next to the drawing reference {near[0]['printed']}: may be a connector "
                               "label naming an item on another sheet")
        if not occ["in_title_block"] and (line_count[(w[5], w[6])] >= RUNNING_LINE_WORDS
                                          or block_count[w[5]] >= RUNNING_BLOCK_WORDS):
            reasons.append("inside running text (a note or a description), where a tag is usually a reference")
        occ["reasons"] = reasons
        occ["zone"] = sz.zone_of_box(scaled(occ["box"]), **grid)
    occurrences.sort(key=lambda o: (round(o["box"][1], 1), round(o["box"][0], 1), o["printed"]))
    items = defaultdict(list)  # key -> clean occurrences, in reading order
    for occ in occurrences:
        if occ["tag"] and not occ["reasons"]:
            items[ptc.key(occ["tag"])].append(occ)
    sections = {"equipment": [], "instruments": []}
    unclear, repeated = [], []
    for key in sorted(items, key=lambda k: (items[k][0]["box"][1], items[k][0]["box"][0])):
        first = items[key][0]
        section, how, note = rules.section(first["letters"], first["area"], first["form"])
        if note:
            unclear.append(first["tag"])
        if len(items[key]) > 1:
            repeated.append(first["tag"])
        for n, occ in enumerate(items[key]):
            item = {"tag": first["tag"], "zone": occ["zone"], "box_0_1000": scaled(occ["box"]),
                    "printed_tag": occ["printed"], "tag_status": "as_extracted",
                    "how_found": f"text layer, {occ['form']}; {how}"}
            if note:
                item["review_note"] = note
            if n:
                item["review_note"] = (f"printed {len(items[key])} times on the sheet (first at zone "
                                       f"{first['zone']}); confirm both are real" + (f"; {note}" if note else ""))
            sections[section].append(item)
    mentions = []
    for occ in occurrences:
        if not occ["reasons"]:
            continue
        entry = {"text": occ["printed"], "tag": occ["tag"], "why": "; ".join(occ["reasons"]), "zone": occ["zone"],
                 "box_0_1000": scaled(occ["box"]), "how_found": f"text layer, {occ['form']}"}
        if occ.get("candidates"):
            entry["candidates"] = occ["candidates"]
        names = [occ["tag"]] if occ["tag"] else occ.get("candidates") or []
        also = sorted({items[ptc.key(n)][0]["zone"] for n in names if ptc.key(n) in items})
        if also:
            entry["also_an_item_at"] = also
        mentions.append(entry)
    sideways = sum(1 for w in words if not w[7])
    not_converted = [
        "connections: none. A text layer holds words, not pipes or signal lines, so `lines`, `signal_lines` and "
        "`offpage` are empty and no loop or piping is proposed from this sheet read",
        "placement: no instrument is placed `on` equipment or `on_line`; that needs the drawing's lines",
        "symbols: none are read, so `untagged` is empty; an item with no printed tag is not in this sheet read",
        f"possible mentions: {len(mentions)} tag-shaped text(s) are kept under `possible_mentions` with the reason, "
        "not as items; a person decides each one",
    ]
    if sideways:
        not_converted.append(f"{sideways} word(s) are not upright on the page as displayed: read for one-word tags "
                             "only, no bubble is joined from them")
    return {
        "schema": SHEET_SCHEMA,
        "note": "Read from the PDF's text layer by text_layer_sheet.py: tags only, NO connections. Every item is a "
                "draft (unverified); zones are computed from where the text is printed. Tag-shaped text that may be "
                "a reference rather than an item is under `possible_mentions`.",
        "source": dict({"kind": "pdf_text_layer"}, **(source or {}),
                       **{"sheet": sheet, "revision": revision, "plant": plant, "unit": unit}),
        "zone_grid": sz.grid_record(grid["rows"], grid["cols"], grid["frame"], origin),
        "equipment": sections["equipment"], "instruments": sections["instruments"],
        "lines": [], "signal_lines": [], "offpage": [], "untagged": [],
        "possible_mentions": mentions,
        "conversion": {"words_on_page": len(words), "equipment": len(sections["equipment"]),
                       "instruments": len(sections["instruments"]), "possible_mentions": len(mentions),
                       "duplicate_tags": sorted(repeated), "section_unclear": sorted(unclear),
                       "title_block_box_0_1000": scaled(region) if region else None,
                       "tag_patterns": [p.pattern for p in patterns],
                       "equipment_prefixes": dict(sorted(rules.onto.prefixes.items())),
                       "letter_overrides": dict(sorted(rules.onto.letter_overrides.items())),
                       "lines": 0, "signal_lines": 0, "offpage": 0, "untagged": 0,
                       "not_converted": not_converted}}


def text_layer_sheet(pdf_path, *, page, sheet, revision, plant, unit="", rows=None, cols=None, frame=None,
                     origin="bottom-right", tag_patterns=None, equipment_prefixes=None, letter_overrides=None):
    """One PDF page (1-based) with a text layer -> a one-map-sheet-1 read with tags only. Raises InputError when
    PyMuPDF is missing, the page does not exist or the page has no usable text layer."""
    path = Path(pdf_path)
    words, size = read_page_words(path, page)
    source = {"path": path.name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "page": page}
    return sheet_from_words(words, size, sheet=sheet, revision=revision, plant=plant, unit=unit, rows=rows,
                            cols=cols, frame=frame, origin=origin, source=source, tag_patterns=tag_patterns,
                            equipment_prefixes=equipment_prefixes, letter_overrides=letter_overrides)


def sheet_from_pdf(pdf_path, *, page, sheet, revision, plant, unit="", zones="8x12", zone_origin="bottom-right",
                   frame=None, tag_patterns=None, equipment_prefixes=None, letter_overrides=None):
    """text_layer_sheet with the zone grid given as text ("ROWSxCOLS") and the frame as a tuple or "x0,y0,x1,y1"."""
    try:
        rows, cols = sz.parse_grid(zones)
        if isinstance(frame, str):
            frame = sz.parse_frame(frame)
    except ValueError as exc:
        raise InputError(str(exc)) from None
    return text_layer_sheet(pdf_path, page=page, sheet=sheet, revision=revision, plant=plant, unit=unit, rows=rows,
                            cols=cols, frame=frame, origin=zone_origin, tag_patterns=tag_patterns,
                            equipment_prefixes=equipment_prefixes, letter_overrides=letter_overrides)


def _pairs(values, flag):
    """['PP=pump', ...] -> {'PP': 'pump'}; None when the flag was not given."""
    if not values:
        return None
    out = {}
    for text in values:
        letters, sep, cid = text.partition("=")
        if not sep or not letters.strip() or not cid.strip():
            raise InputError(f"{flag} takes LETTERS=CLASS, e.g. PP=pump (got {text!r})")
        out[letters.strip()] = cid.strip()
    return out


def _site_conventions(path):
    """(equipment_prefixes, letter_overrides) from a one-map site file; None for a key the file does not have."""
    try:
        site = json.loads(Path(path).read_bytes().decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise InputError(f"{path}: not JSON ({exc})") from None
    if not isinstance(site, dict):
        raise InputError(f"{path}: not a site file")
    return site.get("equipment_prefixes"), site.get("letter_overrides")


def summary_line(read):
    c, src = read["conversion"], read["source"]
    page = f" (page {src['page']})" if src.get("page") else ""
    return (f"sheet {src['sheet']}{page}: {c['words_on_page']} words; tags found: {c['equipment']} equipment, "
            f"{c['instruments']} instruments ({len(c['section_unclear'])} section unclear, "
            f"{len(c['duplicate_tags'])} printed more than once); {c['possible_mentions']} possible mentions; "
            "no connections (text layer only)")


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("pdf")
    ap.add_argument("--page", required=True, type=int, help="1-based PDF page number (the first page is 1)")
    ap.add_argument("--sheet", required=True, help="the sheet's id in the sheet index, e.g. its drawing number")
    ap.add_argument("--rev", required=True)
    ap.add_argument("--plant", required=True)
    ap.add_argument("--unit", default="")
    ap.add_argument("--zones", default="8x12", help="zone grid ROWSxCOLS (default 8x12; see scripts/sheet_zone.py)")
    ap.add_argument("--zone-frame", help="x0,y0,x1,y1 of the drawing frame in 0-1000 units (default whole page)")
    ap.add_argument("--zone-origin", default="bottom-right", choices=sz.ORIGINS,
                    help="where zone A-1 is: bottom-right (ASME style, default) or top-left (ISO style)")
    ap.add_argument("--tag-pattern", action="append", metavar="REGEX",
                    help="a site's own one-word tag form, tried after the built-in ones; repeatable")
    ap.add_argument("--equipment-prefix", action="append", metavar="LETTERS=CLASS",
                    help="site equipment letters and their class, e.g. PP=pump; repeatable. Given at all, they "
                         "replace the repo's default prefixes, as the site file's equipment_prefixes does")
    ap.add_argument("--letter-override", action="append", metavar="LETTERS=CLASS",
                    help="site tag letters and their class, e.g. BF=manual_valve; repeatable")
    ap.add_argument("--site", help="a one-map site file: its equipment_prefixes and letter_overrides are used "
                                   "(the flags above win)")
    ap.add_argument("--out", required=True, help="the sheet read to write (JSON)")
    a = ap.parse_args(argv)
    try:
        try:
            rows, cols = sz.parse_grid(a.zones)
            frame = sz.parse_frame(a.zone_frame) if a.zone_frame else None
        except ValueError as exc:
            raise InputError(str(exc)) from None
        prefixes, overrides = _site_conventions(a.site) if a.site else (None, None)
        prefixes = _pairs(a.equipment_prefix, "--equipment-prefix") or prefixes
        overrides = _pairs(a.letter_override, "--letter-override") or overrides
        read = text_layer_sheet(a.pdf, page=a.page, sheet=a.sheet, revision=a.rev, plant=a.plant, unit=a.unit,
                                rows=rows, cols=cols, frame=frame, origin=a.zone_origin,
                                tag_patterns=a.tag_pattern, equipment_prefixes=prefixes, letter_overrides=overrides)
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(json.dumps(read, indent=1, ensure_ascii=False) + "\n", encoding="utf-8",
                               newline="\n")
    except (InputError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(summary_line(read) + f" -> {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
