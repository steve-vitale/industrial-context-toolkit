"""Write a plain .xlsx workbook with the standard library only (zipfile + XML text).

    python scripts/xlsx_write.py --out book.xlsx --sheet Tags=tags.csv --sheet "Review queue"=queue.csv

For handing a table to someone who works in a spreadsheet. Each sheet has one bold header row, frozen so it stays in
view, and column widths set from the text. Nothing else: no formulas, no colours, no merged cells.

Rules a caller can rely on:

- A cell is a NUMBER only when the Python value is an int or a float. A string is always written as text, whatever
  it looks like: the tags "0012" and "1E5" stay "0012" and "1E5". Nothing is guessed from a string.
- None and "" leave the cell empty. True/False are written as spreadsheet booleans. A float that is not a finite
  number (nan, inf) is written as its text.
- Characters that XML 1.0 does not allow (most control characters) are removed from text; a carriage return becomes a
  line feed. Text that looks like a spreadsheet escape ("_x000D_") is kept as typed.
- Sheet names follow the spreadsheet rules: at most 31 characters, none of [ ] : * ? / \\, no apostrophe at either
  end, not empty, unique without regard to case. A name that breaks a rule is changed, never refused (a "/" becomes
  "_", a repeated name gets " (2)").
- The same input gives the same bytes on every run (fixed file times inside the zip), so a written workbook can be
  compared or hashed.

From the command line every CSV value is text, because a CSV does not say which values are numbers. The CSV's first
row is the header row. Import `write_workbook` to write real numbers.

    write_workbook(path, sheets)   sheets = [(sheet_name, header_list, rows), ...]; rows are lists of
                                   str / int / float / None. Returns the sheet names as written.
    workbook_bytes(sheets)         the same workbook as bytes.
"""
import argparse
import csv
import io
import math
import re
import sys
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

MAX_ROWS, MAX_COLS, MAX_CELL_CHARS, MAX_NAME = 1_048_576, 16_384, 32_767, 31
MIN_WIDTH, MAX_WIDTH = 8, 60
ZIP_TIME = (1980, 1, 1, 0, 0, 0)  # the same time in every file, so the bytes do not depend on the clock
ILLEGAL_XML = re.compile("[^\x09\x0a\x0d\x20-퟿-�\U00010000-\U0010ffff]")
ESCAPE_LOOKALIKE = re.compile(r"_x([0-9A-Fa-f]{4})_")
BAD_NAME_CHARS = re.compile(r"[\[\]:*?/\\]")
NS_MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
NS_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
NS_PKG_REL = "http://schemas.openxmlformats.org/package/2006/relationships"
XML_HEAD = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
STYLES = (XML_HEAD + f'<styleSheet xmlns="{NS_MAIN}">'
          '<fonts count="2"><font><sz val="11"/><name val="Calibri"/></font>'
          '<font><b/><sz val="11"/><name val="Calibri"/></font></fonts>'
          '<fills count="2"><fill><patternFill patternType="none"/></fill>'
          '<fill><patternFill patternType="gray125"/></fill></fills>'
          '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
          '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
          '<cellXfs count="2"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
          '<xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/></cellXfs>'
          '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>'
          '</styleSheet>')


class InputError(Exception):
    pass


def clean_text(value):
    """Text as it is stored in a cell: characters XML 1.0 forbids removed, carriage returns turned into line feeds."""
    text = str(value).replace("\r\n", "\n").replace("\r", "\n")
    return ILLEGAL_XML.sub("", text)


def sheet_names(names):
    """Names changed to follow the spreadsheet rules, in the same order; see the module docstring."""
    out, used = [], set()
    for raw in names:
        name = BAD_NAME_CHARS.sub("_", clean_text("" if raw is None else raw).replace("\n", " ").replace("\t", " "))
        name = name.strip().strip("'").strip() or "Sheet"
        if name.lower() == "history":  # a reserved name
            name += "_"
        name = name[:MAX_NAME].rstrip() or "Sheet"
        pick, n = name, 1
        while pick.lower() in used:
            n += 1
            tail = f" ({n})"
            pick = name[:MAX_NAME - len(tail)].rstrip() + tail
        used.add(pick.lower())
        out.append(pick)
    return out


def column_letters(index):
    """0 -> A, 25 -> Z, 26 -> AA."""
    letters = ""
    index += 1
    while index:
        index, rem = divmod(index - 1, 26)
        letters = chr(65 + rem) + letters
    return letters


def _shown(value):
    """The text a value takes up on screen, for column widths."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    return str(value)


def _number(value):
    """The XML text of a number, or None when the value is not written as a number."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if isinstance(value, float):
        return repr(value) if math.isfinite(value) else None
    return str(value) if abs(value) < 10 ** 15 else None  # larger whole numbers lose digits in a spreadsheet


def _sheet_xml(header, rows, strings, where):
    lines, widths = [], []

    def cell(col, row_number, value, style):
        if value is None or (isinstance(value, str) and value == ""):
            return ""
        shown = _shown(value)
        longest = max(len(part) for part in shown.split("\n"))
        while len(widths) <= col:
            widths.append(0)
        widths[col] = max(widths[col], longest)
        ref = f'{column_letters(col)}{row_number}'
        s = f' s="{style}"' if style else ""
        if isinstance(value, bool):
            return f'<c r="{ref}"{s} t="b"><v>{int(value)}</v></c>'
        number = _number(value)
        if number is not None:
            return f'<c r="{ref}"{s}><v>{number}</v></c>'
        if not isinstance(value, (str, int, float)):
            raise InputError(f"{where} row {row_number}: a cell must be text, a number or empty "
                             f"(got {type(value).__name__})")
        text = clean_text(value)
        if len(text) > MAX_CELL_CHARS:
            raise InputError(f"{where} row {row_number}: a cell holds {len(text)} characters; a spreadsheet cell "
                             f"takes at most {MAX_CELL_CHARS}")
        if text == "":
            return ""
        index = strings.setdefault(text, len(strings))
        return f'<c r="{ref}"{s} t="s"><v>{index}</v></c>'

    table = [(list(header), 1)] + [(row, 0) for row in rows]
    if len(table) > MAX_ROWS:
        raise InputError(f"{where}: {len(table)} rows; a sheet takes at most {MAX_ROWS}")
    for number, (row, style) in enumerate(table, 1):
        if isinstance(row, (str, bytes)) or not hasattr(row, "__iter__"):
            raise InputError(f"{where} row {number}: a row must be a list of cells")
        row = list(row)
        if len(row) > MAX_COLS:
            raise InputError(f"{where} row {number}: {len(row)} columns; a sheet takes at most {MAX_COLS}")
        cells = "".join(cell(col, number, value, style) for col, value in enumerate(row))
        lines.append(f'<row r="{number}">{cells}</row>')
    cols = "".join(f'<col min="{i + 1}" max="{i + 1}" width="{min(MAX_WIDTH, max(MIN_WIDTH, w + 2))}" '
                   'customWidth="1"/>' for i, w in enumerate(widths))
    return (XML_HEAD + f'<worksheet xmlns="{NS_MAIN}">'
            '<sheetViews><sheetView workbookViewId="0">'
            '<pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/>'
            '<selection pane="bottomLeft" activeCell="A2" sqref="A2"/></sheetView></sheetViews>'
            '<sheetFormatPr defaultRowHeight="15"/>'
            + (f"<cols>{cols}</cols>" if cols else "")
            + "<sheetData>" + "".join(lines) + "</sheetData></worksheet>")


def _string_item(text):
    body = escape(ESCAPE_LOOKALIKE.sub(r"_x005F_x\1_", text))
    keep = ' xml:space="preserve"' if text != text.strip() or "\n" in text or "  " in text else ""
    return f"<si><t{keep}>{body}</t></si>"


def workbook_bytes(sheets):
    """The workbook as bytes. sheets: a list of (sheet_name, header_list, rows)."""
    sheets = list(sheets)
    if not sheets:
        raise InputError("a workbook needs at least one sheet")
    for entry in sheets:
        if not isinstance(entry, (list, tuple)) or len(entry) != 3:
            raise InputError("each sheet is (sheet_name, header_list, rows)")
    names = sheet_names([entry[0] for entry in sheets])
    strings = {}
    sheet_parts = [_sheet_xml(header, rows, strings, f"sheet '{name}'")
                   for name, (_, header, rows) in zip(names, sheets)]
    count = len(sheets)
    content_types = (
        XML_HEAD + '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        + "".join(f'<Override PartName="/xl/worksheets/sheet{i}.xml" '
                  'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
                  for i in range(1, count + 1))
        + '<Override PartName="/xl/styles.xml" '
          'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
          '<Override PartName="/xl/sharedStrings.xml" '
          'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml"/>'
          '</Types>')
    root_rels = (XML_HEAD + f'<Relationships xmlns="{NS_PKG_REL}">'
                 f'<Relationship Id="rId1" Type="{NS_REL}/officeDocument" Target="xl/workbook.xml"/>'
                 '</Relationships>')
    workbook = (XML_HEAD + f'<workbook xmlns="{NS_MAIN}" xmlns:r="{NS_REL}">'
                '<bookViews><workbookView/></bookViews><sheets>'
                + "".join(f'<sheet name="{escape(name, {chr(34): "&quot;"})}" sheetId="{i}" r:id="rId{i}"/>'
                          for i, name in enumerate(names, 1))
                + '</sheets></workbook>')
    book_rels = (XML_HEAD + f'<Relationships xmlns="{NS_PKG_REL}">'
                 + "".join(f'<Relationship Id="rId{i}" Type="{NS_REL}/worksheet" '
                           f'Target="worksheets/sheet{i}.xml"/>' for i in range(1, count + 1))
                 + f'<Relationship Id="rId{count + 1}" Type="{NS_REL}/styles" Target="styles.xml"/>'
                   f'<Relationship Id="rId{count + 2}" Type="{NS_REL}/sharedStrings" Target="sharedStrings.xml"/>'
                   '</Relationships>')
    uses = sum(part.count(' t="s"') for part in sheet_parts)
    shared = (XML_HEAD + f'<sst xmlns="{NS_MAIN}" count="{uses}" uniqueCount="{len(strings)}">'
              + "".join(_string_item(text) for text in strings) + "</sst>")
    parts = [("[Content_Types].xml", content_types), ("_rels/.rels", root_rels), ("xl/workbook.xml", workbook),
             ("xl/_rels/workbook.xml.rels", book_rels), ("xl/styles.xml", STYLES), ("xl/sharedStrings.xml", shared)]
    parts += [(f"xl/worksheets/sheet{i}.xml", xml) for i, xml in enumerate(sheet_parts, 1)]
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, text in parts:
            info = zipfile.ZipInfo(name, ZIP_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 0
            info.external_attr = 0
            zf.writestr(info, text.encode("utf-8"))
    return buffer.getvalue()


def write_workbook(path, sheets):
    """Write the workbook to path and return the sheet names as written (after the naming rules)."""
    sheets = list(sheets)
    data = workbook_bytes(sheets)
    Path(path).write_bytes(data)
    return sheet_names([entry[0] for entry in sheets])


def sheet_from_csv(name, csv_path):
    """(name, header, rows) from a CSV file: the first row is the header; every value stays text."""
    try:
        text = Path(csv_path).read_bytes().decode("utf-8-sig")
    except UnicodeDecodeError:
        raise InputError(f"{csv_path}: not UTF-8 text") from None
    try:
        table = list(csv.reader(io.StringIO(text, newline="")))
    except csv.Error as exc:
        raise InputError(f"{csv_path}: not a readable CSV ({exc})") from None
    if not table:
        raise InputError(f"{csv_path}: the CSV is empty (it needs a header row)")
    return name, table[0], table[1:]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", required=True, help="the .xlsx file to write")
    ap.add_argument("--sheet", action="append", required=True, metavar="NAME=FILE.csv",
                    help="one sheet from one CSV file (first row = header, every value kept as text); repeatable")
    a = ap.parse_args(argv)
    try:
        sheets = []
        for spec in a.sheet:
            name, sep, csv_path = spec.partition("=")
            if not sep or not name.strip() or not csv_path:
                raise InputError(f"--sheet takes NAME=FILE.csv (got {spec!r})")
            sheets.append(sheet_from_csv(name, csv_path))
        names = write_workbook(a.out, sheets)
    except (InputError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(f"wrote {a.out}: " + ", ".join(f"{name} ({len(rows)} rows)" for name, (_, _, rows) in zip(names, sheets)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
