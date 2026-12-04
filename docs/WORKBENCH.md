# Workbench: one local page over one project folder

[One map](ONE_MAP.md) · [Running the map](RUNNING_THE_MAP.md) · [Supported workflows](WORKFLOWS.md) · [Implementation status](STATUS.md)

`scripts/workbench.py` serves a small web page from your own machine (`127.0.0.1` only) over one project
folder. It adds no new method. Each screen calls a tool that already exists here: `one_map.build` for the map,
its conflicts and its review queue, `one_map.py ask` and the [offline map explorer](../examples/map-explorer/README.md)
for questions, and plain file writers for the exports. The page exists so that a person who does not use a
command line can add documents, settle what the records disagree about and take the result away as a
spreadsheet.

It is a prototype. The author has driven it in a browser on two projects. Nobody else has used it, and no
reviewer has been timed with it. [What it does not do](#what-it-does-not-do) lists the limits.

## Start

Python 3.10 or later, standard library only. PyMuPDF is optional
([requirements-render.txt](../requirements-render.txt)); without it the page cannot read tags from a PDF page
or show a crop of the drawing, and it says so.

```sh
python scripts/workbench.py JOB --new "Site name"
```

`JOB` is the project folder. `--new` creates it with an empty site file; leave `--new` out to open a folder
that already holds a project. The command prints the address (`http://127.0.0.1:8765/` by default) and opens it
in the default browser. Open the printed address yourself if no browser appears. Stop the server with Ctrl+C.

| Option | Meaning |
|---|---|
| `--new "Site name"` | create an empty project in the folder first; refused when the folder already holds one |
| `--port N` | the port to serve on (default 8765) |
| `--extension file.py` | load an [extension](#extensions); repeatable |
| `--no-browser` | print the address and do not open a browser |

Enter your name or role at the top right of the page before the first decision. Every ruling and review row
records it. It is typed text, not a login.

## The four steps

The page follows the job in order, one step per screen.

### 1. Add

Drop files on the page, say what each one is and fill in the fields that kind needs (an id, a revision, the
plant and unit). The original bytes are kept under `inbox/`. A working copy goes where `one_map.py` reads it
and the site file is updated.

| Kind | Files | Where it goes |
|---|---|---|
| P&ID sheet read | `one-map-sheet-1` JSON | `sheets/`, and a row in `drawing_register.csv` |
| P&ID drawing | PDF | kept in `inbox/` as "not read yet" until a page is read |
| Maintenance equipment export, instrument index, datasheet table, loop list | CSV, or the first sheet of an `.xlsx` | `lists/` as CSV, and the matching key of `site.json` |
| Other register | CSV or `.xlsx`, with the register picked from [the context map's templates](../schemas/context-map/templates) | `records/` as CSV, and `records` in `site.json` |
| Other document | any file `extract_text.py` reads ([document text](DOCUMENT_TEXT.md)) | `docs/`, and an entry in `documents.json` |

**Reading a PDF page.** For a P&ID drawing, give the page number and choose "Read tags". The page is read
through [`text_layer_sheet.py`](#a-sheet-read-from-a-pdf-text-layer): tags only, no connections. This is the
only drawing reader wired into the page. A reading from a drawing reader that also traces lines is made on the
command line (`one_map.py sheet-from-prediction`, [ONE_MAP.md](ONE_MAP.md#converting-a-readers-prediction-step-1))
and added as a sheet read.

**Build.** After a file is added or a page is read, the map is rebuilt with `one_map.build`. The page shows the
number of items on the map and the red, amber and green counts, or the build error as `one_map.py` words it.

### 2. Review

One list for every record type, in the order of [one map's review queue](ONE_MAP.md#review-queue):

- **red**: a conflict between two records;
- **amber**: something to check: a review item, a possible mention on a drawing, tag-like text in a document
  that is not on the map;
- **green**: a match, shown so that a sample can be spot-checked.

Open a row to see what each record says, with its document, revision and locator, where the item is on the
drawing (with a crop of the page when the sheet was read from a PDF here and PyMuPDF is installed) and the
recorded values. Then choose, give a reason and save. A reason is always required. Ticking "I checked this in
the field" requires evidence: a photo, which is stored under `evidence/`, or a typed description.

- A ruling on a **conflict** is appended to `rulings.csv` in the
  [ruling template](../schemas/context-map/templates/ruling.csv) that `one_map.py build --decisions` already
  reads, and the map is rebuilt with it. If the build refuses the ruling, the row is taken out again and the
  error is shown.
- A check of **any other row** (confirm, correct or defer) is appended to `review_log.csv`. It changes nothing
  on the map. The row is shown as reviewed while its wording stays the same; when the reason for the row
  changes, it is open again.
- **Time.** How long each item was open is appended to `timing.csv`, for decisions and for skips. The page
  shows it as review minutes per 100 items decided. It is a record of time the page was open on an item, not a
  measured review effort: no reviewer has been timed, and a page left open counts (capped at one hour per item).

**Each question is asked once.** Before the list is shown, `Project.fewer_rows` joins rows that are the same
question. None of the three joins decides anything:

1. a tag that a list holds, that no sheet shows as an item and that a sheet prints as a possible mention is one
   row: the conflict row says where the tag is printed, and the separate mention row is dropped;
2. two conflicts whose tags differ only by a dash or a space (`EP602` on the drawing, `EP-602` on the list)
   point at each other, so that they can be settled together;
3. tag-like text in a document that is not on the map is one row per document, listing each string and how
   often it appears, not one row per string.

### 3. Ask

Look up a tag or a name, pick one of the question kinds `one_map.py ask` supports and read the answer with its
sources, or "can't answer from this map". "Open the explorer" writes the
[offline map explorer](../examples/map-explorer/README.md) for the current build under `out/explorer/`.

The screen also prints the read-only command an assistant or agent on the same machine can run against the
built map:

```sh
python scripts/one_map.py ask --map JOB/out/graph.json --question-kind KIND --item TAG --json
```

That command and the explorer are the two routes offered. There is no MCP endpoint for this map:
`serve_snapshot.py` reads `twin-graph-1` files, and this map is `twin-graph-2`.

### 4. Export

"Write the files" writes into `exports/`:

- one CSV each for the equipment list, the instrument list, the review list (with what was decided), the
  rulings and the review log;
- `workbook.xlsx`, the same tables as sheets of one workbook ([`xlsx_write.py`](#a-plain-excel-workbook));
- `map.json`, the built graph, and `map.jsonld`, its JSON-LD view (`one_map.py jsonld`).

It then lists what it did not write. Platform staging files are not produced from this map: `generate.py`
takes a process model, not a one-map graph, and no adapter exists. The page says "not available" and writes
nothing for them.

## Bulk decisions, removing documents, undo, activity log and sign-off

**Deciding many rows at once.** Tick rows in the review list (or "Select all shown", or press X on the open
row) and a bar offers one decision for all of them: correct as shown, needs correcting or defer for checks;
not a real conflict or defer for conflicts. Checks and conflicts cannot be mixed in one selection, and rows
that need their own answer are decided one at a time. The server takes the whole selection or none of it and
rebuilds the map once. A plain "correct as shown" needs no reason; every other decision does.

**Undo and withdraw.** Each save shows Undo for a few seconds. A decision already on file can be withdrawn
from its row. Either way the row is removed from `rulings.csv` or `review_log.csv`, the withdrawal is
written to the activity file with who and why, and the map is rebuilt in full so the item returns to the list.

**Correcting or removing a document.** Tick documents on the Add screen to change their revision, plant or
unit, or to remove them. Removing moves the original to `removed/`, takes the document out of the site file
and rebuilds; nothing is deleted. The button asks a second time in place.

**Activity.** `activity.csv` is append-only: time, person, action, target, detail. Additions, decisions,
withdrawals, removals, corrections and sign-offs each add a row. The Export screen lists the newest rows and
the export carries all of them as a sheet.

**Sign-off.** A sign-off records the person, the time, a statement, the checked and open counts, and the
sha256 of `rulings.csv`, `review_log.csv`, `out/graph.json` and `site.json` in `signoff.json`. Open conflicts
do not block it; the count is recorded. If any of those files changes later, the sign-off is shown as
changed since, with the files named. It is a record of who reviewed what, not an electronic signature under
any regulation.

**Keys on the Review screen.** Arrows move, 1 to 9 choose, Ctrl+Enter saves, X ticks the row.

## What is stored where

The project folder is the whole job. Copy it to another machine, open it there with `workbench.py`, and it is
the same job with the same decisions.

| In the project folder | What it is |
|---|---|
| `site.json` | the `one-map-site-1` site file: plants, units, record owners and where each list is |
| `drawing_register.csv` | the sheet index: `sheet,rev,plant,unit,owner,path,status` |
| `workbench.json` | what was added through the page: name, kind, sha256, size, time and the fields typed |
| `documents.json` | the document manifest (`context-sources-1`), once a document has been added |
| `sheets/` | sheet reads (`one-map-sheet-1` JSON), one per sheet |
| `lists/` | the maintenance equipment export, instrument index, datasheets and loop lists, as CSV |
| `records/` | other registers, as CSV |
| `docs/` | other documents, as added |
| `inbox/` | the original bytes of every added file, named by the first 16 hex digits of its sha256 and its name; the full sha256 is in `workbench.json` |
| `evidence/` | photos attached to a field check, named by sha256 prefix |
| `rulings.csv` | rulings on conflicts, in the ruling template |
| `review_log.csv` | checks of any other row: `item,kind,tier,decision,note,by,on,evidence,why_sha` |
| `timing.csv` | `item,tier,kind,opened_at,seconds,by,action` |
| `out/` | what `one_map.build` wrote: `graph.json`, `queues/`, the reports, and `explorer/` |
| `exports/` | the files written by the Export step |

`out/` and `exports/` are derived and can be written again. The other entries are the record of the job.

## What never leaves the machine

- The server listens on `127.0.0.1` only and refuses a request whose `Host` is not `127.0.0.1` or
  `localhost`. A change (upload, build, ruling, export) is accepted only with the header the page itself sends.
- The page loads nothing from the network: its HTML, style and script are served by `workbench.py`, with a
  content security policy that allows only its own origin.
- No screen sends a document, a drawing or a decision anywhere. The only drawing reader wired in reads the
  PDF's own text layer on this machine. A hosted-model drawing reader is not reachable from the page; it stays a
  command-line route that a person chooses to run.
- Text read from documents is put on the page as text, never as markup. A stored HTML or SVG file opened from
  the project is served sandboxed.

This is one person's local tool. There are no logins, the name on a decision is typed text, and the standard
library server is not meant to be put on a network.

## Extensions

`--extension file.py` loads a Python file that defines `register(workbench)`. `workbench` is the `Project`
object; an extension adds to it with six calls. Signatures as in `scripts/workbench.py`:

| Call | What the callback receives and returns |
|---|---|
| `add_doc_kind(key, label, handler, ext=(), needs=())` | A new kind in the Add step. `ext` is the accepted file endings, `needs` the fields that must be filled (`id`, `rev`, `plant`, `unit`, `register`, ...). `handler(project, name, data, fields, entry)` runs after the original is stored under `inbox/`; the dict it returns is merged into the file's entry in `workbench.json`. |
| `add_queue_source(fn)` | `fn(project)` returns a list of extra review rows. Each row has the queue's keys (`rank`, `tier`, `owner`, `plant`, `unit`, `item`, `kind`, `why`, `safety`, `spot_check`) and may carry the extra keys below. |
| `on_rule(kind_prefix, fn)` | `fn(project, row, body)` is called for a decision on any row whose `kind` starts with `kind_prefix`, in place of the built-in ruling or log row. `body` is what the page sent (`item`, `by`, `reason`, `decision`, `value`, `evidence`, ...). Its return value goes back to the page. The time the item was open is still written to `timing.csv`. |
| `add_export_sheet(fn)` | `fn(project)` returns a list of `(name, columns, rows)`; `rows` are dicts. Each becomes a CSV and a sheet of the workbook. |
| `add_route(method, path, fn)` | `fn(project, query, data)` answers `method` on the exact `path`; `query` is the query string as a dict, `data` the request body as bytes. The return value is sent as JSON. The same local-only and header checks apply. |
| `add_tab(tab_id, title, html, script="")` | One extra tab after Export. `html` becomes the body of `<section id="tab-TAB_ID">`; `script` is appended to the page's script and can use the page's `WB` object (`api`, `el`, `$`, `qs`, `reload`, `who`, `state`, `refreshQueue`, `show`) and the `wb-tab` event. |

Extra row keys the Review screen renders:

| Key | Shown as |
|---|---|
| `note` | a highlighted note under the question |
| `image` | a picture; the value is a path inside the project folder |
| `fields` | a "What was read" table: a list of `{"field", "value", "note"}` |
| `options` | the choices offered, replacing the built-in ones: a list of `{"value", "label"}`. The chosen `value` is sent as `decision`. |
| `value_hint` | with `options`, one more choice that opens a text box; it is sent as `decision: "value"` with the typed `value` |
| `detail` | the item panel: `{"tag", "name", "appearances": [{"sheet", "revision", "zone", "box"}], "attributes": [{"name", "value", "document", "locator"}]}` |

A row that offers its own `options` needs an `on_rule` handler for its kind: the built-in log accepts only
confirm, correct and defer.

A minimal extension, as exercised by `scripts/test_workbench.py`:

```python
def register(w):
    w.add_tab("x", "Extra", "<p>hi</p>")
    w.add_queue_source(lambda p: [{"rank": "", "tier": "amber", "owner": "Me", "plant": "", "unit": "",
                                   "item": "EXT/1", "kind": "ext: thing", "why": "look",
                                   "safety": "", "spot_check": ""}])
    w.on_rule("ext:", lambda p, row, body: {"handled": body["decision"]})
    w.add_export_sheet(lambda p: [("Extra", ["a"], [{"a": 1}])])
    w.add_route("GET", "/api/x", lambda p, q, data: {"x": 1})
```

An extension is ordinary Python run with your own permissions. Load only a file you have read.

## The small tools the page calls

Each of these also runs on its own from the command line. Its docstring is the full contract.

### A sheet read from a PDF text layer

```sh
python scripts/text_layer_sheet.py set.pdf --page 48 --sheet 660-PI-200 --rev 0 --plant WTP --unit 660 \
    --site my-site/site.json --out my-site/sheets/660-PI-200.json
```

A P&ID exported from CAD usually keeps its text. `text_layer_sheet.py` reads the words and their positions
from one page (PyMuPDF) and writes a `one-map-sheet-1` sheet read that `one_map.py build` places like any
other: the tags it can stand behind, each with its sheet zone and box. **It produces no connections.** A text
layer holds words, not pipes or signal lines, so the line, signal-line and off-page sections are written empty
and the output says so.

A site's own conventions decide what counts as a tag and which section it lands in: `tag_patterns`
(`--tag-pattern REGEX`) for one-word tag forms, and the site file's `equipment_prefixes` and
`letter_overrides` (`--site`, or `--equipment-prefix` / `--letter-override`), the same keys `one_map.py`
classifies with. Text it will not call an item (a tag inside a note or the title block, a drawing reference, a
paired tag such as `LE/LT-101`) is kept under `possible_mentions` with the reason, and the workbench lists each
one for a person.

What has been looked at, all by the author on 2026-12-04, as development observations with no held-out result:

- Tests: 16 in `scripts/test_text_layer_sheet.py`; 10 of them build a PDF with PyMuPDF and are skipped without
  it.
- The Haile water-treatment permit set (a registered public source, `haile-water-treatment`), development pages
  48-52 only: per page 151-211 words, 3-4 equipment and 6-10 instrument tags, and 8-14 possible mentions.
  Compared by the author with the raw page text, no missed tag and no false tag was seen. Held-out pages 53-60
  were not opened, so there is no transfer result.
- One P&ID sheet of a further public record set that is not registered in this repository's corpus: 6 equipment
  tags, 49 tags in the instrument section and 21 possible mentions.
- **Known weakness, not fixed.** The "inside running text" rule marks a valve label that sits under a
  size-and-type line (for example a check-valve tag under "4 inch swing check") as a possible mention although
  the valve is drawn there. A person has to settle those rows.

No answer key was used, so these are counts and one person's comparison, not an accuracy figure.

### A plain Excel workbook

```sh
python scripts/xlsx_write.py --out book.xlsx --sheet Tags=tags.csv --sheet "Review queue"=queue.csv
```

`xlsx_write.py` writes an `.xlsx` workbook with the standard library only: one bold, frozen header row per
sheet and column widths set from the text. No formulas, colours or merged cells. A string is always written as
text (a tag `0012` stays `0012`), a cell is a number only when the Python value is one, and the same input
gives the same bytes. 8 tests in `scripts/test_xlsx_write.py`, one of which reads the workbook back through
`extract_text.py`. It has not been opened in every spreadsheet program.

### A consistency check on a stream table

```sh
python scripts/flow_balance.py streams.csv --out out/flow-balance
```

`flow_balance.py` is not wired into the page. It takes a stream table a person has already copied from the
documents (`stream,from,to,flow,units[,source,locator]`) and reports each node, and the whole system, where
the total in differs from the total out by more than a tolerance (2 % by default). **It is a consistency check,
not an engineering calculation**: it computes no flow, converts no unit and assumes no density. An imbalance
may be a typing slip, a missing stream, two documents at different revisions, or a real accumulation or
reaction the table was never meant to balance. Rows it cannot check (a flow that is not a number, mixed units,
a repeated stream id) are reported with the reason. 10 tests in `scripts/test_flow_balance.py` on small
authored tables; it has not been run on a plant's documents.

## What it does not do

- **One drawing reader in the page.** Only the text-layer route is wired in, and it reads tags, not
  connections. The hosted-model drawing reader stays a command-line route.
- **No platform export from this map.** `generate.py` takes a process model, not a one-map graph. The Export
  step says "not available" rather than writing anything.
- **No MCP endpoint.** `serve_snapshot.py` still reads `twin-graph-1` only. The page offers the
  `one_map.py ask` command and the explorer.
- **Single user, no logins.** The name on a ruling is typed. Authenticated decisions, access control and
  shared use belong in a maintained company tool or a governed service.
- **Not used by anyone else.** No person other than the author has used the page.
- **No timed review.** Review minutes are recorded, but no reviewer has been timed, so the figure the page
  shows says nothing yet about review effort.
- **No automated browser test.** `scripts/test_workbench.py` runs 8 tests against the page's API over a real
  socket on the fictional pasteurizer example. The page itself was driven in a browser by the author on two
  projects; no browser test is committed.
- **Development observations only.** On the unregistered public record set above, with that plant's own
  printed tag list (59 rows) and two documents, the first build's review list had 233 rows. Asking each
  question once (`fewer_rows`) and filing the list's instruments in the instrument index gave 90 rows on the
  same inputs. This is one project, built and run by the same author, with nothing held out. It does not show
  that the 90 rows are the right ones or how long they take to review.
- The limits of [one map](ONE_MAP.md#limits) apply unchanged: the page shows what `one_map.build` produced.
