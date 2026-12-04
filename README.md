# Industrial Context Toolkit

[![tests](https://github.com/steve-vitale/industrial-context-toolkit/actions/workflows/tests.yml/badge.svg)](https://github.com/steve-vitale/industrial-context-toolkit/actions/workflows/tests.yml)

**Turn your P&IDs, equipment lists and work orders into one sourced map of your plant that people and agents can
check, question and keep current.**

## The end picture

More of your engineering team's work will be done with assistants that read your records. They need the
correct data, in a usable format, refreshed at the right interval, connected, with a system of record for
engineering context and change. That means records the assistant can reach, each fact tied to a tag, a named
owner for each record, checks that ride closeouts, and a governed record of changes and reasons.
[Read the end picture.](docs/END_PICTURE.md)

[![Six conditions for an engineering team ready for agents, and a path that starts with one unit](assets/end-picture.svg)](docs/END_PICTURE.md)

## Start without installing anything

- **Map where your records live.** Five minutes, offline: which assistant you're allowed, which systems hold your
  drawings, work orders and datasheets, and what that assistant can actually reach today. You get one first job that
  fits your setup. [Open the worksheet](examples/readiness-audit/worksheet.html) (download it and open it from disk).
- **See a records disagreement worked end to end.** A replaced valve whose work order, equipment list and
  datasheet no longer agree, traced to the owner of each record:
  [read the manager's brief](examples/manager-review/BRIEF.md), or download the
  [offline packet](examples/manager-review/manager-review.zip?raw=1) and open `index.html` in a browser.
- **See where your unit stands.** Rate one unit with the [readiness self-assessment](docs/READINESS_AUDIT.md) and
  read which tier of assistant work its records support today, then compare with the
  [worked sample](examples/readiness-audit/SAMPLE_REPORT.md) for a fictional dairy unit.
- **Ask your approved Copilot one question.** The [first-question guide](examples/first-pilot/README.md) has a
  prompt to copy and a way to check the answer against the records.


Questions about applying this at your plant? [Connect with me on LinkedIn](https://www.linkedin.com/in/steve-vitale/).

To run the tools on your own records, use the [Python quick start](#quick-start-with-python-see-it-in-one-minute-offline)
or [Claude Code](#use-it-on-your-own-drawings-with-claude-code), then pick a job from the
[job table](#start-wherever-you-are).

## Try one job: a P&ID to a reviewed draft model

Give it a P&ID as a PDF or image and you get back:

1. **A draft asset model:** equipment, instruments, valves, off-page connectors and the links between them, each
   boxed on the drawing it came from, with connectors paired across the sheets of a set.
2. **A review queue and one-page report:** what was found, what to check first and what is still unknown.
3. **A portable graph and investigation questions:** for an agent, a query, or staging files for Ignition and PI.

Then connect the drawings with your maintenance exports, instrument index and documents. Disagreements between
records stay visible, each sent to the owner of that record.

[![A P&ID with every extracted item boxed, and the counts a reviewer starts from](assets/report-preview.png)](examples/own-drawing/deliverable/REPORT.html)

*A public sheet read by the toolkit: every extracted item boxed by type, with the counts a reviewer starts from.
[Open the full sample report.](examples/own-drawing/deliverable/REPORT.html)*

## Quick start with Python: see it in one minute, offline

No accounts, model calls or extra packages. You need [Python](https://www.python.org/downloads/) 3.10 or newer.

1. **Get the repository.** Click the green **Code** button above, then **Download ZIP**, and unzip it
   (or `git clone https://github.com/steve-vitale/industrial-context-toolkit`).
2. **Open a terminal in that folder** and run:

   ```sh
   python -S scripts/import_site_drawing.py --manifest examples/own-drawing/manifest.json --out my-bundle
   python -S scripts/deliverable_report.py my-bundle
   ```

3. **Open `my-bundle/REPORT.html`.** That's the report above, built on your machine from a committed drawing and
   a saved extraction.

## Use it on your own drawings with Claude Code

No programming is needed. You need [Claude Code](https://code.claude.com/docs/en/overview) (desktop app or
terminal) and Python 3.10 or newer.

1. **Download the repository** as above and unzip it.
2. **Open the folder in Claude Code.** In the desktop app, start a new Code session and choose the folder. The
   included [`pid-to-context-map` skill](.claude/skills/pid-to-context-map/SKILL.md) loads by itself.
3. **Put your P&ID in the folder** and ask, for example:

   > Turn `unit-40.pdf` into a context map. The P&IDs are pages 3 to 6.

4. **Claude sets things up and runs the steps.** It asks before sending your drawing to a hosted model and keeps
   your files in `work/`, which git ignores. Expect a few minutes per sheet.
5. **Check the result by asking questions you can verify on the drawing:**

   > What is connected to the heat exchanger? Which off-page connectors lead to the cooling water system?
   > What should I check first?

Using Codex, Copilot or another agent? Point it at this repository and ask it to read
[docs/AGENT_START_HERE.md](docs/AGENT_START_HERE.md) and help with one job using your records.

## How it works

**A model reads the drawing; tested scripts do everything else.** The model reads overlapping tiles of each sheet
with a frozen prompt. A code line tracer finds the connections. The scripts then build the asset model, review
queue, report, questions and graph the same way every time.

| Step | What happens |
|---|---|
| **Prepare** | Each page is rendered at a size the line tracer was tuned for. Scans can be cleaned on a separate copy; the original stays the source. |
| **Read** | Overlapping tiles go to the model with [the extraction prompt](extraction/prompt_v2.md). Symbols get a class, tag, box and confidence. |
| **Trace** | Code follows the drawn lines between symbols, locally, in seconds. |
| **Build** | The intake writes one draft model for the whole drawing set, with the drawn pipe segments and instrument connections, a review queue, drawing overlays and Ignition/PI staging, and the source of every item. |
| **Pair** | Off-page connectors are matched across sheets by drawing number and title, so a line that leaves one sheet continues on the next. Each pair records the rule that matched it. |
| **Check** | For CAD-exported PDFs, every tag printed in the PDF's own text is compared with what was extracted: tags the reader missed and possible misreads. Outlined or scanned pages are marked as needing OCR. |
| **Question** | The question engine and graph export turn the model into investigation questions and a portable graph. |

**The reader is measured and replaceable.** Every reader is scored on the same public drawings beside
deliberately wrong answers on the [reader leaderboard](benchmarks/LEADERBOARD.md). A reader that can't beat
those wrong answers hasn't shown anything. Trained models and commercial digitizers may read lines better; plug one
in through [PLUG_IN_A_READER.md](docs/PLUG_IN_A_READER.md) and the same review, source and export tools use its
output.

## What you get

| File | What it is |
|---|---|
| `REPORT.html` | Every sheet with its extracted items boxed, counts, cross-sheet pairs, review status and next steps |
| `review_queue.csv` | One row per item for a reviewer to confirm, correct or reject |
| `review.html` (optional) | `python -S scripts/review_page.py my-bundle`: the same review as an offline page, one item at a time with a crop of the drawing and 1/2/3 keys; it downloads the filled `review_queue.csv` for `apply_review.py`. Nothing leaves the computer |
| `plant_model.json` | The draft model: assets, represented connections and the source of each |
| `svg/sheet_0.svg` | The extracted links drawn over the sheet |
| `ignition/tags.json`, `pi/` | Draft Ignition tags and PI AF staging, with placeholder values until mapped |
| `tag_check.md` | Tags printed in the PDF that the reader missed, and extracted tags the PDF doesn't contain |
| `screen.md`, `graph.json` | Investigation questions with their evidence, and a portable graph for agents and queries |

## Limits

- **Everything is a draft.** It must be reviewed by a qualified engineer before use in design, operations,
  management of change or safety studies such as HAZOP or LOPA.
- **Accuracy depends on the drawing.** The public benchmark numbers don't transfer automatically to your drafting
  style. Faded scans need much more review, and the tag check needs a PDF text layer (scans need OCR). Measure a reader on your own sheets with the
  [vendor-evaluation kit](examples/vendor-evaluation/README.md).
- **Tested on public and fictional inputs only.** The tools are prototypes. No plant acceptance, timed review or
  live signal mapping is established. Site accuracy, installed signal identity, native platform acceptance and
  operational benefit need evidence from your environment. [Results and limits](docs/RESULTS.md) has the details.
- **Your company systems stay in charge** of approvals, assignments and continuing ownership. When shared
  context needs managed upkeep, carry it into a maintained company tool
  ([foundation roadmap](docs/ENGINEERING_FOUNDATION.md)).

## Everything in the toolbox

### More ways in

- **Maintenance or engineering manager?** [Start with the decision you need to make](docs/MANAGERS_START_HERE.md),
  or read the no-install [manager review packet](examples/manager-review/README.md).
- **No P&ID?** [Reconcile equipment and work-order exports](docs/MAINTENANCE_INTAKE.md) or
  [investigate recurring work on assets](docs/MAINTENANCE_HISTORY.md).
- **Receiving consultant drawings?** Check [P&ID markups and returned revisions](docs/DRAWING_HANDOFF.md) and
  [editable CAD returns](docs/CAD_QUALIFICATION.md).
- **Already using Copilot with SharePoint?** Keep using it for document questions;
  [MCP is optional](docs/INTERNAL_CONNECTIVITY.md#if-copilot-already-reads-sharepoint-why-add-mcp).
- **Want to see it all together?** The [offline map explorer](examples/map-explorer/README.md) puts items,
  sourced questions, relationships, disagreements and revision comparison on one page.
- **Drafting lists, datasheets or narratives from records you already have?** The
  [component-draft prototype](examples/map-component-cycle/README.md) reuses ordinary exports, keeps edits and
  source revisions, and shows disagreements and missing context on an offline review page. Its full path is still
  being qualified.
- **Every job the toolkit supports** is in the table [below](#start-wherever-you-are).

## Tools, tutorials and case studies

[Repository structure and canonical references](docs/REPOSITORY_GUIDE.md) ·
[Reproduce a current workflow](docs/REPRODUCE_A_WORKFLOW.md) ·
[Complete feature evidence](docs/FEATURES.md) · [Script roles](docs/SCRIPTS.md)

| Choose a destination | What you get |
|---|---|
| **Tools — use your inputs** | Draft models/drawings, review and revision tools, graph/context, recorded-data analysis, platform staging and bounded read-only MCP. [Choose a job below](#start-wherever-you-are); the [format map](docs/WORKFLOWS.md) states the file contracts. |
| **Tutorials — learn, then substitute your records** | [P&ID to review bundle](examples/own-drawing/README.md), [description to draft drawing/model](examples/from-description/README.md), or [DEXPI to model](examples/from-dexpi-xml/README.md). |
| **Case studies and evaluation — inspect the evidence** | [TE/OPEN100 screens, recorded replay and 3D orientation examples](docs/DELIVERABLES.md), [results and limits](docs/RESULTS.md), and [task/model benchmarks](benchmarks/README.md). The assembled demos retain their case-specific inputs and limits. |

## Start wherever you are

These tools accept your own records in their documented formats. Choose the work product you need first.

**Working on a plant problem?** Start with [maintenance records that disagree](docs/MAINTENANCE_START.md)
or [missing or outdated engineering drawings](docs/DRAWING_RECOVERY.md). The
[replacement walkthrough](examples/maintenance-handoff/README.md) follows one fictional valve through the
work order, equipment register, datasheet, field evidence and next revision.

| Your engineering job | Starting material and guide | Work product |
|---|---|---|
| Reconcile maintenance records | [Equipment and replacement work-order exports](docs/MAINTENANCE_INTAKE.md) | Original-row disagreements, identity/coverage questions, proposed owner actions and a retained next-revision comparison. |
| Investigate recurring work on assets | [Asset/work-order exports, optional material and labor records](docs/MAINTENANCE_HISTORY.md) | Offline brief, scoped asset chronology, recurring-work candidates, signed booked hours where justified, original-row evidence and retained revisions. |
| Build your plant's first draft asset model | [P&ID image](examples/own-drawing/README.md) or [DEXPI XML](examples/from-dexpi-xml/README.md) | Sourced assets and represented connections, review material, graph and platform-staging routes. |
| Build from process knowledge | [Written description](examples/from-description/README.md) | An authored, source-linked model and layout, checked locally and rendered as draft P&ID sheets and exports. |
| Check whether a consultant incorporated P&ID markups | [Original, markups sent out and returned revision](docs/PID_MARKUP_REVIEW.md) | A check for each requested change, other observed changes, source locations and a correction/clarification queue. Readings are supplied by an engineer or approved assistant. |
| Prepare a receiving brief across supplied drawing returns | [One receiving job](docs/DRAWING_HANDOFF.md#run-one-receiving-job) | One command runs the existing markup and/or supported DXF checks, retaining all findings, source-linked actions and a portable job. Owners and the receiving decision remain pending. |
| Review a returned editable CAD drawing | [Profiled DXF pair and optional edit plan](examples/cad-handoff/receiving-review/README.md) | Readable attribute/field/layout comparison, exact drawings and a complete unresolved strict queue. Qualify the receiving editor separately. |
| Propose equipment-data edits without resaving geometry | [DXF equipment-data exchange](examples/cad-handoff/data-review/README.md) | A local form or agent proposal and a source-preserving value-span candidate. The original drawing stays intact; native full-save qualification remains separate. |
| Check exact endpoints and cross-sheet routes | [Port checks](docs/PID_CONNECTIONS.md) · [graph-path review](docs/PID_GRAPH_QUESTIONS.md) | Wrong-input/missing connection checks, source-qualified paths, unresolved continuations and affected-answer revisions from supplied readings/graphs. |
| Prepare fields from photos and scanned documents | [Nameplate exercise](examples/photo-to-record/README.md) · [document text](docs/DOCUMENT_TEXT.md) | Text/field candidates with source locations, unreadable values and review needs. OCR does not establish installed asset identity. |
| Review and enrich the model | [Sourced statements](docs/STATEMENT_REVIEW.md) · [model correction and mapping](docs/REVIEW_LOOP.md) | Checkable claims, supported local corrections and supplied signal mappings. |
| Investigate controls or performance | [Loop list audit](examples/loop-audit/README.md) · [question engine](docs/OPPORTUNITY_SCREEN.md) | Explicit discrepancies, investigation questions and evidence requests tied to represented assets. |
| Analyze or replay recorded process data | [Historian CSV](examples/historian-csv/README.md) · [batch analysis](examples/batch-analysis/README.md) · [analytics guide](docs/PROCESS_ANALYTICS.md) | Normal bands, phase calculations, selected record joins and a read-only OPC UA replay route for local tests. |
| Estimate a measured change | [Impact calculation](examples/impact-estimate/README.md) | First-draft energy, cost and CO2e calculations with measurements, assumptions and constants visible. |
| Keep and exchange engineering context | [Context register](docs/CONTEXT_REGISTER.md) · [read-only MCP](examples/internal-mcp/README.md) · [owned team packets](examples/team-context/README.md) | Source dependencies, retained answers and selected snapshots to hand to the next team or company system. |
| Connect plant records and documents site-wide | [One map](docs/ONE_MAP.md) · [document text extraction](docs/DOCUMENT_TEXT.md) · [a read P&ID on the map](examples/drawing-to-map/README.md) · [a local page for it](docs/WORKBENCH.md) | One graph of P&IDs, equipment and instrument records, datasheets and documents; conflicts written to owner-specific review queues. |
| Keep the map current through plant routines | [Running the map](docs/RUNNING_THE_MAP.md) · [an MOC on the map](examples/one-map/README.md#the-pasteurizer-through-an-moc-pid-revision-moc-open-and-close-work-order-walkdown) | P&ID revision change reports, MOC-open affected records by owner and the closeout check, work order closeout, walkdown rulings, HACCP/PHA/criticality change flags. |
| Prepare platform files and supplied point mappings | [Generation/export contracts](docs/WORKFLOWS.md) · [review and mapping](examples/review-and-mapping/README.md) · [PI mapping](docs/PI_MAPPING.md) | Draft Ignition tag files, PI AF staging and explicit mapping records. Review signal identities and verify acceptance in the receiving system. |
| Evaluate or improve a method | [Drawing comparison](examples/vendor-evaluation/README.md) · [task/model benchmarks](benchmarks/README.md) · [review a frozen model](benchmarks/source-support/artifact-values/README.md) | Compare saved answers against reviewed source/key cases, with missing answers, mistakes and evidence limits visible. |
| Retain team knowledge | [Onboarding contributions](docs/ENGINEERING_ONBOARDING.md) | Source-qualified notes and subsequent revisions. |

**Prefer a first result without installation?** Use the [first-question guide](examples/first-pilot/README.md)
by hand or with company-approved Copilot. For a team assignment, the [organization starting guide](docs/ORGANIZATION_START.md)
separates ready-to-run steps, source preparation and continuing ownership. [Dependencies](docs/DEPENDENCIES.md) vary by route.

## Build and maintain a context map

The map represents site, plant, unit, system and equipment, including what's piped to, measures and controls what,
with each team's records tied to those identities. Supply a reading of each P&ID sheet through
`one_map.py sheet-from-prediction`, then compare it with the maintenance equipment export, instrument index and
loop list. Matches get spot checks; missing or disagreeing items enter review, with safety items always included.
Where no records exist, the supplied P&ID reading can start their unverified drafts. Datasheets supply ratings;
the P&ID supplies represented tags, connectivity and the control scheme.

Conflicts are retained in **owner-specific review queues** for people to distribute and resolve. The tools do
not send notifications or authenticate assignments. For a P&ID revision, supply the revised sheet reading and
rerun the build; unchanged sheet fragments are reused when their inputs and parsing code still match. The
[context register](docs/CONTEXT_REGISTER.md) retains answer dependencies; explicitly refresh it to reopen
answers affected by revised sources. These steps require explicit local runs; the tools do not monitor sources.

See [one map](docs/ONE_MAP.md#the-path), the [two-plant example](examples/one-map/README.md) where Plant 2 has
no records yet, and [one public P&ID sheet read end to end](examples/drawing-to-map/README.md).

**Input scope today:** equipment/instrument records and datasheets use structured CSV contracts. Supported
registers also cover work orders, PM plans, spares, calibration, critical control points and isolation records;
documents can cover or mention tags. The [one-map contract](docs/ONE_MAP.md) specifies the bounded checks.
These checks produce review needs, not operating authorization or an accepted safety assessment.

## What connects today: the hub and spokes

The intended hub is **shared engineering context that agents can query and use
to draft its component pieces**. Overlapping records can scaffold the next list,
datasheet, narrative or drawing from facts already present. Each output needs
its own minimum context; gaps remain visible in a rough draft or outline.
Generated documents retain their original evidence lineage, so copying a fact
around the wheel cannot create independent confirmation. The
[foundation design](docs/ENGINEERING_FOUNDATION.md#one-engineering-model-many-draft-components)
defines this direction and the current implementation gap. Today's graph is
primarily an export/query surface; a general map-to-generator-model path is not
implemented. The working routes today are:

1. **Build the draft.** An image route uses a supplied or approved-assistant extraction; a description route
   uses an engineer/assistant-authored model and layout; supported DEXPI XML is read directly. Each produces
   a documented model form. The [workflow map](docs/WORKFLOWS.md) shows which outputs that form supports.
2. **Review and enrich it.** Check source identities, asset relationships and missing items, make supported
   corrections, and add the independent process/controls evidence the investigation needs. Detailed drawing
   geometry and engineering interpretation remain authored work.
3. **Connect the useful parts.** Generate graph/context snapshots, draft Ignition/PI files and investigation
   material. Supply reviewed point identities and verify selected connections in an approved lab or receiving
   system. The [connectivity guide](docs/INTERNAL_CONNECTIVITY.md) covers permitted Copilot, local and IT/OT paths.
4. **Maintain the evidence and decisions.** Retain source versions, refresh affected answers explicitly and keep
   review history. Company systems own accepted records, permissions, releases and continuing responsibility.

The reusable generators build from the model you supply. The TE gateway builder and recorded replay assemble
one particular case study; use its architecture as a reference while following the tool guides for your plant's
model, mappings and target environment. The [feature reference](docs/FEATURES.md) lists individual tool evidence.

**Bring a better reader.** Today's drawing reader drafts; trained models and commercial digitizers may read
drawings better ([prior art](docs/PRIOR_ART.md)). The surrounding review, provenance and export tools can use
another reader's output in the documented format. Use the [reader integration guide](docs/PLUG_IN_A_READER.md),
[vendor-evaluation kit](examples/vendor-evaluation/README.md) and [reader leaderboard](benchmarks/LEADERBOARD.md)
to compare results on matched sheets. [Contributing a public drawing with a verified key](docs/CONTRIBUTE_A_PID.md)
helps evaluate every reader on more sources. The [demo series](docs/DEMO_SERIES.md) shows how selected tools and examples connect.

Need public records to try first? The [public-data guide](examples/public-data/README.md) adds pinned maintenance
text, nameplates, energy readings, experimental batches, flowsheets and technical documents, with commands,
actual parser results and the remaining adapter/key requirements. The [linked maintenance cohort](examples/public-data/round-4/README.md)
adds public assets, dated work orders, parts movements and labor from one municipal system, with relationship
checks and interpretation limits. The [latest additions](examples/public-data/round-5/README.md) include
industrial batch logs, packaging alarms and NIST CAD/STEP references, with source rights and repeatable fetches.
Acquisition is separate from evaluation.

## Start with one question

The [first-question guide](examples/first-pilot/README.md) owns the no-install path and copyable brief.
Keep the result and the reasons behind it together; a saved note does not maintain itself when sources change.

Leaders and mentors can use the [onboarding guide](docs/ENGINEERING_ONBOARDING.md) to scope the assignment.
The [knowledge-only exercise](examples/engineering-onboarding/README.md) includes a worked evidence note and
a starter for your permitted records. The optional [contribution and revision tutorial](examples/engineering-onboarding/contribution-loop/README.md)
shows how to capture your selected text records and authored findings, preserve a combined answer's dependencies,
and reopen it when either source changes. It includes a fermentation-record example; practical team benefit remains unmeasured.

<details>
<summary>Tutorial: follow a pump from description to evidence request</summary>

[Follow one pump through the actual files](examples/from-description/assisted/PUMP_WALKTHROUGH.md):
description → authored model → draft drawing → investigation question → evidence request.
Then use the [own-description steps](examples/from-description/README.md#use-your-own-description-with-an-approved-assistant)
to substitute your source and authored response. The supplied pump is illustrative; it teaches the file contracts
and review process rather than establishing accuracy on your plant.

![Illustrative pump and tank draft produced by the description workflow](examples/from-description/assisted/result/pid/D1.png)

</details>

## From a first assignment to shared engineering context

[![Engineering foundations: what each layer unlocks and the managed-product handoff](assets/engineering-foundation.svg)](docs/ENGINEERING_FOUNDATION.md)

The [foundation roadmap](docs/ENGINEERING_FOUNDATION.md) explains the intended end goal, optional RAG/MCP roles,
and the handoff when shared context needs a sustainably operated company product. No single product must own
every layer or replace the existing engineering and operations systems.

Keep the selected records and the reasons behind changes together as more people rely on them. The
[source-revision tutorial](examples/pump-revision/README.md) and [owned-team tutorial](examples/team-context/README.md)
show how supplied evidence reopens affected answers while preserving history and independent context.
Use the [lifecycle guide](docs/CONTEXT_LIFECYCLE.md) to plan the handoff into your company's maintained home.
For a small team, a whole site or a global network of 50–100 plants, use the
[scaling guide](docs/SCALING_ENGINEERING_CONTEXT.md): failure modes, upgrade signals, robustness checks and when
to evaluate a managed context/governance service alongside existing company systems.

## Status

- **Use it:** [Documentation map](docs/README.md) · [Plan work at your plant](docs/AT_YOUR_PLANT.md)
- **Connect it:** [Approved clients and IT/OT paths](docs/INTERNAL_CONNECTIVITY.md)
- **Assess it:** [Results and limits](docs/RESULTS.md) · [Current implementation status](docs/STATUS.md)
- **Improve it:** [Contribute cases, model runs and tested changes](CONTRIBUTING.md)

Code is MIT; drawing-derived assets have their own terms in [NOTICE.md](NOTICE.md).
AI coding agents wrote most of the implementation; the [journal](docs/JOURNAL.md) records authorship and mistakes.

<details>
<summary>Links retained for earlier research references</summary>

### Results (validation split used for selection, and how it was used)

Moved to [results and interpretation](docs/RESULTS.md#results-validation-split-used-for-selection-and-how-it-was-used).

### From a first packet to company context

See [from a first assignment to shared engineering context](#from-a-first-assignment-to-shared-engineering-context).

### Drawings only, process knowledge only, or both

See [supported workflows](docs/WORKFLOWS.md) and the [TE/OPEN100 demo comparison](docs/DELIVERABLES.md).

### Tutorial: reproduce it

Use the [research reproduction guide](docs/REPLICATE_AT_YOUR_PLANT.md).

### What's a tool and what's a record

Use the [documentation map](docs/README.md#reference-and-research-records) and [script reference](docs/SCRIPTS.md).

</details>
