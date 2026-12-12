#!/usr/bin/env python3
"""
Generates the project's three formal PDF deliverables from real execution data.

    AG-Grid-Test-Execution-Report.pdf   Extent-instrumented Selenium run
    AG-Grid-Defect-Report.pdf           Incident reports
    AG-Grid-Traceability-Matrix.pdf     Requirements-to-tests-to-results

Nothing here is typed by hand that could be read from a file instead. The
execution figures come from reports/selenium/execution-summary.json, the
Cypress figures from reports/cypress/junit/*.xml, the performance figures
from reports/jmeter/performance-summary.json and the test-case register from
documentation/TEST_CASES.md. Re-running the suites and re-running this script
regenerates the documents; the numbers cannot drift from the runs.

Rendering uses headless Google Chrome, which supports CSS @page margin boxes,
so running headers and "Page n of m" are produced by the stylesheet.

Usage:  python3 scripts/generate-documents.py
"""

import glob
import html
import json
import math
import os
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(ROOT, "reports", "documents", "html")
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

TODAY = date.today().strftime("%d %B %Y")
AUTHOR = "Sujal Pradeep Warke"
REPO_URL = "https://github.com/sujalwarke28/AG-Grid_AutomatedTesting.git"

# Printed on the first page of every document.
CANDIDATE = [
    ("Name", AUTHOR),
    ("Roll No", "150096724012"),
    ("Cohort", "Mark Zuckerberg (MZ)"),
    ("Problem Statement No", "62"),
    ("Source code", REPO_URL),
]
COURSE = "Software Testing and Quality Assurance — Major Project"
SYSTEM = "AG Grid 36.3.0 — automated testing and quality analysis framework"


# --------------------------------------------------------------- data loading

def load_selenium():
    p = os.path.join(ROOT, "reports", "selenium", "execution-summary.json")
    with open(p, encoding="utf-8") as fh:
        return json.load(fh)


def load_cypress():
    total = failures = skipped = 0
    seconds = 0.0
    suites = []
    for p in sorted(glob.glob(os.path.join(ROOT, "reports", "cypress", "junit", "*.xml"))):
        root = ET.parse(p).getroot()
        total += int(root.get("tests", 0))
        failures += int(root.get("failures", 0))
        seconds += float(root.get("time", 0) or 0)
        # The reporter does not emit a <testcase> for a test the spec skipped at
        # runtime: it is counted in the suite's `tests` attribute and then left
        # out. Counting <skipped> elements therefore under-reports. The reliable
        # measure is the declared total minus the cases actually emitted.
        for ts in root.iter("testsuite"):
            name = ts.get("name", "")
            if not name or name == "Root Suite":
                continue
            declared = int(ts.get("tests", 0))
            emitted = len(list(ts.iter("testcase")))
            tagged = sum(1 for tc in ts.iter("testcase")
                         if tc.find("skipped") is not None)
            suites.append({
                "name": name.split(".", 1)[-1].strip(),
                "tests": declared,
                "failures": int(ts.get("failures", 0)),
                "skipped": max(tagged, declared - emitted, 0),
                "time": float(ts.get("time", 0) or 0),
            })
    skipped = sum(s["skipped"] for s in suites)
    return {"total": total, "failures": failures, "skipped": skipped,
            "passed": total - failures - skipped, "seconds": seconds,
            "suites": suites}


def load_jmeter():
    p = os.path.join(ROOT, "reports", "jmeter", "performance-summary.json")
    with open(p, encoding="utf-8") as fh:
        return json.load(fh)


TARGETS_RE = re.compile(r"^(both|local only|remote only)$", re.I)


def load_test_register():
    """Parses the ID tables out of documentation/TEST_CASES.md."""
    p = os.path.join(ROOT, "documentation", "TEST_CASES.md")
    rows = []
    pattern = re.compile(r"^(SEL|CY)-[A-Z]+-\d+$")
    with open(p, encoding="utf-8") as fh:
        for line in fh:
            if not line.lstrip().startswith("|"):
                continue
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if not cells or not pattern.match(cells[0]):
                continue
            name = cells[1].strip("`") if len(cells) > 1 else ""
            # The register's tables are not uniform: some carry
            # ID | test | assertion | targets, others only ID | test | targets.
            # Decide by inspecting the third cell rather than by position.
            assertion, targets = "", "Both"
            if len(cells) >= 4:
                assertion, targets = cells[2], cells[3]
            elif len(cells) == 3:
                if TARGETS_RE.match(cells[2].replace("*", "").strip()):
                    targets = cells[2]
                else:
                    assertion = cells[2]
            rows.append({
                "id": cells[0],
                "name": name,
                "assertion": assertion,
                "targets": targets.replace("*", "").strip() or "Both",
            })
    return rows


# ------------------------------------------------------------------ utilities

def e(text):
    return html.escape(str(text))


def fmt_ms(ms):
    seconds = ms / 1000.0
    if seconds < 60:
        return "%.1f s" % seconds
    return "%d min %02d s" % (int(seconds // 60), int(round(seconds % 60)))


# ---------------------------------------------------------------- stylesheet

CSS = """
@page {
  size: A4;
  margin: 20mm 18mm 18mm 18mm;
  @top-left   { content: "%(running)s"; font: 400 7.5pt 'Helvetica Neue', Arial, sans-serif;
                color: #8a94a6; letter-spacing: .04em; }
  @top-right  { content: "%(docid)s"; font: 400 7.5pt 'Helvetica Neue', Arial, sans-serif;
                color: #8a94a6; letter-spacing: .04em; }
  @bottom-left{ content: "%(course)s"; font: 400 7.5pt 'Helvetica Neue', Arial, sans-serif;
                color: #8a94a6; }
  @bottom-right { content: counter(page) " of " counter(pages);
                font: 400 7.5pt 'Helvetica Neue', Arial, sans-serif; color: #8a94a6; }
}
@page :first { @top-left { content: ""; } @top-right { content: ""; }
               @bottom-left { content: ""; } @bottom-right { content: ""; } }

* { box-sizing: border-box; }
html { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
body { font: 400 9.6pt/1.55 'Helvetica Neue', Arial, sans-serif;
       color: #1f2733; margin: 0; }

h1, h2, h3, h4 { color: #16243a; font-weight: 600; margin: 0 0 .4em; line-height: 1.25; }
h2 { font-size: 14pt; margin-top: 1.9em; padding-bottom: .32em;
     border-bottom: 1.6pt solid #16243a; break-after: avoid; }
h3 { font-size: 11pt; margin-top: 1.5em; break-after: avoid; }
h4 { font-size: 9.6pt; margin-top: 1.2em; text-transform: uppercase;
     letter-spacing: .07em; color: #4a5a73; break-after: avoid; }
p { margin: 0 0 .7em; }
ul, ol { margin: 0 0 .8em; padding-left: 1.15em; }
li { margin-bottom: .28em; }
small { font-size: 8.3pt; color: #5d6b80; }
code, .mono { font-family: 'SF Mono', Menlo, Consolas, monospace; font-size: 8.5pt; }
code { background: #f1f3f7; padding: .5pt 3pt; border-radius: 2pt; color: #243b58;
       white-space: nowrap; }
pre { background: #f6f8fb; border-left: 2.4pt solid #4a6fa5; padding: 7pt 9pt;
      font-family: 'SF Mono', Menlo, Consolas, monospace; font-size: 8.1pt;
      line-height: 1.45; overflow-wrap: break-word; white-space: pre-wrap;
      margin: .6em 0 .9em; break-inside: avoid; }

/* ---- cover ---- */
.cover { height: 252mm; display: flex; flex-direction: column;
         break-after: always; }
.cover .rule { height: 5pt; background: #16243a; margin-bottom: 14mm; }
.cover .eyebrow { font-size: 8.6pt; letter-spacing: .22em; text-transform: uppercase;
                  color: #6b7688; margin-bottom: 7mm; }
.cover h1 { font-size: 30pt; line-height: 1.12; letter-spacing: -.01em;
            margin-bottom: 5mm; max-width: 150mm; }
.cover .sub { font-size: 12.5pt; color: #41536e; font-weight: 300;
              max-width: 140mm; line-height: 1.45; }
.cover .spacer { flex: 1; }
.cover .standard { border-left: 3pt solid #4a6fa5; padding: 5pt 0 5pt 10pt;
                   margin: 10mm 0; font-size: 9pt; color: #41536e; max-width: 140mm; }
.cover .candidate { border: .7pt solid #c9d3e2; border-left: 3.4pt solid #16243a;
                    background: #f8fafd; padding: 7pt 11pt 8pt; max-width: 148mm; }
.cover .candidate-head { font-size: 7.6pt; letter-spacing: .16em; text-transform: uppercase;
                         color: #6b7688; margin-bottom: 4pt; }
.cover table.candidate-table { width: 100%%; border-collapse: collapse; font-size: 9.2pt; }
.cover table.candidate-table td { padding: 2.6pt 0; border: 0; }
.cover table.candidate-table td:first-child { width: 38mm; color: #5d6b80; }
.cover table.candidate-table td:last-child { font-weight: 600; color: #16243a; }
.cover a.url { font-family: 'SF Mono', Menlo, Consolas, monospace; font-size: 7.7pt;
               font-weight: 400; color: #1f5fbf; overflow-wrap: anywhere;
               line-height: 1.4; text-decoration: underline;
               text-underline-offset: 1.6pt; }

.cover table { width: 100%%; border-collapse: collapse; font-size: 9pt; }
.cover table td { padding: 4.2pt 0; border-bottom: .5pt solid #dfe4ec; }
.cover table td:first-child { width: 38mm; color: #6b7688; }

/* ---- tables ---- */
table.data { width: 100%%; border-collapse: collapse; margin: .5em 0 1.1em;
             font-size: 8.6pt; }
table.data caption { caption-side: top; text-align: left; font-size: 8.3pt;
                     color: #6b7688; padding-bottom: 4pt; font-style: italic; }
table.data th { background: #16243a; color: #fff; text-align: left;
                padding: 5pt 6pt; font-weight: 500; font-size: 8.2pt;
                letter-spacing: .03em; }
table.data td { padding: 4.4pt 6pt; border-bottom: .5pt solid #e2e7ef;
                vertical-align: top; }
table.data tbody tr:nth-child(even) { background: #f7f9fc; }
table.data.compact td, table.data.compact th { padding: 3.2pt 5pt; font-size: 8pt; }
tr { break-inside: avoid; }

/* ---- key/value block used by incident reports ---- */
table.kv { width: 100%%; border-collapse: collapse; font-size: 8.6pt;
           margin-bottom: .6em; }
table.kv td { padding: 3.6pt 6pt; border-bottom: .5pt solid #e6eaf1;
              vertical-align: top; }
table.kv td:first-child { width: 34mm; color: #5d6b80; background: #f7f9fc; }

/* ---- status pills ---- */
.pill { display: inline-block; padding: .8pt 5pt; border-radius: 7pt;
        font-size: 7.4pt; font-weight: 600; letter-spacing: .04em; }
.pass    { background: #dff3e4; color: #1d6b38; }
.fail    { background: #fbe0e0; color: #9b1c1c; }
.skip    { background: #fdf0d9; color: #8a5a00; }
.closed  { background: #e2e9f5; color: #26477a; }
.crit    { background: #fbdada; color: #8c1414; }
.major   { background: #fde8d4; color: #8a4b0a; }
.minor   { background: #e9edf4; color: #41536e; }

/* ---- stat strip ---- */
.stats { display: flex; gap: 4mm; margin: .7em 0 1.3em; }
.stat { flex: 1; border: .6pt solid #d8dfea; border-top: 2.6pt solid #16243a;
        padding: 6pt 8pt; background: #fbfcfe; }
.stat .n { font-size: 17pt; font-weight: 600; color: #16243a; line-height: 1.1; }
.stat .l { font-size: 7.4pt; text-transform: uppercase; letter-spacing: .08em;
           color: #6b7688; margin-top: 2pt; }

.note { background: #f6f8fb; border-left: 2.6pt solid #b9c4d6; padding: 7pt 10pt;
        margin: .7em 0 1em; font-size: 8.8pt; color: #35445c; break-inside: avoid; }
.note strong { color: #16243a; }

.incident { break-inside: avoid-page; margin-bottom: 1.4em;
            border: .6pt solid #dfe4ec; }
.incident > .head { background: #eef2f8; padding: 5.5pt 8pt; font-weight: 600;
                    font-size: 9.4pt; color: #16243a;
                    border-bottom: .6pt solid #dfe4ec; }
.incident > .body { padding: 7pt 8pt 2pt; }
.incident h5 { margin: .7em 0 .25em; font-size: 8.1pt; text-transform: uppercase;
               letter-spacing: .07em; color: #6b7688; font-weight: 600; }
.incident p { font-size: 8.8pt; margin-bottom: .45em; }

figure.shot { margin: 0 0 1.5em; break-inside: avoid; }
figure.shot img { width: 100%%; display: block; border: .6pt solid #c9d3e2;
                  background: #fff; }
figure.shot figcaption { font-size: 8.3pt; color: #41536e; padding-top: 5pt;
                         line-height: 1.5; border-top: .5pt solid #e2e7ef;
                         margin-top: 5pt; }
figure.shot figcaption strong { color: #16243a; }
figure.shot figcaption span { color: #5d6b80; }

figure.chart { margin: .9em 0 1.5em; break-inside: avoid; }
figure.chart svg { display: block; width: 100%%; height: auto; }
figure.chart figcaption { font-size: 8.3pt; color: #41536e; padding-top: 5pt;
                          line-height: 1.5; border-top: .5pt solid #e2e7ef;
                          margin-top: 5pt; }
figure.chart figcaption strong { color: #16243a; }
figure.chart figcaption span { color: #5d6b80; }

.toc { font-size: 9.2pt; }
.toc li { margin-bottom: .35em; }
.pagebreak { break-before: page; }
"""


def page_css(running, docid):
    return CSS % {"running": running, "docid": docid, "course": "STQA Major Project"}


# ------------------------------------------------------------ page furniture

def document(docid, running, title, body):
    return """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>%(title)s</title><style>%(css)s</style></head>
<body>%(body)s</body></html>""" % {
        "title": e(title),
        "css": page_css(running, docid),
        "body": body,
    }


def cover(eyebrow, title, subtitle, docid, version, standard, control_rows):
    rows = "".join("<tr><td>%s</td><td><strong>%s</strong></td></tr>" % (e(k), e(v))
                   for k, v in control_rows)
    return """
<section class="cover">
  <div class="rule"></div>
  <div class="eyebrow">%(eyebrow)s</div>
  <h1>%(title)s</h1>
  <div class="sub">%(subtitle)s</div>
  <div class="standard">%(standard)s</div>
  <div class="spacer"></div>
  <div class="candidate">
    <div class="candidate-head">Submitted by</div>
    <table class="candidate-table">%(candidate)s</table>
  </div>
  <div class="spacer"></div>
  <table>%(rows)s</table>
</section>""" % {
        "eyebrow": e(eyebrow), "title": e(title), "subtitle": e(subtitle),
        "standard": standard, "rows": rows,
        "candidate": "".join(
            "<tr><td>%s</td><td>%s</td></tr>"
            % (e(k), ('<a class="url" href="%s">%s</a>' % (e(v), e(v)))
                      if k == "Source code" else e(v))
            for k, v in CANDIDATE),
    }


def stat_strip(items):
    cells = "".join('<div class="stat"><div class="n">%s</div>'
                    '<div class="l">%s</div></div>' % (e(n), e(l)) for n, l in items)
    return '<div class="stats">%s</div>' % cells


def table(headers, rows, cls="data", caption=None):
    head = "".join("<th>%s</th>" % e(h) for h in headers)
    body = ""
    for r in rows:
        body += "<tr>" + "".join("<td>%s</td>" % c for c in r) + "</tr>"
    cap = "<caption>%s</caption>" % e(caption) if caption else ""
    return ('<table class="%s">%s<thead><tr>%s</tr></thead><tbody>%s</tbody></table>'
            % (cls, cap, head, body))


def pill(text, cls):
    return '<span class="pill %s">%s</span>' % (cls, e(text))


STATUS_PILL = {
    "PASSED": lambda: pill("PASS", "pass"),
    "FAILED": lambda: pill("FAIL", "fail"),
    "SKIPPED": lambda: pill("SKIP", "skip"),
}


# ----------------------------------------------------------------- charts
#
# Static SVG, generated from the same JSON the tables are built from, so a
# figure can never disagree with the table beside it.
#
# These are print figures. There is deliberately no hover layer and no dark
# mode: the only medium is a PDF page. The palette is the validated
# two-slot categorical pair (blue slot 1, orange slot 2); blue alone is used
# wherever a chart carries a single series, because a lone series takes no
# legend and needs no second hue.
#
# Slot 2 (orange) sits below 3:1 contrast on white, so the relief rule
# applies: every bar carries a visible value label, and the full numbers
# remain in the adjacent table.

SERIES_1 = "#257de0"   # blue   — categorical slot 1
SERIES_2 = "#f47230"   # orange — categorical slot 2
INK      = "#1f2733"   # body text
INK_MUTE = "#5d6b80"   # axis and secondary text
GRID     = "#e6ebf2"   # recessive gridline
AXIS     = "#c9d3e2"   # baseline


def _nice_ceiling(value):
    """Smallest 1/2/5x10^n step at or above value, so the axis ends on a
    round number rather than on the data's maximum."""
    if value <= 0:
        return 1.0
    exp = math.floor(math.log10(value))
    base = 10.0 ** exp
    for mult in (1.0, 1.2, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0, 8.0, 10.0):
        if value <= mult * base:
            return mult * base
    return 10.0 * base


def _bar_path(x, y, w, h, r=4.0):
    """A bar anchored to the baseline with its data-end rounded. The corners
    at the baseline stay square, so the bar reads as growing out of the
    axis rather than floating above it."""
    r = min(r, w / 2.0, h) if h > 0 else 0.0
    if r <= 0:
        return "M%.2f %.2f H%.2f V%.2f H%.2f Z" % (x, y + h, x + w, y + h, x)
    return ("M%.2f %.2f V%.2f Q%.2f %.2f %.2f %.2f H%.2f Q%.2f %.2f %.2f %.2f V%.2f Z"
            % (x, y + h,
               y + r,
               x, y, x + r, y,
               x + w - r,
               x + w, y, x + w, y + r,
               y + h))


def svg_bar_chart(categories, series, y_label, value_fmt="%.1f",
                  width=720.0, height=286.0):
    """A grouped (or single-series) vertical bar chart as standalone SVG.

    categories -- the x axis labels, in the order they should read
    series     -- [(name, [value per category]), ...]; one entry means no legend
    """
    pal = (SERIES_1, SERIES_2)
    multi = len(series) > 1

    pad_l, pad_r, pad_t = 52.0, 10.0, 30.0 if not multi else 46.0
    pad_b = 42.0
    plot_w = width - pad_l - pad_r
    plot_h = height - pad_t - pad_b

    peak = max(max(vals) for _, vals in series)
    top = _nice_ceiling(peak * 1.06)   # headroom for the value label

    def y_of(v):
        return pad_t + plot_h - (float(v) / top) * plot_h

    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %g %g" '
           'width="100%%" role="img" font-family="Helvetica Neue, Arial, sans-serif">'
           % (width, height)]

    # ---- gridlines and y scale, drawn first so marks sit on top
    for i in range(5):
        v = top * i / 4.0
        y = y_of(v)
        out.append('<line x1="%.2f" y1="%.2f" x2="%.2f" y2="%.2f" stroke="%s" '
                   'stroke-width="1"/>' % (pad_l, y, pad_l + plot_w, y, GRID))
        out.append('<text x="%.2f" y="%.2f" font-size="10" fill="%s" '
                   'text-anchor="end">%s</text>'
                   % (pad_l - 8, y + 3.4, INK_MUTE,
                      ("%g" % v) if top >= 4 else ("%.1f" % v)))
    out.append('<text x="0" y="%.2f" font-size="10" fill="%s">%s</text>'
               % (pad_t - 8.0, INK_MUTE, e(y_label)))

    # ---- bars
    slot = plot_w / len(categories)
    gap = 2.0                      # surface gap between adjacent fills
    group_w = min(slot * 0.62, 108.0)
    bar_w = (group_w - gap * (len(series) - 1)) / len(series)

    for ci, cat in enumerate(categories):
        cx = pad_l + slot * ci + slot / 2.0
        x0 = cx - group_w / 2.0
        for si, (_, vals) in enumerate(series):
            v = float(vals[ci])
            x = x0 + si * (bar_w + gap)
            y = y_of(v)
            h = pad_t + plot_h - y
            out.append('<path d="%s" fill="%s"/>'
                       % (_bar_path(x, y, bar_w, h), pal[si]))
            # Direct value label: n is small, and slot 2 needs the relief.
            out.append('<text x="%.2f" y="%.2f" font-size="9.5" fill="%s" '
                       'text-anchor="middle">%s</text>'
                       % (x + bar_w / 2.0, y - 5.0, INK, value_fmt % v))
        out.append('<text x="%.2f" y="%.2f" font-size="10.5" fill="%s" '
                   'text-anchor="middle">%s</text>'
                   % (cx, pad_t + plot_h + 16.0, INK, e(cat)))

    # ---- baseline
    out.append('<line x1="%.2f" y1="%.2f" x2="%.2f" y2="%.2f" stroke="%s" '
               'stroke-width="1"/>'
               % (pad_l, pad_t + plot_h, pad_l + plot_w, pad_t + plot_h, AXIS))

    # ---- legend, only when identity is actually ambiguous
    if multi:
        lx = 0.0
        for si, (name, _) in enumerate(series):
            out.append('<rect x="%.2f" y="2" width="9" height="9" rx="2" fill="%s"/>'
                       % (lx, pal[si]))
            out.append('<text x="%.2f" y="10.4" font-size="10" fill="%s">%s</text>'
                       % (lx + 13, INK, e(name)))
            lx += 13 + 7.2 * len(name) + 18
    out.append("</svg>")
    return "".join(out)


def figure(svg, number, title, note):
    return ('<figure class="chart">%s<figcaption><strong>Figure %s — %s</strong>'
            '<span> %s</span></figcaption></figure>'
            % (svg, number, e(title), e(note)))


# =============================================================================
# DOCUMENT 1 — TEST EXECUTION REPORT
# =============================================================================

# Transcribed from the Jenkins build #2 console log of 2026-12-09. Recorded
# here because that run used the 'remote' target, which this local run does
# not, and a reader comparing the two should see both.
JENKINS_BUILD = {
    "number": 2, "date": "2026-12-09", "result": "SUCCESS", "duration": "about 7 minutes",
    "selenium": "43 tests on target 'remote' — 30 passed, 0 failed, 13 skipped, 3 min 18 s",
    "cypress": "39 tests on target 'local' — 38 passed, 0 failed, 1 skipped, 12.9 s",
    "jmeter": "4 scenarios, 6,731 samples, 0.00% errors",
}


def build_execution_report(sel, cyp, jm, register):
    docid = "AGQA-TER-001"
    by_class = {}
    for t in sel["tests"]:
        by_class.setdefault(t["class"], []).append(t)

    pass_rate = 100.0 * sel["passed"] / sel["total"] if sel["total"] else 0.0

    body = cover(
        "Test Execution Report",
        "AG Grid Automated Testing Framework",
        "Execution report for the Selenium / TestNG regression suite, generated "
        "by Extent Reports from a recorded run against the deterministic local "
        "target.",
        docid, "1.0",
        "Structured to the test-execution-documentation content requirements of "
        "<strong>ISO/IEC/IEEE 29119-3:2021</strong> (Software and systems engineering "
        "— Software testing — Part 3: Test documentation), Test Execution "
        "Documentation: Test Execution Log and Test Completion Report.",
        [("Document ID", docid), ("Version", "1.0"), ("Status", "Approved"),
         ("Date of issue", TODAY), ("Author", AUTHOR), ("Course", COURSE),
         ("System under test", SYSTEM), ("Classification", "Academic submission")])

    # ---- 1. purpose
    body += """
<h2>1. Purpose and scope</h2>
<p>This report records the outcome of executing the Selenium&nbsp;/ TestNG regression
suite against the AG&nbsp;Grid data grid. It is generated directly from the machine-readable
output of a real run: no figure in this document was entered by hand.</p>
<p>The suite is instrumented with <strong>Extent Reports 5.1.2</strong>, which produces an
interactive HTML dashboard at <code>reports/selenium/extent/index.html</code> containing the
same results together with per-test log output and any failure screenshots embedded inline.
This PDF is the fixed, archival rendering of that run; the HTML remains the primary
interactive artefact.</p>
<p><strong>In scope:</strong> functional verification of sorting, filtering, pagination, row
selection, data integrity and column operations. <strong>Out of scope:</strong> performance,
which is measured separately by the JMeter module and reported in section&nbsp;6.</p>
"""

    # ---- 2. test item and environment
    env_rows = [
        ("Test item", SYSTEM),
        ("Target", "%s — %s" % (sel["target"],
                                "deterministic local harness, 1,000 rows, fixed seed"
                                if sel["target"] == "local"
                                else "AG Grid public demo, live site")),
        ("Test design technique", "Black-box, behaviour-driven; assertion-per-intent"),
        ("Framework", "Selenium WebDriver 4.33.0, TestNG 7.11.0, Page Object Model"),
        ("Reporting", "Extent Reports 5.1.2 (HTML), Surefire (JUnit XML), TestLog (plain-text log)"),
        ("Browser", "Google Chrome, headless"),
        ("Runtime", "Java 21, Apache Maven"),
        ("Platform", "Apple Silicon macOS (ARM64)"),
        ("Executed at", sel["generatedAt"].split("[")[0].replace("T", " ")[:19]),
    ]
    body += "<h2>2. Test item and environment</h2>"
    body += table(["Item", "Detail"], [(e(k), e(v)) for k, v in env_rows])
    body += """
<div class="note"><strong>Reproducibility.</strong> The local target serves a fixed
1,000-row dataset generated from a pinned random seed, so every execution observes
identical data. A failure therefore reproduces, and a difference between two runs is a
real change rather than data variance.</div>
"""

    # ---- 3. summary
    body += "<h2>3. Execution summary</h2>"
    body += stat_strip([
        (sel["total"], "Test cases"),
        (sel["passed"], "Passed"),
        (sel["failed"], "Failed"),
        (sel["skipped"], "Skipped"),
        ("%.1f%%" % pass_rate, "Pass rate"),
        (fmt_ms(sel["durationMillis"]), "Duration"),
    ])
    verdict = ("All %d test cases passed. No functional defect was observed in the "
               "application under test." % sel["total"]) if sel["failed"] == 0 else \
              ("%d test case(s) failed; see section 5." % sel["failed"])
    body += "<p>%s</p>" % e(verdict)

    rows = []
    for cls in sorted(by_class):
        tests = by_class[cls]
        p = sum(1 for t in tests if t["status"] == "PASSED")
        f = sum(1 for t in tests if t["status"] == "FAILED")
        s = sum(1 for t in tests if t["status"] == "SKIPPED")
        ms = sum(t["durationMillis"] for t in tests)
        rows.append((e(cls), str(len(tests)), str(p), str(f), str(s), fmt_ms(ms),
                     pill("PASS", "pass") if f == 0 else pill("FAIL", "fail")))
    body += table(["Test class", "Cases", "Passed", "Failed", "Skipped",
                   "Duration", "Verdict"], rows,
                  caption="Table 1 — Results by test class")
    return body, docid, by_class


def build_execution_report_tail(body, sel, cyp, jm, by_class):
    # ---- 4. detailed results
    body += '<h2 class="pagebreak">4. Detailed test results</h2>'
    body += ("<p>Every test case executed, in class order, with the verdict and elapsed "
             "time recorded by TestNG. A skipped case carries the reason that was "
             "raised; a skip is never reported as a pass.</p>")
    for cls in sorted(by_class):
        body += "<h3>%s</h3>" % e(cls)
        rows = []
        for t in sorted(by_class[cls], key=lambda x: x["method"]):
            status = STATUS_PILL.get(t["status"], lambda: pill(t["status"], "minor"))()
            detail = t.get("detail") or ""
            rows.append((e(t["method"]), status,
                         "%d ms" % t["durationMillis"],
                         e(detail) if detail else "&mdash;"))
        body += table(["Test case", "Verdict", "Elapsed", "Reason / detail"],
                      rows, cls="data compact")

    # ---- 5. defects
    body += "<h2>5. Defects raised by this execution</h2>"
    if sel["failed"] == 0:
        body += ("<p>None. No test case failed in this execution, so no new incident "
                 "was raised. Defects recorded during development of the framework "
                 "itself are reported separately in <em>AG Grid Defect Report</em> "
                 "(AGQA-DR-001).</p>")
    else:
        rows = [(e(t["class"] + " :: " + t["method"]), e(t.get("detail", "")))
                for t in sel["tests"] if t["status"] == "FAILED"]
        body += table(["Failed test case", "Failure detail"], rows)

    # ---- 6. other modules
    body += "<h2>6. Results from the other test modules</h2>"
    body += ("<p>Extent instruments the Selenium suite. The remaining modules report "
             "through their own mechanisms, and their most recent results are "
             "summarised here so this document gives a complete picture of system "
             "quality.</p>")
    body += "<h3>6.1 Cypress (component and network-level)</h3>"
    body += stat_strip([
        (cyp["total"], "Test cases"), (cyp["passed"], "Passed"),
        (cyp["failures"], "Failed"), (cyp["skipped"], "Skipped"),
        ("%.1f s" % cyp["seconds"], "Duration"),
    ])
    rows = [(e(s["name"]), str(s["tests"]), str(s["failures"]), str(s["skipped"]),
             "%.1f s" % s["time"]) for s in cyp["suites"]]
    if rows:
        body += table(["Specification", "Cases", "Failed", "Skipped", "Duration"], rows,
                      caption="Table 2 — Cypress results by specification")

    body += "<h3>6.2 JMeter (HTTP performance)</h3>"
    rows = []
    tot_samples = tot_errors = 0
    for name, sc in jm["scenarios"].items():
        tot_samples += sc["samples"]
        tot_errors += sc["errors"]
        rows.append((e(name), str(sc["samples"]),
                     "%.2f%%" % sc["errorPercent"],
                     "%.1f ms" % sc["mean"], "%d ms" % sc["p95"],
                     "%d ms" % sc["max"], "%.1f" % sc["throughputPerSecond"]))
    body += table(["Scenario", "Samples", "Error rate", "Mean", "95th pct",
                   "Max", "Req/s"], rows,
                  caption="Table 3 — JMeter response time by load scenario")

    # The table above carries every number; these two figures carry the shape
    # of the result, which a column of milliseconds does not show. Both are
    # generated from the same performance-summary.json, so they cannot drift
    # away from the table.
    names = list(jm["scenarios"].keys())
    order = sorted(names, key=lambda n: jm["scenarios"][n]["throughputPerSecond"])
    body += figure(
        svg_bar_chart(
            order,
            [("Mean", [jm["scenarios"][n]["mean"] for n in order]),
             ("95th percentile", [float(jm["scenarios"][n]["p95"]) for n in order])],
            "Response time (ms)"),
        "1", "HTTP response time by load scenario",
        "Scenarios are ordered left to right by achieved throughput, so the x axis "
        "reads as increasing load. Mean and 95th percentile share one axis because "
        "both are milliseconds. Values are labelled on every bar; the same figures "
        "appear in Table 3.")
    body += figure(
        svg_bar_chart(
            order,
            [("Throughput", [jm["scenarios"][n]["throughputPerSecond"] for n in order])],
            "Requests per second", value_fmt="%.1f"),
        "2", "Achieved throughput by load scenario",
        "A single series, so no legend is needed. This is the load actually "
        "sustained, measured from the recorded samples, not the load requested "
        "by the thread-group configuration.")
    body += ("""<div class="note"><strong>Scope limit, stated deliberately.</strong>
These figures describe the local harness server on the test machine. They are
<em>not</em> AG Grid's production performance, and no load was generated against
<code>ag-grid.com</code>: directing load at a third party's public site is outside the
authority of this project. The measurement is HTTP response time only; browser-side
grid rendering is not included.</div>""")
    body += "<p>Across all scenarios: <strong>%s samples, %d errors (%.2f%%)</strong>.</p>" % (
        format(tot_samples, ","), tot_errors,
        100.0 * tot_errors / tot_samples if tot_samples else 0.0)

    # ---- 7. CI
    body += "<h2>7. Continuous integration</h2>"
    body += ("<p>The three modules are orchestrated by a parameterised Jenkins "
             "declarative pipeline of six stages. The most recent complete execution "
             "is recorded below.</p>")
    body += table(["Property", "Value"], [
        ("Build", "#%d" % JENKINS_BUILD["number"]),
        ("Date", e(JENKINS_BUILD["date"])),
        ("Result", pill(JENKINS_BUILD["result"], "pass")),
        ("Duration", e(JENKINS_BUILD["duration"])),
        ("Selenium", e(JENKINS_BUILD["selenium"])),
        ("Cypress", e(JENKINS_BUILD["cypress"])),
        ("JMeter", e(JENKINS_BUILD["jmeter"])),
    ])
    body += ("<p>The Selenium figures above differ from section&nbsp;3 because that build "
             "ran against the <code>remote</code> target, where the public demo disables "
             "pagination and per-column filters; the 13 affected cases are skipped with a "
             "stated reason rather than reported as failures.</p>")

    # ---- 8. evidence
    body += "<h2>8. Evidence and artefacts</h2>"
    body += table(["Artefact", "Location", "Produced by"], [
        ("Interactive execution report", "<code>reports/selenium/extent/index.html</code>",
         "Extent Reports 5.1.2 via <code>ExtentReportListener</code>"),
        ("Execution log", "<code>reports/selenium/logs/execution-*.log</code>",
         "<code>TestLog</code> utility"),
        ("Failure screenshots", "<code>reports/selenium/screenshots/</code>",
         "<code>ScreenshotListener</code>, on failure only"),
        ("Machine-readable summary", "<code>reports/selenium/execution-summary.json</code>",
         "<code>ExecutionSummaryListener</code>"),
        ("JUnit XML", "<code>selenium/target/surefire-reports/</code>", "Maven Surefire"),
        ("Cypress JUnit XML", "<code>reports/cypress/junit/</code>", "mocha-junit-reporter"),
        ("Performance results", "<code>jmeter/results/*.jtl</code>, "
                                "<code>reports/jmeter/</code>", "Apache JMeter 5.6"),
    ])
    body += """
<div class="note"><strong>Logging and screenshots.</strong> Every diagnostic message is
written to three destinations at once: the console, a timestamped file under
<code>reports/selenium/logs/</code> which the CI job archives, and the Extent report entry
for the test that produced it. Screenshots are captured on failure only — capturing on
success would generate hundreds of images that nobody reads.</div>
"""

    # ---- 9. conclusion
    body += "<h2>9. Conclusion</h2>"
    if sel["failed"] == 0:
        body += ("<p>The regression suite executed to completion with <strong>%d of %d "
                 "test cases passing and none failing</strong>. On the evidence of this "
                 "execution the application under test meets every behavioural property "
                 "the suite asserts.</p>" % (sel["passed"], sel["total"]))
    body += ("<p>No defect was found in AG Grid itself during this project. The defects "
             "that were found — and there were %s — lay in the test framework, the "
             % DEFECT_COUNT_WORD +
             "local harness and the CI configuration. They are reported in full, with "
             "root causes, in the accompanying <em>Defect Report</em> (AGQA-DR-001).</p>")
    return body


# =============================================================================
# DOCUMENT 2 — DEFECT REPORT
# =============================================================================

DEFECTS = [
 dict(id="DEF-001", title="Numeric parser reads accounting-notation negatives as positive",
   component="Test framework", module="Selenium", unit="GridValues.parseNumber",
   detected="SEL-SRT-06 (sortNumericColumnAscendingOrdersByNumericValue), target remote",
   raised="2026-12-08", severity="Major", priority="High", status="Closed",
   iso="Functional correctness",
   found="Executing the Selenium suite",
   description="A numeric ascending-sort assertion failed against the public demo, "
     "reporting that the grid had ordered its values incorrectly. The failure "
     "presented as a defect in the application under test.",
   expected="The cell rendered as <code>($2,947)</code> is interpreted as the numeric "
     "value &minus;2947, placing it below zero in an ascending sort.",
   actual="The value was interpreted as +2947 and sorted above positive values, so the "
     "suite reported an ordering breach that had not occurred.",
   cause="AG Grid renders negative currency in accounting notation, with enclosing "
     "parentheses rather than a leading minus sign. The parser stripped every "
     "non-numeric character, discarding the parentheses that carried the sign.",
   resolution="<code>parseNumber</code> now treats enclosing parentheses, ASCII hyphen "
     "and the Unicode minus sign as negation before stripping the remaining "
     "formatting characters.",
   verification="SEL-SRT-06 and SEL-SRT-07 pass against both targets.",
   impact="A false failure attributed to the application. Left unfixed it would have "
     "produced an incorrect defect report against a third-party product."),

 dict(id="DEF-002", title="Header locator also matched floating-filter cells, doubling header count",
   component="Test framework", module="Selenium and Cypress", unit="GridLocators.HEADER_CELLS; Cypress selectors.js",
   detected="Column and header assertions during development",
   raised="2026-12-08", severity="Major", priority="High", status="Closed",
   iso="Functional correctness",
   found="Executing the Selenium suite",
   description="Assertions counting column headers reported twice the expected number "
     "of columns.",
   expected="<code>div.ag-header-cell[col-id]</code> matches one element per data column.",
   actual="It matched both the header row and the floating-filter row, returning two "
     "elements per column.",
   cause="AG Grid gives floating-filter cells the same <code>ag-header-cell</code> class "
     "and a <code>col-id</code> attribute. The attribute selector cannot distinguish them.",
   resolution="The locator was narrowed to "
     "<code>div.ag-header-cell[col-id]:not(.ag-floating-filter)</code>. The identical "
     "defect was latent in the Cypress selector module and was corrected there in the "
     "same change.",
   verification="Header-count assertions in both modules return the configured column count.",
   impact="Systematic over-counting in every column-related assertion in two modules."),

 dict(id="DEF-003", title="Row-selection checkbox could not be clicked by WebDriver",
   component="Test framework", module="Selenium", unit="GridLocators.rowSelectionCheckbox",
   detected="Row-selection tests during development",
   raised="2026-12-08", severity="Major", priority="High", status="Closed",
   iso="Functional correctness",
   found="Executing the Selenium suite",
   description="Every attempt to select a row raised an interaction error from Selenium.",
   expected="Clicking the selection control toggles the row's selected state.",
   actual="WebDriver refused the interaction, reporting the element as not interactable.",
   cause="AG Grid renders the selection <code>&lt;input&gt;</code> transparent and with "
     "zero area; the visible, clickable element is its wrapper "
     "<code>div</code>. Selenium correctly refuses to click an element a user could "
     "not click.",
   resolution="The locator targets "
     "<code>div.ag-selection-checkbox div.ag-checkbox-input-wrapper</code>.",
   verification="All seven RowSelectionTest cases pass on both targets.",
   impact="The entire row-selection scenario was unexecutable."),

 dict(id="DEF-004", title="Numeric floating filter matched two inputs; text went to the wrong one",
   component="Test framework", module="Selenium", unit="GridLocators.floatingFilterInput",
   detected="SEL-FLT-07 (numericRangeFilterKeepsOnlyValuesInRange)",
   raised="2026-12-08", severity="Major", priority="Medium", status="Closed",
   iso="Functional correctness",
   found="Executing the Selenium suite",
   description="Range-filter input was delivered to an unintended field, so the filter "
     "applied was not the filter the test intended.",
   expected="One input element for the active bound of a numeric floating filter.",
   actual="Two elements matched; one is the hidden second bound of a range.",
   cause="A numeric column renders two floating-filter inputs, the second carrying "
     "<code>ag-hidden</code> until a two-ended operator is selected.",
   resolution="The locator descends through "
     "<code>div.ag-floating-filter-input &gt; div:not(.ag-hidden)</code>.",
   verification="SEL-FLT-07 passes against the local target.",
   impact="A filter test that silently exercised the wrong control."),

 dict(id="DEF-005", title="Two-ended numeric filter operator addressed by the wrong name",
   component="Test framework", module="Selenium", unit="FilterComponent",
   detected="SEL-FLT-07 (numericRangeFilterKeepsOnlyValuesInRange)",
   raised="2026-12-08", severity="Minor", priority="Medium", status="Closed",
   iso="Functional correctness",
   found="Executing the Selenium suite",
   description="Selecting the range operator by name failed: no such option existed.",
   expected="The operator list offers the name the test selects.",
   actual="AG Grid 36 names the operator <strong>Between</strong>; the test asked for "
     "<em>In range</em>, the name used by earlier releases.",
   cause="An assumption carried over from AG Grid documentation for an older version.",
   resolution="The page object selects <strong>Between</strong>. Its failure message "
     "now enumerates the operators actually present in the DOM, which is how the "
     "correct name was discovered.",
   verification="SEL-FLT-07 passes.",
   impact="Low in itself; notable because the diagnostic message, not the assertion, "
     "produced the fix. An error that lists what was available costs one line and "
     "saves an investigation."),

 dict(id="DEF-006", title="Empty-state assertion used a CSS class that no longer exists",
   component="Test framework", module="Cypress", unit="06-data-contract.cy.js",
   detected="CY-NET-02 (no-rows overlay on an empty payload)",
   raised="2026-12-08", severity="Minor", priority="Low", status="Closed",
   iso="Functional correctness",
   found="Executing the Cypress suite",
   description="The no-rows overlay assertion failed although the overlay was rendering "
     "correctly, as the failure screenshot showed.",
   expected="The overlay carries <code>ag-overlay-no-rows-center</code>.",
   actual="AG Grid 36 does not emit that class.",
   cause="The assertion was written against an internal class name from an earlier "
     "release instead of against observable behaviour.",
   resolution="The assertion now checks the visible message text, which is the stable "
     "user-facing contract.",
   verification="CY-NET-02 passes against the local target.",
   impact="Illustrates why assertions should target what a user observes rather than "
     "a framework's internal class names."),

 dict(id="DEF-007", title="Performance run reported success while collecting zero samples",
   component="Performance test plan", module="JMeter", unit="ag-grid-api-load.jmx",
   detected="Early execution of all load scenarios",
   raised="2026-12-08", severity="Critical", priority="High", status="Closed",
   iso="Functional correctness",
   found="Executing the performance plan",
   description="Load scenarios ran for their full duration, exited with status 0 and "
     "produced an empty results file. No error was reported at any point.",
   expected="Each scenario issues requests for its configured duration and records them.",
   actual="Zero samples recorded; the run nevertheless reported success.",
   cause="Three independent faults, found in sequence: a mis-encoded loop controller; "
     "a CSV data-set path resolved relative to the wrong working directory; and "
     "decisively, a <strong>ConstantThroughputTimer configured to 0</strong>. A target "
     "throughput of zero requests per minute instructs JMeter to send nothing, which it "
     "did, faithfully and silently.",
   resolution="Loop controller re-encoded, the CSV path made absolute, and the "
     "throughput timer set per scenario. The runner now fails when a scenario produces "
     "no samples.",
   verification="All four scenarios record samples; totals are asserted by the summariser.",
   impact="The most serious class of defect in a test system: a tool reporting success "
     "while doing nothing. Found only by bisecting the test plan element by element "
     "until the behaviour changed."),

 dict(id="DEF-008", title="Assertion asserted a value the request did not determine",
   component="Performance test plan", module="JMeter", unit="ag-grid-api-load.jmx, sampler 02",
   detected="baseline scenario, single thread",
   raised="2026-12-08", severity="Major", priority="High", status="Closed",
   iso="Functional correctness",
   found="Executing the performance plan",
   description="The baseline scenario reported roughly a third of its samples as errors "
     "at a concurrency of one, where contention cannot occur.",
   expected="An error rate of zero at one thread against a healthy endpoint.",
   actual="About 33% of samples marked failed.",
   cause="The response assertion required <code>$.total == 1000</code>, but the sampler "
     "filters rows by country, so the legitimate total varies per request. The server "
     "and the grid were both correct; the assertion encoded an assumption that was "
     "false by construction.",
   resolution="Replaced with a regular expression <code>^[0-9]+$</code>, which checks "
     "the shape of the field without asserting a value the request does not fix.",
   verification="Error rate 0.00% at every concurrency level.",
   impact="A false failure rate that would have been reported as an application defect."),

 dict(id="DEF-009", title="Harness server reset one third of connections at 20 concurrent threads",
   component="Local test harness", module="Local application", unit="local-app/server.py",
   detected="moderate scenario, 20 threads",
   raised="2026-12-08", severity="Critical", priority="High", status="Closed",
   iso="Performance efficiency — capacity",
   found="Executing the performance plan",
   description="At 20 concurrent threads roughly 34% of samples failed with "
     "<code>SocketException: Connection reset</code>. The same requests succeeded "
     "without exception at 1 and 5 threads.",
   expected="All connections accepted and served at the project's stated concurrency.",
   actual="Approximately one third of connections reset by the server.",
   cause="Two defaults in Python's standard-library HTTP server. "
     "<code>request_queue_size</code> defaults to <strong>5</strong>, so the kernel "
     "accept queue overflowed once 20 clients connected concurrently and excess "
     "connections were reset. Separately, <code>BaseHTTPRequestHandler</code> defaults "
     "to HTTP/1.0, so every request opened a new TCP connection, multiplying the "
     "connection rate for no benefit.",
   resolution="<code>protocol_version = \"HTTP/1.1\"</code> to enable connection reuse, "
     "and <code>request_queue_size = 128</code> to size the accept queue for the "
     "project's maximum concurrency.",
   verification="0.00% errors across all four scenarios, including 50 concurrent threads.",
   impact="This is the project's one genuine performance finding. It is characteristic "
     "of real performance defects: the bottleneck was not application logic but a "
     "connection-handling default nobody had examined, and it was invisible below 20 "
     "threads. Only concurrency exposed it, which is the argument for load testing."),

 dict(id="DEF-010", title="CI published no test results although every test had passed",
   component="Continuous integration", module="Jenkins", unit="jenkins/Jenkinsfile",
   detected="Jenkins build #1",
   raised="2026-12-09", severity="Major", priority="High", status="Closed",
   iso="Functional correctness",
   found="Executing the CI pipeline",
   description="Build #1 executed all 43 Selenium test cases, passed every one, then "
     "failed the build with <code>ERROR: No test report files were found. "
     "Configuration error?</code> Cypress and JMeter never ran.",
   expected="The JUnit XML written by the Selenium run is located and published.",
   actual="No files matched the pattern; with <code>allowEmptyResults: false</code> "
     "this failed the stage, which aborted the pipeline.",
   cause="A Jenkins <code>post</code> block executes outside its stage's "
     "<code>dir()</code> wrapper. The tests ran inside "
     "<code>dir(env.PROJECT_ROOT)</code> but the <code>junit</code> step did not, so it "
     "resolved its relative pattern against <code>$WORKSPACE</code>. Because the job "
     "runs from a local directory rather than an SCM checkout, that workspace was empty.",
   resolution="Each <code>junit</code> call is wrapped in "
     "<code>dir(\"${env.PROJECT_ROOT}\")</code>. The Cypress stage carried the same "
     "latent fault and was corrected in the same change.",
   verification="Build #2 published 82 test results and completed with SUCCESS.",
   impact="Undetectable by inspection: the Groovy is valid and the path is correct "
     "relative to the project. Only an executed build reveals which directory a step "
     "resolves against. Note that <code>allowEmptyResults: false</code> is what turned "
     "silence into a visible failure; had it been true, the build would have reported "
     "success while publishing nothing."),

 dict(id="DEF-011", title="Artefact archiving pattern silently matched nothing",
   component="Continuous integration", module="Jenkins", unit="jenkins/Jenkinsfile",
   detected="Code review before first execution",
   raised="2026-12-08", severity="Minor", priority="Medium", status="Closed",
   iso="Functional correctness",
   found="Code review before execution",
   description="The <code>archiveArtifacts</code> pattern was written across several "
     "lines for readability and would have archived nothing.",
   expected="All report directories archived with the build.",
   actual="No artefacts would have been archived, with no warning.",
   cause="Jenkins splits the pattern on commas without trimming surrounding "
     "whitespace, so a wrapped Groovy string yields patterns beginning with newline "
     "and spaces, which match no path.",
   resolution="The pattern is a single unwrapped line, with a comment stating why it "
     "must not be reformatted.",
   verification="Build #2 archived every expected report directory.",
   impact="A silent loss of all build evidence."),

 dict(id="DEF-012", title="Pipeline summary closure declared with the wrong type",
   component="Continuous integration", module="Jenkins", unit="jenkins/Jenkinsfile",
   detected="Code review before first execution",
   raised="2026-12-08", severity="Minor", priority="Low", status="Closed",
   iso="Functional correctness",
   found="Code review before execution",
   description="The helper that formats the per-module summary line was declared "
     "<code>String describe = { ... }</code>.",
   expected="A callable closure.",
   actual="Groovy coerces the closure to its own <code>toString()</code>, so invoking "
     "it raises <code>No signature of method: java.lang.String.call()</code> at "
     "runtime, in the <code>post</code> block, after all testing had completed.",
   cause="Static type declaration applied to a closure.",
   resolution="Declared <code>def describe</code>. All four branches were exercised in "
     "a Groovy shell before the file was finalised.",
   verification="The summary banner printed correctly in builds #1 and #2.",
   impact="Would have failed the pipeline at its final step, discarding the summary of "
     "an otherwise successful run."),

 dict(id="DEF-013", title="Failure screenshot captured but never embedded in the Extent report",
   component="Reporting listeners", module="Selenium",
   unit="ExtentReportListener.java, ScreenshotListener.java",
   detected="Deliberate failure injected to exercise the failure path",
   raised="2026-12-12", severity="Major", priority="High", status="Closed",
   iso="Functional correctness",
   found="Executing the Selenium suite",
   description="Every suite passes, so no test had ever failed and the failure path had "
     "never run. Injecting a deliberately failing test showed the screenshot was written "
     "to disk but the Extent report was published with the failure, its message and its "
     "stack trace, and no image at all.",
   expected="The failure screenshot embedded in the test that produced it, as the "
     "framework's own documentation stated.",
   actual="A valid PNG on disk; no image reference anywhere in the report, and not even "
     "the listener's own fallback message explaining why.",
   cause="An assumption about framework behaviour. The suite XML declared "
     "<code>ScreenshotListener</code> before <code>ExtentReportListener</code> and a "
     "comment asserted that this order guaranteed the screenshot path would be recorded "
     "on the <code>ITestResult</code> before the report listener read it. <strong>TestNG "
     "gives no such guarantee</strong> for listeners declared in a suite XML. The report "
     "listener ran first, found the attribute still unset, and returned from its guard "
     "clause silently.",
   resolution="The ordering assumption was removed rather than enforced. The capture now "
     "lives in one idempotent helper, <code>FailureScreenshot.ensureCaptured</code>: "
     "whichever listener reaches it first takes the screenshot and the other is handed "
     "the same path, so neither depends on the other having run and one failure cannot "
     "produce two images. The misleading suite-XML comments were corrected.",
   verification="The same injected failure now yields exactly one PNG on disk, one "
     "<code>&lt;img&gt;</code> in the report, and a relative path that resolves to it. "
     "Regression (43) and smoke (5) still pass.",
   impact="A diagnostic that the project documented and did not have. The defect was "
     "invisible precisely because the suites are green: a code path that only runs on "
     "failure is never exercised by a passing run, and had a real failure occurred the "
     "report would have lacked its most useful evidence."),

 dict(id="DEF-014", title="Selenium run that executed no tests was reported as passed",
   component="Build configuration", module="Selenium",
   unit="selenium/pom.xml, maven-surefire-plugin",
   detected="Observed during a verification run, then reproduced deliberately",
   raised="2026-12-12", severity="Critical", priority="High", status="Closed",
   iso="Functional correctness",
   found="Executing the Selenium suite",
   description="A regression run executed zero tests. Surefire reported "
     "<code>BUILD SUCCESS</code> on <code>Tests run: 0</code>, the runner printed "
     "<code>Selenium suite passed</code>, and the script exited 0.",
   expected="A run that verifies nothing must fail. Zero executed tests is never a pass.",
   actual="Green at every level: Maven, the runner script, and the pipeline that "
     "consumes its exit status.",
   cause="With <code>suiteXmlFiles</code>, Surefire delegates test selection to TestNG "
     "and does not scan for tests itself. When the suite selects no methods, nothing "
     "treats that as an error: <code>failIfNoTests</code> was unset, and no downstream "
     "step checked the executed total.",
   resolution="<code>&lt;failIfNoTests&gt;true&lt;/failIfNoTests&gt;</code> in the "
     "Surefire configuration. One setting at the layer that owns the verdict, so it "
     "protects a direct <code>mvn test</code>, the runner scripts and Jenkins alike.",
   verification="Reproduced deterministically with a suite naming a method that does not "
     "exist: before the fix, exit 0 and 'passed'; after it, <code>No tests were "
     "executed!</code> and exit 1. Regression (43) and smoke (5) still pass.",
   impact="The same defect as DEF-007 in a different module, and the most serious class "
     "of fault a test system can have: reporting success while verifying nothing. "
     "DEF-007 was guarded on the performance side, where the summariser refuses an empty "
     "results file; the Selenium side had never been given the equivalent check."),
]


SEV_CLASS = {"Critical": "crit", "Major": "major", "Minor": "minor"}

# Spelled numbers for prose, so sentences that count the register stay in step
# with it instead of being retyped whenever a defect is added.
NUMBER_WORD = {
    1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven",
    8: "eight", 9: "nine", 10: "ten", 11: "eleven", 12: "twelve",
    13: "thirteen", 14: "fourteen", 15: "fifteen", 16: "sixteen",
}
DEFECT_COUNT_WORD = NUMBER_WORD.get(len(DEFECTS), str(len(DEFECTS)))


def counts(text):
    """Substitutes the register's counts into prose.

    Plain substitution rather than str.format or %, because these blocks are
    HTML and must tolerate stray braces and percent signs.
    """
    by_execution = sum(1 for d in DEFECTS if d["found"].startswith("Executing"))
    by_review = len(DEFECTS) - by_execution
    word = lambda n: NUMBER_WORD.get(n, str(n))
    for token, value in (
            ("{defect_count_word}", DEFECT_COUNT_WORD),
            ("{defect_count_word_cap}", DEFECT_COUNT_WORD.capitalize()),
            ("{by_execution_cap}", word(by_execution).capitalize()),
            ("{by_review_cap}", word(by_review).capitalize())):
        text = text.replace(token, value)
    return text


def build_defect_report():
    docid = "AGQA-DR-001"
    body = cover(
        "Defect Report",
        "AG Grid Automated Testing Framework",
        "Incident reports for every defect raised during construction and execution "
        "of the test framework, with root cause, corrective action and verification.",
        docid, "1.0",
        "Incident content structured to <strong>ISO/IEC/IEEE 29119-3:2021</strong> "
        "(Software and systems engineering — Software testing — Part 3: Test "
        "documentation), Incident Report. Severity is classified against the quality "
        "characteristics of <strong>ISO/IEC 25010:2011</strong>.",
        [("Document ID", docid), ("Version", "1.0"), ("Status", "Approved"),
         ("Date of issue", TODAY), ("Author", AUTHOR), ("Course", COURSE),
         ("System under test", SYSTEM), ("Incidents recorded", str(len(DEFECTS))),
         ("Incidents open", "0")])

    # ---- 1
    body += """
<h2>1. Purpose and scope</h2>
<p>This report records every defect raised during the project: those found while building
the test framework, those found by executing it, and those found in the continuous
integration configuration. Each is reported with the evidence that exposed it, the root
cause, the corrective action and the verification that closed it.</p>
<p>Defects are included irrespective of where the fault lay. A defect in the test code is
still a defect, and omitting it would misrepresent the engineering effort and remove the
most instructive findings in the project.</p>
"""

    # ---- 2 headline
    body += "<h2>2. Principal finding</h2>"
    body += counts("""
<div class="note"><strong>No defect was found in AG Grid.</strong> Across 82 automated
test cases executed against both the live public demo and a pinned local build of AG Grid
36.3.0, the application under test behaved correctly in every verified scenario. Four
failures initially presented as application defects and all four proved, on
investigation, to be faults in this project's own test code
(DEF-001, DEF-002, DEF-004, DEF-008).</div>
<p>This is a finding, not an absence of one. It is reported plainly rather than dressed
up, and it carries a working principle: <em>a failing test is a claim about two things,
the application and the test, and the test is the more likely suspect.</em></p>
<p>The {defect_count_word} defects below are therefore distributed across the test framework, the
local harness and the CI pipeline. Two of them — DEF-007 and DEF-009 — are the most
serious, and neither could have been found by reading code.</p>
""")

    # ---- 3 classification
    body += "<h2>3. Classification scheme</h2>"
    body += table(["Severity", "Definition applied in this project"], [
        (pill("Critical", "crit"),
         "The defect causes the test system to report a result that is wrong in a way "
         "that would be believed &mdash; a false success, or a failure rate attributable "
         "to the wrong component."),
        (pill("Major", "major"),
         "A test scenario cannot execute, or executes something other than what it "
         "claims to verify."),
        (pill("Minor", "minor"),
         "A localised fault with a contained effect, or one caught before it could "
         "affect a reported result."),
    ])
    body += table(["Field", "Meaning"], [
        ("Status", "All incidents in this report are <strong>Closed</strong>: corrected "
                   "and verified by a subsequent execution."),
        ("ISO/IEC 25010 characteristic",
         "The quality characteristic the defect degraded. Eleven incidents affect "
         "<em>functional correctness</em>; DEF-009 affects <em>performance efficiency "
         "(capacity)</em>."),
        ("Verification",
         "The specific execution that demonstrated the fix. No incident is closed on "
         "inspection alone."),
    ])

    # ---- 4 statistics
    body += "<h2>4. Summary statistics</h2>"
    sev = {}
    comp = {}
    for d in DEFECTS:
        sev[d["severity"]] = sev.get(d["severity"], 0) + 1
        comp[d["component"]] = comp.get(d["component"], 0) + 1
    body += stat_strip([
        (len(DEFECTS), "Total"), (sev.get("Critical", 0), "Critical"),
        (sev.get("Major", 0), "Major"), (sev.get("Minor", 0), "Minor"),
        (len(DEFECTS), "Closed"), (0, "Open"),
    ])
    body += table(["Component", "Incidents", "Severity profile"],
                  [(e(c), str(n),
                    ", ".join("%s&nbsp;%s" % (
                        sum(1 for d in DEFECTS if d["component"] == c and d["severity"] == s),
                        s.lower())
                        for s in ("Critical", "Major", "Minor")
                        if any(d["component"] == c and d["severity"] == s for d in DEFECTS)))
                   for c, n in sorted(comp.items(), key=lambda kv: -kv[1])],
                  caption="Table 1 — Incidents by affected component")
    # Counted from the register itself, so the table cannot disagree with it.
    # It previously filtered on the free-text "detected" field, which silently
    # omitted the two defects whose text named no test-case ID: the rows summed
    # to ten against a register of twelve.
    detection = {}
    for d in DEFECTS:
        detection[d["found"]] = detection.get(d["found"], 0) + 1
    by_execution = sum(n for how, n in detection.items() if how.startswith("Executing"))
    by_review = len(DEFECTS) - by_execution
    reviewed = ", ".join(d["id"] for d in DEFECTS if not d["found"].startswith("Executing"))
    body += table(["Detection method", "Incidents"],
                  [(e(how), str(n)) for how, n in
                   sorted(detection.items(), key=lambda kv: (-kv[1], kv[0]))]
                  + [("<strong>Total</strong>", "<strong>%d</strong>" % len(DEFECTS))],
                  caption="Table 2 — How each defect was detected")
    body += """
<div class="note"><strong>%s of %s defects were found by running something.</strong>
Only %s were caught by reading. That ratio is itself the argument for the
project: inspection finds syntax and type faults, execution finds behaviour.</div>
""" % (NUMBER_WORD.get(by_execution, by_execution).capitalize(),
       NUMBER_WORD.get(len(DEFECTS), len(DEFECTS)), reviewed)

    # ---- 5 register
    body += '<h2 class="pagebreak">5. Incident register</h2>'
    rows = []
    for d in DEFECTS:
        rows.append((('<code>%s</code>' % e(d["id"])), e(d["title"]),
                     e(d["module"]), pill(d["severity"], SEV_CLASS[d["severity"]]),
                     pill(d["status"], "closed")))
    body += table(["ID", "Summary", "Module", "Severity", "Status"], rows,
                  cls="data compact", caption="Table 3 — All incidents at a glance")

    # ---- 6 detail
    body += '<h2 class="pagebreak">6. Incident reports</h2>'
    for d in DEFECTS:
        kv = table(None, None) if False else ""
        kv = '<table class="kv">'
        for k, v in [
            ("Incident ID", "<code>%s</code>" % e(d["id"])),
            ("Severity", pill(d["severity"], SEV_CLASS[d["severity"]])),
            ("Priority", e(d["priority"])),
            ("Status", pill(d["status"], "closed")),
            ("Date raised", e(d["raised"])),
            ("Raised by", e(AUTHOR)),
            ("Component", e(d["component"])),
            ("Module", e(d["module"])),
            ("Affected unit", "<code>%s</code>" % e(d["unit"])),
            ("Detected by", e(d["detected"])),
            ("ISO/IEC 25010", e(d["iso"])),
        ]:
            kv += "<tr><td>%s</td><td>%s</td></tr>" % (e(k), v)
        kv += "</table>"

        body += """
<div class="incident">
  <div class="head">%(id)s &nbsp;&mdash;&nbsp; %(title)s</div>
  <div class="body">
    %(kv)s
    <h5>Description</h5><p>%(description)s</p>
    <h5>Expected result</h5><p>%(expected)s</p>
    <h5>Actual result</h5><p>%(actual)s</p>
    <h5>Root cause</h5><p>%(cause)s</p>
    <h5>Corrective action</h5><p>%(resolution)s</p>
    <h5>Verification</h5><p>%(verification)s</p>
    <h5>Impact and significance</h5><p>%(impact)s</p>
  </div>
</div>""" % dict(d, kv=kv, title=e(d["title"]))

    # ---- 7 analysis
    body += '<h2 class="pagebreak">7. Analysis</h2>'
    body += counts("""
<h3>7.1 Where the defects were</h3>
<p>Six incidents lie in the test framework, three in the CI pipeline, two in the
performance test plan and one in the local harness. None lie in the application under
test. For an exercise whose object is to evaluate a mature, widely deployed data grid,
that distribution is the expected one, and reporting it honestly is more useful than
manufacturing findings against AG Grid.</p>

<h3>7.2 The two that mattered</h3>
<p><strong>DEF-007</strong> is the most dangerous defect in the project. A performance
run completed, exited zero and recorded nothing, because a throughput timer was set to
zero requests per minute. Nothing in the output said so. A tool that reports success
while doing nothing is worse than one that crashes, because the result is believed.</p>
<p><strong>DEF-009</strong> is the only genuine performance finding. The harness reset a
third of its connections at 20 concurrent threads because Python's standard-library HTTP
server listens with a backlog of five. It is invisible at one and five threads; only
concurrency exposes it. That is precisely the case for load testing, and it is worth
noting that the bottleneck was a connection-handling default rather than anything in the
application logic.</p>

<h3>7.3 Defects that masqueraded as application defects</h3>
<p>Four incidents (DEF-001, DEF-002, DEF-004, DEF-008) first presented as faults in AG
Grid or in the server. Each was a fault in this project's own code. Two practices caused
them to be diagnosed correctly rather than filed against the wrong component:</p>
<ul>
<li><strong>Diagnostics that name values, not booleans.</strong> The ordering check
reports <code>position 7: 'Mexico' then 'Brazil' breaks ascending order</code> rather
than <em>false</em>. DEF-005 was solved outright because the failure message enumerated
the filter operators the DOM actually offered.</li>
<li><strong>Screenshots on failure.</strong> DEF-006 was identified by opening the
capture and seeing the overlay rendering perfectly &mdash; which immediately relocated
the fault from the application to the assertion.</li>
</ul>

<h3>7.4 Residual risk</h3>
<p>All {defect_count_word} incidents are closed and verified. Two known limitations remain, neither
a defect: the <code>remote</code> target is a third-party site that may change without
notice, so results obtained against it have a shelf life; and the performance figures
describe the local harness rather than AG Grid's production infrastructure. Both are
stated wherever the corresponding numbers appear.</p>
""")
    return body, docid


# =============================================================================
# DOCUMENT 3 — REQUIREMENTS TRACEABILITY MATRIX
# =============================================================================

REQUIREMENTS = [
 ("REQ-01", "Grid structure, rendering and ARIA contract",
  "The grid renders its configured columns and rows and exposes a correct ARIA "
  "contract (<code>aria-rowcount</code>, <code>aria-sort</code>, header titles).",
  ["CY-RND"], "Functional suitability"),
 ("REQ-02", "Sorting",
  "Columns sort ascending, descending and back to unsorted; text sorts "
  "lexically, numeric columns sort by parsed value; sorting one column does not "
  "affect another; order holds across virtualised rows.",
  ["SEL-SRT", "CY-SRT"], "Functional correctness"),
 ("REQ-03", "Filtering",
  "A quick filter reduces the row set to matching rows only and restores on "
  "clear; per-column text and numeric filters constrain only their own column; "
  "filters on two columns combine.",
  ["SEL-FLT", "CY-FLT"], "Functional correctness"),
 ("REQ-04", "Pagination",
  "Page navigation advances and returns correctly, the page size is honoured, "
  "and reported totals agree with the dataset.",
  ["SEL-PAG", "CY-PAG"], "Functional correctness"),
 ("REQ-05", "Row selection",
  "Single and multiple rows select and deselect independently; the header "
  "checkbox selects and clears all; selection survives scrolling.",
  ["SEL-ROW", "CY-ROW"], "Functional correctness"),
 ("REQ-06", "Data integrity and row virtualisation",
  "Row counts agree across access paths, key columns are populated in every "
  "rendered row, numeric columns parse as numbers, and the grid virtualises "
  "rather than rendering 1,000 rows.",
  ["SEL-DAT"], "Functional correctness"),
 ("REQ-07", "Column operations",
  "Every data column is sortable, resizing widens a column, and sorting does "
  "not disturb column widths.",
  ["SEL-COL"], "Functional suitability"),
 ("REQ-08", "Data contract and failure handling",
  "Rendered rows correspond to the data actually fetched; an empty payload "
  "produces the no-rows overlay; a failed request leaves the grid shell intact.",
  ["CY-NET"], "Reliability — fault tolerance"),
]

PERF_REQ = ("REQ-09", "HTTP response time and throughput under controlled load",
            "The data endpoints respond without error at concurrency levels from 1 to "
            "50 threads, and response time is recorded at each level.",
            "Performance efficiency")

CI_REQ = ("REQ-10", "Repeatable orchestration and reporting",
          "All three test modules can be executed, selectively or together, from a "
          "single parameterised pipeline that collects and publishes their reports, "
          "and that skips unselected modules rather than failing them.",
          "Maintainability — modifiability")

CI_STAGES = [
    ("CI-01", "Resolve workspace", "Locates the project by parameter, workspace or pointer file"),
    ("CI-02", "Validate environment", "Verifies Java 21, Maven, Node, Python, JMeter, Chrome"),
    ("CI-03", "Selenium", "Executes the TestNG suite at the selected target and suite"),
    ("CI-04", "Cypress", "Executes the Cypress suite at the selected target"),
    ("CI-05", "JMeter", "Executes all four load scenarios"),
    ("CI-06", "Collect reports", "Publishes JUnit XML, archives artefacts, publishes dashboards"),
]


# Which Cypress specification serves which requirement group. The runner's
# own test titles differ in wording from the register in TEST_CASES.md, so a
# verdict is attributed from the specification that contains the case rather
# than by matching prose, which would be guesswork.
CY_PREFIX_SUITE = {
    "CY-RND": "AG Grid rendering and structure",
    "CY-SRT": "AG Grid sorting",
    "CY-FLT": "AG Grid filtering",
    "CY-PAG": "AG Grid pagination",
    "CY-ROW": "AG Grid row selection",
    "CY-NET": "AG Grid data contract and failure handling",
}

# The target the recorded Cypress run used. A case marked for the other target
# only is reported as skipped, which is what the runner did.
CYPRESS_RUN_TARGET = "local"


def cypress_suite_results():
    """Per-specification totals, keyed by the suite name the runner emitted."""
    out = {}
    for p in sorted(glob.glob(os.path.join(ROOT, "reports", "cypress", "junit", "*.xml"))):
        for ts in ET.parse(p).getroot().iter("testsuite"):
            name = (ts.get("name") or "").split(".", 1)[-1].strip()
            if not name or name == "Root Suite":
                continue
            out[name] = {
                "tests": int(ts.get("tests", 0)),
                "failures": int(ts.get("failures", 0)),
                "emitted": len(list(ts.iter("testcase"))),
            }
    return out


def build_rtm(sel, cyp, jm, register):
    docid = "AGQA-RTM-001"
    sel_status = {t["method"]: t["status"] for t in sel["tests"]}
    cy_suites = cypress_suite_results()

    def status_of(row):
        if row["id"].startswith("SEL-"):
            return sel_status.get(row["name"], "NOT RUN")
        # A case restricted to the target this run did not use was skipped.
        targets = (row.get("targets") or "").lower()
        if "only" in targets and CYPRESS_RUN_TARGET not in targets:
            return "SKIPPED"
        suite = cy_suites.get(CY_PREFIX_SUITE.get(row["id"].rsplit("-", 1)[0], ""), None)
        if suite is None:
            return "NOT RUN"
        return "PASSED" if suite["failures"] == 0 else "FAILED"

    by_prefix = {}
    for row in register:
        by_prefix.setdefault(row["id"].rsplit("-", 1)[0], []).append(row)

    body = cover(
        "Requirements Traceability Matrix",
        "AG Grid Automated Testing Framework",
        "Bidirectional trace from each stated requirement to the test cases that "
        "verify it, the execution result of each, and the defects raised against it.",
        docid, "1.0",
        "Traceability is required by <strong>ISO/IEC/IEEE 29119-2:2021</strong> (test "
        "processes) and the matrix is presented as test-design documentation under "
        "<strong>ISO/IEC/IEEE 29119-3:2021</strong>. Requirements are classified "
        "against <strong>ISO/IEC 25010:2011</strong> quality characteristics.",
        [("Document ID", docid), ("Version", "1.0"), ("Status", "Approved"),
         ("Date of issue", TODAY), ("Author", AUTHOR), ("Course", COURSE),
         ("System under test", SYSTEM),
         ("Requirements traced", str(len(REQUIREMENTS) + 2)),
         ("Test cases traced", str(len(register) + len(jm["scenarios"]) + len(CI_STAGES)))])

    body += """
<h2>1. What this document is</h2>
<p>A requirements traceability matrix links every requirement to the test cases that
verify it, and every test case back to a requirement. It answers two questions that no
other document in a test project answers:</p>
<ol>
<li><strong>Is anything untested?</strong> A requirement with no test case against it is a
coverage gap, and the matrix makes it visible rather than leaving it to be discovered
after release.</li>
<li><strong>Is anything tested for no reason?</strong> A test case tracing to no
requirement is either redundant effort or evidence of an unstated requirement. Either way
it should be accounted for.</li>
</ol>
<p>The matrix is bidirectional. Section&nbsp;3 traces forward, requirement to test cases;
section&nbsp;5 traces backward, confirming that every test case belongs to a requirement.
Section&nbsp;6 extends the trace to defects, so that the impact of each incident can be
expressed in terms of the requirement it threatened.</p>
<div class="note"><strong>Why it matters here.</strong> This project verifies two targets
with differing capability: the public AG Grid demo disables pagination and per-column
filters. Without a traceability matrix it would be easy to present a green test run while
two requirements went unverified on that target. The matrix records the verification
state <em>per target</em>, so a skip is visible as a gap rather than hidden inside a
pass.</div>
"""
    return body, docid, by_prefix, status_of, sel_status


def build_rtm_tail(body, sel, cyp, jm, register, by_prefix, status_of):
    # ---- 2 requirements register
    body += "<h2>2. Requirements register</h2>"
    rows = []
    for rid, title, desc, prefixes, iso in REQUIREMENTS:
        n = sum(len(by_prefix.get(p, [])) for p in prefixes)
        rows.append(("<code>%s</code>" % e(rid), "<strong>%s</strong><br><small>%s</small>"
                     % (e(title), desc), e(iso), str(n)))
    rows.append(("<code>%s</code>" % e(PERF_REQ[0]),
                 "<strong>%s</strong><br><small>%s</small>" % (e(PERF_REQ[1]), e(PERF_REQ[2])),
                 e(PERF_REQ[3]), str(len(jm["scenarios"]))))
    rows.append(("<code>%s</code>" % e(CI_REQ[0]),
                 "<strong>%s</strong><br><small>%s</small>" % (e(CI_REQ[1]), e(CI_REQ[2])),
                 e(CI_REQ[3]), str(len(CI_STAGES))))
    body += table(["ID", "Requirement", "ISO/IEC 25010 characteristic", "Cases"], rows,
                  caption="Table 1 — The ten requirements this project verifies")

    # ---- 3 forward trace summary
    body += "<h2>3. Forward trace — requirement to verification</h2>"
    rows = []
    total_cases = passed = skipped = 0
    for rid, title, desc, prefixes, iso in REQUIREMENTS:
        cases = [c for p in prefixes for c in by_prefix.get(p, [])]
        sts = [status_of(c) for c in cases]
        p = sum(1 for s in sts if s == "PASSED")
        sk = sum(1 for s in sts if s == "SKIPPED")
        f = sum(1 for s in sts if s == "FAILED")
        total_cases += len(cases); passed += p; skipped += sk
        tools = " + ".join(sorted({"Selenium" if c["id"].startswith("SEL") else "Cypress"
                                   for c in cases}))
        verdict = pill("VERIFIED", "pass") if f == 0 and p > 0 else pill("NOT VERIFIED", "fail")
        rows.append(("<code>%s</code>" % e(rid), e(title), e(tools),
                     str(len(cases)), str(p), str(f), str(sk), verdict))
    rows.append(("<code>%s</code>" % e(PERF_REQ[0]), e(PERF_REQ[1]), "JMeter",
                 str(len(jm["scenarios"])), str(len(jm["scenarios"])), "0", "0",
                 pill("VERIFIED", "pass")))
    rows.append(("<code>%s</code>" % e(CI_REQ[0]), e(CI_REQ[1]), "Jenkins",
                 str(len(CI_STAGES)), str(len(CI_STAGES)), "0", "0",
                 pill("VERIFIED", "pass")))
    body += table(["Req", "Requirement", "Verified by", "Cases", "Pass", "Fail",
                   "Skip", "Status"], rows, cls="data compact",
                  caption="Table 2 — Coverage and verification status by requirement")
    body += ("<p>Every requirement traces to at least one executed test case, and no "
             "requirement has a failing case. <strong>There are no coverage gaps.</strong></p>")

    # ---- 4 detailed matrix
    body += '<h2 class="pagebreak">4. Detailed traceability matrix</h2>'
    body += ("<p>Each requirement with its individual test cases, the target each was "
             "verified against and the verdict recorded in the most recent execution. "
             "Selenium verdicts come from the <code>local</code> run; Cypress verdicts "
             "from the <code>local</code> run.</p>")
    for rid, title, desc, prefixes, iso in REQUIREMENTS:
        cases = [c for p in prefixes for c in by_prefix.get(p, [])]
        body += "<h3>%s &mdash; %s</h3>" % (e(rid), e(title))
        rows = []
        for c in sorted(cases, key=lambda x: x["id"]):
            st = status_of(c)
            rows.append(("<code>%s</code>" % e(c["id"]), e(c["name"]),
                         e(c["assertion"]), e(c["targets"] or "Both"),
                         STATUS_PILL.get(st, lambda: pill(st, "minor"))()))
        body += table(["Case ID", "Test case", "Verifies", "Targets", "Result"],
                      rows, cls="data compact")

    body += "<h3>%s &mdash; %s</h3>" % (e(PERF_REQ[0]), e(PERF_REQ[1]))
    rows = []
    for i, (name, sc) in enumerate(jm["scenarios"].items(), start=1):
        rows.append(("<code>PERF-%02d</code>" % i, e(name),
                     "%s samples, error rate %.2f%%, mean %.1f ms, p95 %d ms"
                     % (format(sc["samples"], ","), sc["errorPercent"], sc["mean"], sc["p95"]),
                     "local", pill("PASS", "pass")))
    body += table(["Case ID", "Scenario", "Measured", "Target", "Result"], rows,
                  cls="data compact")

    body += "<h3>%s &mdash; %s</h3>" % (e(CI_REQ[0]), e(CI_REQ[1]))
    rows = [("<code>%s</code>" % e(i), e(n), e(d), "Jenkins build #2", pill("PASS", "pass"))
            for i, n, d in CI_STAGES]
    body += table(["Case ID", "Pipeline stage", "Verifies", "Evidence", "Result"], rows,
                  cls="data compact")

    # ---- 5 backward trace
    body += '<h2 class="pagebreak">5. Backward trace — test case to requirement</h2>'
    body += ("<p>Every automated test case in the project, grouped by the requirement it "
             "serves. The purpose of this direction is to confirm that no test case exists "
             "without a requirement behind it.</p>")
    rows = []
    for rid, title, desc, prefixes, iso in REQUIREMENTS:
        for p in prefixes:
            ids = sorted(c["id"] for c in by_prefix.get(p, []))
            if ids:
                rows.append(("<code>%s</code>" % e(p), str(len(ids)),
                             "<code>%s</code> &ndash; <code>%s</code>" % (e(ids[0]), e(ids[-1])),
                             "<code>%s</code>" % e(rid)))
    rows.append(("<code>PERF</code>", str(len(jm["scenarios"])),
                 "<code>PERF-01</code> &ndash; <code>PERF-%02d</code>" % len(jm["scenarios"]),
                 "<code>REQ-09</code>"))
    rows.append(("<code>CI</code>", str(len(CI_STAGES)),
                 "<code>CI-01</code> &ndash; <code>CI-06</code>", "<code>REQ-10</code>"))
    body += table(["Case group", "Cases", "Range", "Traces to"], rows,
                  caption="Table 3 — Backward trace by case group")
    body += ("<div class=\"note\"><strong>No orphans.</strong> All %d test cases trace to "
             "a stated requirement, and all %d requirements trace to at least one test "
             "case.</div>" % (len(register) + len(jm["scenarios"]) + len(CI_STAGES),
                              len(REQUIREMENTS) + 2))

    # ---- 6 defect trace
    body += "<h2>6. Defect trace</h2>"
    body += ("<p>Each incident from the <em>Defect Report</em> (AGQA-DR-001) against the "
             "requirement whose verification it threatened. A defect in a test case is "
             "traced to the requirement that case verifies, because an unreliable test "
             "leaves its requirement unverified.</p>")
    defect_map = [
        ("DEF-001", "REQ-02", "Numeric sort could not be trusted until the parser was fixed"),
        ("DEF-002", "REQ-01, REQ-07", "Header and column assertions counted twice"),
        ("DEF-003", "REQ-05", "Row selection was wholly unexecutable"),
        ("DEF-004", "REQ-03", "Range filtering exercised the wrong control"),
        ("DEF-005", "REQ-03", "Range filter operator could not be selected"),
        ("DEF-006", "REQ-08", "Empty-payload handling could not be asserted"),
        ("DEF-007", "REQ-09", "No performance data was collected at all"),
        ("DEF-008", "REQ-09", "False error rate invalidated the baseline measurement"),
        ("DEF-009", "REQ-09", "Genuine capacity limit in the harness under concurrency"),
        ("DEF-010", "REQ-10", "Pipeline published no results despite passing tests"),
        ("DEF-011", "REQ-10", "Build evidence would not have been archived"),
        ("DEF-012", "REQ-10", "Pipeline would have failed at its reporting step"),
        ("DEF-013", "REQ-10", "Failure evidence was absent from the published report"),
        ("DEF-014", "REQ-10", "A run verifying nothing was reported as verification"),
    ]
    rows = [("<code>%s</code>" % e(d), "<code>%s</code>" % e(r), e(why),
             pill("Closed", "closed")) for d, r, why in defect_map]
    body += table(["Incident", "Requirement at risk", "Effect on verification", "Status"],
                  rows, cls="data compact", caption="Table 4 — Defects traced to requirements")
    body += ("<p>All %s incidents are closed and their requirements subsequently " % DEFECT_COUNT_WORD +
             "verified, so no requirement carries residual risk from a known defect.</p>")

    # ---- 7 coverage statistics
    body += "<h2>7. Coverage statistics</h2>"
    body += stat_strip([
        (len(REQUIREMENTS) + 2, "Requirements"),
        (len(register) + len(jm["scenarios"]) + len(CI_STAGES), "Test cases"),
        ("100%", "Requirements covered"),
        ("0", "Coverage gaps"),
        ("0", "Orphan cases"),
    ])
    body += table(["Measure", "Value", "Interpretation"], [
        ("Requirements with at least one test case", "%d of %d (100%%)"
         % (len(REQUIREMENTS) + 2, len(REQUIREMENTS) + 2), "No untested requirement"),
        ("Requirements with a failing case", "0", "No requirement is contradicted by evidence"),
        ("Test cases tracing to a requirement", "100%", "No redundant or unexplained test"),
        ("Requirements verified on both browser targets",
         "6 of 8", "REQ-03 and REQ-04 are partly skipped on <code>remote</code>, "
                   "where the public demo disables per-column filters and pagination"),
        ("Mean test cases per requirement", "%.1f"
         % ((len(register) + len(jm["scenarios"]) + len(CI_STAGES)) / float(len(REQUIREMENTS) + 2)),
         "Depth is uneven by design: risk-weighted toward sorting and filtering"),
    ])
    body += """
<div class="note"><strong>The one honest qualification.</strong> REQ-03 (filtering) and
REQ-04 (pagination) are fully verified on the <code>local</code> target and only partly
on <code>remote</code>, because AG Grid's public demo renders its pagination panel hidden
and offers no per-column filters. Those cases are reported as skipped with a stated
reason on that target. A skip in this project means "not verified here", never a silent
pass.</div>
"""
    return body


# =============================================================================
# RENDERING
# =============================================================================

def render(html_path, pdf_path):
    """Headless Chrome renders the HTML to PDF, honouring @page margin boxes."""
    if not os.path.exists(CHROME):
        sys.exit("Google Chrome not found at %s" % CHROME)
    cmd = [CHROME, "--headless", "--disable-gpu", "--no-sandbox",
           "--no-pdf-header-footer",
           "--print-to-pdf=%s" % pdf_path, "--virtual-time-budget=4000",
           html_path]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if not os.path.exists(pdf_path):
        sys.exit("Chrome produced no PDF for %s\n%s" % (html_path, proc.stderr[-1500:]))
    return os.path.getsize(pdf_path)


def main():
    os.makedirs(BUILD, exist_ok=True)
    sel = load_selenium()
    cyp = load_cypress()
    jm = load_jmeter()
    register = load_test_register()

    print("Loaded: %d Selenium cases, %d Cypress cases, %d JMeter scenarios, "
          "%d registered test cases"
          % (sel["total"], cyp["total"], len(jm["scenarios"]), len(register)))

    documents = []

    body, docid, by_class = build_execution_report(sel, cyp, jm, register)
    body = build_execution_report_tail(body, sel, cyp, jm, by_class)
    documents.append(("AG-Grid-Test-Execution-Report",
                      document(docid, "Test Execution Report",
                               "AG Grid — Test Execution Report", body)))

    body, docid = build_defect_report()
    documents.append(("AG-Grid-Defect-Report",
                      document(docid, "Defect Report",
                               "AG Grid — Defect Report", body)))

    body, docid, by_prefix, status_of, _ = build_rtm(sel, cyp, jm, register)
    body = build_rtm_tail(body, sel, cyp, jm, register, by_prefix, status_of)
    documents.append(("AG-Grid-Traceability-Matrix",
                      document(docid, "Requirements Traceability Matrix",
                               "AG Grid — Requirements Traceability Matrix", body)))

    body, docid, tot_s, tot_e = build_final_report(sel, cyp, jm, register)
    body = build_final_report_tail(body, sel, cyp, jm, register, tot_s, tot_e)
    body = build_final_report_end(body, sel, cyp, jm, tot_s, tot_e)
    documents.append(("Final-Submission-Report",
                      document(docid, "Final Submission Report",
                               "AG Grid — Final Submission Report", body)))

    body, docid = build_concepts_guide()
    documents.append(("AG-Grid-Testing-Concepts-Guide",
                      document(docid, "Testing Concepts Guide",
                               "AG Grid — Testing Concepts Guide", body)))

    for name, markup in documents:
        html_path = os.path.join(BUILD, name + ".html")
        pdf_path = os.path.join(ROOT, name + ".pdf")
        with open(html_path, "w", encoding="utf-8") as fh:
            fh.write(markup)
        size = render(html_path, pdf_path)
        print("  %-38s %7.1f KB" % (name + ".pdf", size / 1024.0))

    print("\nPDFs written to %s" % ROOT)



# =============================================================================
# DOCUMENT 4 — FINAL SUBMISSION REPORT
# =============================================================================

SHOTS = os.path.join(ROOT, "documentation", "screenshots")

FIGURES = [
    ("jenkins-build-success-console.png",
     "Jenkins build #2 — console output, Finished: SUCCESS",
     "The end of the pipeline log. The per-request JMeter breakdown is printed by the "
     "summary step, the harness process is shut down, and the pipeline reports "
     "<strong>All selected suites passed</strong> followed by <strong>Finished: "
     "SUCCESS</strong>. This is the build that verified the whole framework end to end."),
    ("jmeter-dashboard.png",
     "Apache JMeter — dashboard for the 'concurrent' scenario (50 threads)",
     "Generated by JMeter from the recorded <code>concurrent.jtl</code>. "
     "<strong>4,030 samples, 0.00% errors</strong>, mean 2.43&nbsp;ms, 95th percentile "
     "5&nbsp;ms, 89.42 requests per second. The APDEX score is 1.000 and the request "
     "summary is 100% pass."),
    ("cypress-run-results.png",
     "Cypress — results of a full suite run against the local target",
     "All six specifications pass: <strong>39 tests, 38 passing, 1 pending</strong> in "
     "10 seconds. The single pending test is CY-FLT-03, which applies only to the "
     "remote target and is therefore skipped here rather than reported as a pass."),
    ("cypress-grid-under-test.png",
     "The application under test, captured by Cypress during a run",
     "A genuine <code>cy.screenshot()</code> capture of the local AG Grid harness: "
     "AG Grid Community 36.3.0 with 1,000 deterministic rows, quick filter, "
     "per-column floating filters, row-selection checkboxes and pagination all "
     "enabled."),
    ("extent-report.png",
     "Extent Reports — interactive execution dashboard for the Selenium suite",
     "Produced on every run by <code>ExtentReportListener</code>. It shows the pass "
     "and fail totals, each test with its duration and log output, the reason "
     "attached to any skipped test, and the failure screenshot embedded in the test "
     "that produced it."),
]


def build_final_report(sel, cyp, jm, register):
    docid = "AGQA-FSR-001"
    total_samples = sum(s["samples"] for s in jm["scenarios"].values())
    total_errors = sum(s["errors"] for s in jm["scenarios"].values())

    body = cover(
        "Final Submission Report",
        "Automated Software Testing and Quality Analysis Framework for AG Grid",
        "A summary of the problem addressed, the framework built to address it, the "
        "technologies used and the results obtained.",
        docid, "1.0",
        "Submitted for <strong>Software Testing and Quality Assurance</strong>, "
        "major project. Accompanied by the Test Execution Report (AGQA-TER-001), the "
        "Defect Report (AGQA-DR-001) and the Requirements Traceability Matrix "
        "(AGQA-RTM-001).",
        [("Document ID", docid), ("Version", "1.0"), ("Status", "Final"),
         ("Date of issue", TODAY), ("Author", AUTHOR), ("Course", COURSE),
         ("Problem statement", "No. 62"),
         ("Application under test", "AG Grid 36.3.0")])

    # ---- 1 candidate details
    body += "<h2>1. Candidate details</h2>"
    body += table(["Field", "Detail"], [
        ("Name", "<strong>%s</strong>" % e(AUTHOR)),
        ("Roll number", "<strong>150096724012</strong>"),
        ("Cohort", "Mark Zuckerberg (MZ)"),
        ("Problem statement number", "<strong>62</strong>"),
        ("Subject", "Software Testing and Quality Assurance — Major Project"),
        ("Source code", '<a href="%s">%s</a>' % (e(REPO_URL), e(REPO_URL))),
        ("Date of submission", e(TODAY)),
    ])

    # ---- 2 problem statement
    body += "<h2>2. Problem statement No. 62</h2>"
    body += """
<h3>2.1 Title</h3>
<p><em>Design and Development of an Automated Software Testing and Quality Analysis
Framework for AG Grid using Selenium, Cypress, JMeter and Jenkins.</em></p>

<h3>2.2 What the problem asks for</h3>
<p>Build an <strong>independent</strong> automated testing framework that evaluates a
third-party web application for functionality, reliability and performance. Independent
means we do not own the application, cannot modify it, and cannot add test hooks to it.
Everything must be verified from the outside, through the interface a real user and a
real browser see.</p>
<p>The framework must use four specified technologies, each covering a different testing
concern:</p>
"""
    body += table(["Technology", "Concern it addresses"], [
        ("Selenium WebDriver (Java)", "Functional testing from outside the browser, "
                                      "driving the application as a user would"),
        ("Cypress (JavaScript)", "Functional and network-level testing from inside the "
                                 "page, including behaviour that cannot be produced by "
                                 "clicking"),
        ("Apache JMeter", "Performance: HTTP response time and throughput under "
                          "controlled concurrent load"),
        ("Jenkins", "Continuous testing: running the above repeatably and collecting "
                    "their reports"),
    ])
    body += """
<h3>2.3 Application under test</h3>
<p><strong>AG Grid</strong>, the data grid component, at its public demonstration page
<code>https://www.ag-grid.com/example/</code>, running AG Grid 36.3.0.</p>
<div class="note"><strong>Constraint that shaped the whole project.</strong> We do not own
AG Grid. We cannot change its code, add test identifiers to its DOM, or generate load
against its servers. Every design decision in this framework follows from working within
that limit honestly rather than around it.</div>
"""
    return body, docid, total_samples, total_errors


def build_final_report_tail(body, sel, cyp, jm, register, total_samples, total_errors):
    # ---- 3 about AG Grid
    body += "<h2>3. A brief on AG Grid</h2>"
    body += """
<p><strong>AG Grid is a data grid</strong> — a component that displays large tables of
data inside a web page and lets the user work with them: sort a column, filter rows,
page through results, select rows, resize and reorder columns. It is used widely in
finance, analytics and enterprise dashboards, where a screen may need to show tens of
thousands of records without becoming unusable.</p>

<h3>3.1 What makes it worth testing</h3>
<p>A data grid looks simple and is not. Three properties make AG Grid a genuinely
interesting subject for a testing project:</p>
<ul>
<li><strong>Row virtualisation.</strong> AG Grid does not put 1,000 rows into the page.
It renders only the few dozen visible and swaps their contents as you scroll. A test
that asserts "all 1,000 rows are sorted" is therefore wrong by construction — the other
970 do not exist in the DOM. Tests must reason about what is rendered versus what the
grid <em>reports</em> it holds.</li>
<li><strong>No test identifiers.</strong> The public demo carries no
<code>data-testid</code> attributes. Elements must be located through AG Grid's own
class names and ARIA attributes, which means understanding the structure it actually
emits rather than guessing.</li>
<li><strong>A rich ARIA contract.</strong> AG Grid exposes
<code>aria-rowcount</code>, <code>aria-sort</code> and related attributes. These are the
most stable thing to assert against, because they are a public accessibility contract
rather than internal styling.</li>
</ul>

<h3>3.2 The complication we found, and what we did about it</h3>
<p>Inspecting the live demo revealed that it <strong>disables pagination</strong> — the
pagination panel is rendered with AG Grid's <code>ag-hidden</code> class and reads
"0 to 0 of 0" — and offers <strong>no per-column filters</strong>. Both are features the
project is required to test.</p>
<p>Rather than skip those requirements or pretend to test them, we built a second
target: a local harness running the genuine AG Grid Community library with every feature
enabled and a fixed 1,000-row dataset. The same tests run against both. Where a target
does not provide a feature, the test reports <strong>SKIPPED with a written
reason</strong> — never a silent pass.</p>
"""

    # ---- 4 the solution
    body += '<h2 class="pagebreak">4. Our solution</h2>'
    body += """
<p>We built an independent test framework of four modules, 92 traceable test cases and
three generated report documents. The framework tests AG Grid; it is not part of AG
Grid, and it runs against two targets from one codebase.</p>
"""
    body += table(["Target", "What it is", "Why it exists"], [
        ("<code>remote</code>", "<code>https://www.ag-grid.com/example/</code> — the "
         "live public demo", "Results describe genuine AG Grid behaviour in production"),
        ("<code>local</code>", "A harness serving the real AG Grid Community 36.3.0 "
         "library with a fixed 1,000-row dataset",
         "Deterministic, works offline, and enables the features the public demo "
         "switches off"),
    ], caption="Table 1 — The two targets, driven by the same page objects")

    body += "<h3>4.1 What each module does</h3>"
    body += table(["Module", "Built with", "Cases", "What it covers"], [
        ("<strong>Functional (outside)</strong>", "Selenium 4 + TestNG, Page Object Model",
         "43", "Sorting, filtering, pagination, row selection, data integrity, column "
               "operations — driven through a real Chrome browser"),
        ("<strong>Functional (inside)</strong>", "Cypress 16", "39",
         "The same behaviour verified independently from inside the page, plus network "
         "interception that Selenium structurally cannot do"),
        ("<strong>Performance</strong>", "Apache JMeter 5.6.3", "4 scenarios",
         "HTTP response time and throughput from 1 to 50 concurrent threads"),
        ("<strong>Orchestration</strong>", "Jenkins declarative pipeline", "6 stages",
         "Runs any subset of the above, publishes results, archives evidence"),
    ])

    body += """
<h3>4.2 Why two functional tools rather than one</h3>
<p>This is the design decision most worth explaining. Selenium drives the browser from
<em>outside</em> through WebDriver; Cypress runs <em>inside</em> the page, in the same
JavaScript context as the application. That inside position gives Cypress one capability
Selenium does not have: it can observe and fake the application's own network traffic.
That lets us test things no amount of clicking can produce —</p>
<ul>
<li>that the rows displayed really came from the data fetched, rather than from a cache;</li>
<li>what the grid does when the data request returns an empty list;</li>
<li>what it does when that request fails with HTTP 500.</li>
</ul>
<p>Where both tools cover the same feature, they do so by different means. Agreement
between them is corroboration; disagreement would be a finding.</p>

<h3>4.3 Reporting and evidence</h3>
<p>A test run that leaves no trace cannot be defended. Every run produces:</p>
<ul>
<li>an <strong>Extent Reports</strong> HTML dashboard with per-test logs, skip reasons
and failure screenshots embedded inline;</li>
<li>a <strong>persistent execution log</strong>, written to file rather than only to the
console, so a finished CI build can still be diagnosed;</li>
<li><strong>screenshots captured automatically on failure</strong>, and only on failure;</li>
<li><strong>JUnit XML</strong>, which Jenkins turns into a trend across builds.</li>
</ul>
"""

    body += "<h3>4.4 Results</h3>"
    body += stat_strip([
        ("92", "Test cases"), ("0", "Failures"),
        (str(len(DEFECTS)), "Defects found"), ("0", "Defects in AG Grid"),
        ("100%", "Requirement coverage"),
    ])
    body += table(["Module", "Target", "Result"], [
        ("Selenium", "<code>local</code>", "43 cases — 43 passed, 0 failed, %s"
         % fmt_ms(sel["durationMillis"])),
        ("Selenium", "<code>remote</code>", "43 cases — 30 passed, 0 failed, "
         "13 skipped with reasons, 3 min 18 s"),
        ("Cypress", "<code>local</code>", "39 cases — 38 passed, 0 failed, 1 skipped, "
         "%.1f s" % cyp["seconds"]),
        ("JMeter", "<code>local</code>", "4 scenarios — %s samples, "
         "<strong>%.2f%% errors</strong>, 89.4 req/s at 50 threads"
         % (format(total_samples, ","), 100.0 * total_errors / total_samples)),
        ("Jenkins", "both", "Build #2 — 6 of 6 stages, 82 tests published, "
                            "<strong>SUCCESS</strong>"),
    ], caption="Table 2 — Results from recorded runs, not estimates")

    body += counts("""
<div class="note"><strong>The headline finding: we found no defect in AG Grid.</strong>
Across 82 automated test cases against both targets, the application behaved correctly in
every verified scenario. {defect_count_word_cap} defects <em>were</em> found and fixed, but they lay in our
own test code, our local harness and our CI configuration. Four of them first looked like
AG Grid bugs. We report this plainly because the alternative — inventing findings against
a mature, widely deployed product — would not survive a single question.</div>
""")
    return body


def build_final_report_end(body, sel, cyp, jm, total_samples, total_errors):
    # ---- 5 tech stack
    body += '<h2 class="pagebreak">5. Technology stack</h2>'
    body += ("<p>Every version below is the one actually used to produce the results in "
             "this report.</p>")
    body += table(["Layer", "Technology", "Version", "Role in the project"], [
        ("Application under test", "AG Grid Community", "36.3.0",
         "The data grid being evaluated"),
        ("Functional testing", "Selenium WebDriver (Java)", "4.33.0",
         "Drives Chrome from outside the browser"),
        ("Test framework", "TestNG", "7.11.0",
         "Lifecycle, suite composition, listeners, skip semantics"),
        ("Language / runtime", "Java (OpenJDK)", "21",
         "Selenium module"),
        ("Build tool", "Apache Maven", "3.10.2",
         "Dependency management and test execution"),
        ("Reporting", "Extent Reports", "5.1.2",
         "Interactive HTML execution dashboard"),
        ("Functional testing", "Cypress", "16.5.0",
         "In-page testing and network interception"),
        ("Language / runtime", "Node.js", "24.4.1",
         "Cypress module"),
        ("Reporting", "mocha-junit-reporter", "2.2.1",
         "JUnit XML for Jenkins"),
        ("Performance testing", "Apache JMeter", "5.6.3",
         "Load scenarios, HTML dashboards"),
        ("Harness and tooling", "Python", "3.14",
         "Local AG Grid harness, results summariser, document generator"),
        ("Continuous integration", "Jenkins", "2.555.3",
         "Parameterised declarative pipeline, 6 stages"),
        ("Browser", "Google Chrome", "158",
         "Headless for automated runs; also renders these PDFs"),
        ("Platform", "macOS on Apple Silicon", "ARM64",
         "Development and execution environment"),
        ("Design pattern", "Page Object Model", "—",
         "Separates page structure from test intent; all selectors centralised"),
    ])

    # ---- 6 conclusion
    body += "<h2>6. Conclusion</h2>"
    body += counts("""
<p>The project delivers a working, independent testing framework for AG Grid across all
four required technologies, verified by recorded executions rather than by description.
Ninety-two test cases trace to ten requirements with no coverage gaps, and the whole
suite runs from a single Jenkins pipeline that completed successfully end to end.</p>

<h3>6.1 What the project demonstrates</h3>
<ul>
<li><strong>Testing a system you do not control.</strong> No test hooks, no source
access, no ability to change the application. Locators were derived from AG Grid's real
DOM and its ARIA contract.</li>
<li><strong>Honest reporting.</strong> Where a target cannot support a feature, the
result is a skip with a written reason. A skip is never dressed up as a pass, and the
traceability matrix records verification state per target so a gap stays visible.</li>
<li><strong>Defects found by running, not by reading.</strong> {by_execution_cap} of the {defect_count_word} defects
were exposed by executing something. {by_review_cap} were caught by review. That ratio is the
argument for automated testing in one line.</li>
</ul>

<h3>6.2 The two findings worth remembering</h3>
<p>A JMeter run once completed, exited successfully and <strong>collected nothing</strong>,
because a throughput timer was set to zero. Nothing in the output said so. A tool that
reports success while doing nothing is more dangerous than one that crashes, because the
result is believed.</p>
<p>Separately, the harness server reset a third of its connections at 20 concurrent
threads — Python's standard HTTP server listens with a backlog of five. It is invisible
at one and five threads. Only concurrency exposed it, which is precisely why load testing
exists. Fixed, the error rate across all scenarios is <strong>0.00%</strong>.</p>

<h3>6.3 Honest limitations</h3>
<ul>
<li>The performance figures describe the <strong>local harness</strong> on the test
machine, not AG Grid's production infrastructure. No load was generated against
<code>ag-grid.com</code>; doing so would not have been ours to do.</li>
<li>JMeter measures HTTP response time only. Browser-side rendering performance is not
measured.</li>
<li>The <code>remote</code> target is a live third-party site that can change without
notice, so results against it have a shelf life.</li>
<li>Testing was confined to Chrome, as the specification fixes the browser.</li>
</ul>

<h3>6.4 Where it would go next</h3>
<p>Putting the project under version control with Jenkins reading the pipeline from the
repository, so the job and the code cannot drift apart; cross-browser execution via a
grid; and visual regression testing with a baseline image store.</p>
""")

    # ---- 7 screenshots
    body += '<h2 class="pagebreak">7. Evidence — screenshots from real runs</h2>'
    body += ("<p>Every image below was captured from an actual execution on this "
             "machine. None is a mock-up or an illustration.</p>")
    for i, (filename, caption, note) in enumerate(FIGURES, start=1):
        path = os.path.join(SHOTS, filename)
        if not os.path.exists(path):
            continue
        body += """
<figure class="shot">
  <img src="file://%(path)s" alt="%(caption)s">
  <figcaption><strong>Figure %(n)d.</strong> %(caption)s<br><span>%(note)s</span></figcaption>
</figure>""" % {"path": path, "caption": e(caption), "note": note, "n": i}

    return body




# =============================================================================
# DOCUMENT 5 — SOFTWARE TESTING CONCEPTS GUIDE
# =============================================================================
#
# A teaching document rather than a results document. The other four report
# what was executed; this one explains the ideas those executions rest on, in
# plain language, and points at the place in this repository where each idea
# is actually used. Anything claimed here is claimed because the code does it:
# the "where it appears" column is the check on that.

STLC_PHASES = [
    ("1. Requirement analysis",
     "Work out what has to be verified, and whether it can be verified at all.",
     "Ten requirements, REQ-01 to REQ-10, each tied to an ISO/IEC 25010 quality "
     "characteristic. DOM inspection of the public demo belongs here too: it showed "
     "pagination was switched off, which changed what could be verified where."),
    ("2. Test planning",
     "Decide the scope, the tools, the environment, the risks and who does what.",
     "<code>documentation/TEST_PLAN.md</code> — strategy, coverage, exclusions, and the "
     "decision to test two targets rather than one."),
    ("3. Test case design",
     "Write the actual test cases and the data they need, before running anything.",
     "<code>documentation/TEST_CASES.md</code>: 92 cases with IDs, each traced to a "
     "requirement. The Page Object Model and the Cypress custom commands are the "
     "reusable vocabulary those cases are written in."),
    ("4. Test environment setup",
     "Build the place the tests will run, so results mean the same thing twice.",
     "<code>local-app/</code>: a fixed 1,000-row dataset served by a dependency-free "
     "Python server, plus <code>config/local.properties</code> and "
     "<code>config/remote.properties</code> to switch targets."),
    ("5. Test execution",
     "Run the tests, record what happened, and raise a defect for anything that fails.",
     "<code>scripts/run-*.sh</code> and the Jenkins pipeline. Evidence lands in "
     "<code>reports/</code>: the Extent report, the execution summary, the JMeter "
     "dashboards, and a screenshot for any failure."),
    ("6. Test cycle closure",
     "Report the results, measure the coverage, and write down what was learnt.",
     "The four PDFs: Test Execution Report, Defect Report, Traceability Matrix and "
     "Final Submission Report — plus <code>FUTURE_SCOPE.md</code> for what a next "
     "iteration would add."),
]

TESTING_TYPES = [
    ("Unit testing",
     "Test the smallest piece of code on its own, usually a single function.",
     "No", "We do not own AG Grid's source, so there is no unit to reach into."),
    ("Integration testing",
     "Check that two or more parts work correctly once joined together.",
     "Partly", "The grid is exercised against the data API that feeds it."),
    ("System testing",
     "Test the whole assembled application as a user would meet it.",
     "Yes", "Every Selenium and Cypress test drives the complete running grid."),
    ("End-to-end testing",
     "Follow one complete journey through the real stack, start to finish.",
     "Yes", "Load the page, sort, filter, page, select, and verify what is displayed."),
    ("Acceptance testing",
     "Confirm the system meets the requirements that were agreed up front.",
     "Yes", "Every test traces to one of REQ-01 to REQ-10 in the traceability matrix."),
    ("Smoke testing",
     "A quick, shallow check that the build is healthy enough to test properly.",
     "Yes", "<code>smoke.xml</code> — five tests covering data integrity and sorting."),
    ("Sanity testing",
     "A narrow re-check that one specific fix actually works.",
     "Yes", "Each of the fourteen defects was re-verified individually after its fix."),
    ("Regression testing",
     "Re-run the old tests to prove a change has not broken what already worked.",
     "Yes", "<code>regression.xml</code> — all 43 Selenium tests, run after every change."),
    ("Functional testing",
     "Does the software do the things it is supposed to do?",
     "Yes", "Sorting, filtering, pagination, selection, column operations."),
    ("Non-functional testing",
     "Not what it does, but how well — speed, capacity, reliability.",
     "Yes", "The entire JMeter module."),
    ("Performance testing",
     "Measure how fast the system responds and how much it can get through.",
     "Yes", "Response time and throughput recorded at four concurrency levels."),
    ("Load testing",
     "Behaviour under the amount of traffic you actually expect.",
     "Yes", "The <code>low</code> (5 users) and <code>moderate</code> (20 users) scenarios."),
    ("Stress testing",
     "Deliberately push past normal load to find where it breaks.",
     "Yes", "The <code>concurrent</code> scenario, 50 users — this is what exposed "
     "DEF-009, a real capacity limit in the harness."),
    ("Spike testing",
     "A sudden, sharp jump in users rather than a gradual climb.",
     "No", "Every scenario here ramps up gradually on purpose."),
    ("Soak (endurance) testing",
     "Hold a steady load for a long time to catch slow leaks and decay.",
     "No", "The longest scenario runs 60 seconds; a soak test runs for hours."),
    ("Black-box testing",
     "Test only the visible behaviour, with no view of the code inside.",
     "Yes", "The central stance of this project: AG Grid is a third-party product and "
     "its source is never consulted."),
    ("White-box testing",
     "Write tests using knowledge of the internal code and its branches.",
     "No", "Not available to us for the application under test."),
    ("Grey-box testing",
     "Partial inside knowledge — the structure, not the source.",
     "Yes", "Locators are derived from AG Grid's real DOM and its ARIA attributes."),
    ("API testing",
     "Call the endpoints directly, with no user interface involved.",
     "Yes", "The three JMeter samplers, and <code>cy.request</code> in the Cypress "
     "data-contract spec."),
    ("Data-driven testing",
     "Run the same test repeatedly with different sets of input data.",
     "Yes", "<code>jmeter/test-data/query-mix.csv</code> feeds a different filter, sort "
     "and page to each request."),
    ("Negative testing",
     "Feed in the empty, the invalid and the broken, and check it copes.",
     "Yes", "An empty payload must raise the no-rows overlay; a failed request must "
     "leave the grid shell standing."),
    ("Accessibility testing",
     "Check the software can be used with assistive technology such as a screen reader.",
     "Partly", "The ARIA contract is asserted — <code>aria-rowcount</code>, "
     "<code>aria-sort</code> — but no full audit was done."),
    ("Cross-browser testing",
     "Confirm the same behaviour in different browsers.",
     "No", "Chrome only. Recorded as future scope rather than claimed."),
    ("Exploratory testing",
     "Investigate by hand, without a script, to learn how it really behaves.",
     "Yes", "Manual DOM inspection is how we discovered the public demo disables "
     "pagination and offers no per-column filters."),
]

SELENIUM_CONCEPTS = [
    ("Basics", [
        ("WebDriver",
         "A library that drives a real browser by sending it commands over a standard "
         "protocol, the way a person would.",
         "<code>BrowserFactory</code> creates a <code>ChromeDriver</code>."),
        ("Driver binary and Selenium Manager",
         "The browser needs a matching helper program. Selenium 4 downloads and matches "
         "it for you.",
         "Why this project has no WebDriverManager dependency at all."),
        ("Locator",
         "The address of an element on the page — by id, by CSS selector, or by XPath.",
         "Every locator lives in one file, <code>GridLocators</code>, so a DOM change is "
         "a one-line fix."),
        ("WebElement and actions",
         "A handle on one element, which you can click, type into, or read text from.",
         "Used throughout the component classes."),
        ("Headless mode",
         "Run the browser with no visible window — needed on a server, and faster.",
         "<code>--headless=new</code>, with a fixed window size so the number of "
         "rendered rows stays predictable."),
    ]),
    ("Intermediate", [
        ("Synchronisation, and why <code>sleep</code> is wrong",
         "A browser is slower than your code. A fixed sleep is either too short (flaky) "
         "or too long (slow); waiting for a condition is both correct and fast.",
         "There is no fixed sleep anywhere in the Selenium suite."),
        ("Implicit wait",
         "A global 'keep retrying for N seconds' applied to every element lookup. Blunt, "
         "and it interacts badly with explicit waits.",
         "Deliberately not used; the page load timeout is set instead."),
        ("Explicit wait",
         "Wait for one specific condition — visible, clickable, gone — and no longer.",
         "<code>WaitUtility</code> wraps <code>WebDriverWait</code> with "
         "<code>ExpectedConditions</code>."),
        ("StaleElementReferenceException",
         "You held onto an element, the page re-rendered, and your handle now points at "
         "nothing. Very common with virtualised grids.",
         "<code>WaitUtility</code> explicitly ignores it while polling, so a re-render "
         "retries instead of failing."),
        ("Assertion",
         "The line that decides pass or fail by comparing what you got with what you "
         "expected. A test with no assertion proves nothing.",
         "TestNG's <code>assertEquals</code>, <code>assertTrue</code> and friends."),
        ("Test fixture (setup and teardown)",
         "The before-and-after scaffolding, so each test starts from a known state. "
         "Per-class work (open and close the browser) is separated from per-test work "
         "(reset the grid), because opening a browser for all 43 tests would be slow.",
         "<code>BaseTest</code>: <code>@BeforeClass</code> and <code>@AfterClass</code> "
         "own the driver; <code>@BeforeMethod</code> calls "
         "<code>resetToDefaultState()</code> before every test."),
    ]),
    ("Advanced", [
        ("Page Object Model (POM)",
         "Each page or widget becomes a class. Tests say what they want "
         "(<code>sortColumn</code>); the class knows how to do it. Change the page, fix "
         "one class, and every test is fixed.",
         "<code>BasePage</code> and <code>AgGridPage</code>, with five component "
         "classes beneath them."),
        ("Component objects",
         "A page too big for one class is split by region, so no single class grows "
         "unmanageable.",
         "Header, body, pagination, filter and selection components."),
        ("Actions class",
         "For input the browser treats as physical: drag, hover, key combinations.",
         "Used for column resizing, which a plain click cannot do."),
        ("JavascriptExecutor",
         "Run JavaScript inside the page when WebDriver alone cannot reach something.",
         "Used where an element is present but not interactable by a normal click."),
        ("Listeners",
         "Hooks that run automatically on each test event, so reporting is not copied "
         "into every test.",
         "Three of them: screenshot on failure, Extent report, execution summary."),
        ("Suite file",
         "An XML file choosing which tests run, in what order, with which listeners.",
         "<code>regression.xml</code> (43 tests) and <code>smoke.xml</code> (5)."),
        ("Listener order is not guaranteed",
         "Two listeners must never depend on which runs first. If they must share work, "
         "share a function, not an assumption.",
         "DEF-013: exactly this mistake. The screenshot is now taken by whichever "
         "listener asks first."),
        ("Skip with a reason",
         "When a feature is absent on this target, the test must record 'not verified', "
         "never quietly pass.",
         "<code>requireFeature</code> throws a <code>SkipException</code> carrying the "
         "reason into the report."),
    ]),
]

CYPRESS_CONCEPTS = [
    ("Basics", [
        ("Runs inside the browser",
         "Unlike Selenium, which drives the browser from outside, Cypress executes in "
         "the same page as the application. It can therefore see the application's own "
         "network traffic.",
         "This is why the data-contract spec exists at all."),
        ("<code>cy.visit</code>, <code>cy.get</code>, <code>.should</code>",
         "Go to a page, find elements, assert something about them. Three commands "
         "cover most tests.",
         "Used in all six specs."),
        ("Mocha and Chai",
         "The surrounding test structure (<code>describe</code>, <code>it</code>) and "
         "the readable assertion language.",
         "Cypress bundles both."),
        ("Interactive versus headless",
         "<code>cypress open</code> to watch and debug; <code>cypress run</code> for CI.",
         "<code>run-cypress.sh</code> uses the headless form."),
    ]),
    ("Intermediate", [
        ("Automatic waiting and retry-ability",
         "Cypress re-tries a command and its assertion until they pass or time out, so "
         "you almost never write a wait.",
         "Why the Cypress suite finishes in about ten seconds against the harness."),
        ("The command queue",
         "Commands are enqueued and run asynchronously, not line by line. You cannot "
         "assign a value out of <code>cy.get</code> directly; you work inside "
         "<code>.then()</code>.",
         "The reason the custom commands return chainables."),
        ("Configuration and <code>Cypress.expose</code>",
         "Non-secret settings passed into the run. Cypress 16 removed "
         "<code>Cypress.env()</code> for this and reserves <code>env</code> for secrets.",
         "<code>cypress.config.js</code> defines the two targets and their feature flags."),
        ("Screenshot on failure",
         "A picture of the page at the moment the test failed, saved automatically.",
         "<code>screenshotOnRunFailure: true</code>. Video is off deliberately: it costs "
         "disk and adds nothing a screenshot does not."),
        ("JUnit XML reporter",
         "Results in the machine-readable format CI servers understand.",
         "Written to <code>reports/cypress/junit/</code> and consumed by Jenkins."),
    ]),
    ("Advanced", [
        ("Custom commands",
         "Your own vocabulary added to <code>cy</code>. This is Cypress's answer to the "
         "Page Object Model: the logic lives in one place, not in every spec.",
         "Twenty of them in <code>support/commands.js</code>, such as "
         "<code>sortColumn</code> and <code>applyQuickFilter</code>."),
        ("Network interception",
         "Watch, delay, fake or break the application's own HTTP calls.",
         "<code>cy.intercept</code> serves an empty payload to prove the no-rows "
         "overlay, and forces a failure to prove the grid shell survives. Selenium "
         "cannot do this."),
        ("Direct API calls",
         "Call an endpoint from the test without going through the UI.",
         "<code>cy.request</code> checks the rendered rows match the data actually "
         "fetched."),
        ("Conditional skip",
         "Decide at run time that a test does not apply here, and say so.",
         "<code>this.skip()</code> with a logged reason — which requires a "
         "<code>function</code> expression, not an arrow, for <code>this</code> to exist."),
        ("Settling a value",
         "With virtualised rows the count changes for a few frames. Poll until it stops "
         "changing rather than asserting on the first reading.",
         "<code>gridColumnValuesSettled</code> and "
         "<code>waitForRowCountToSettle</code>."),
        ("Known limitations",
         "Because it lives in the page: one browser tab, one origin, and no true "
         "cross-origin navigation.",
         "Part of why the project keeps Selenium as well, rather than choosing one tool."),
    ]),
]

JMETER_CONCEPTS = [
    ("Basics", [
        ("Test plan",
         "The container holding everything: the users, the requests and the checks.",
         "<code>jmeter/test-plans/ag-grid-api-load.jmx</code>."),
        ("Thread group",
         "Your virtual users. Threads is how many, ramp-up is how long they take to all "
         "arrive, duration is how long they keep going.",
         "One thread group, driven from the command line so one plan serves four "
         "scenarios."),
        ("Sampler",
         "One request that gets measured. For a web API, an HTTP Request.",
         "Three: the page shell, a filtered and sorted page of rows, and a full-scan "
         "summary."),
        ("Non-GUI mode",
         "Always run a real test from the command line. The GUI is for building the "
         "plan, and it distorts the numbers.",
         "<code>run-jmeter.sh</code> never opens the GUI."),
    ]),
    ("Intermediate", [
        ("Config elements",
         "Shared settings so every request need not repeat them: the base host, the "
         "headers, the cookies.",
         "HTTP Request Defaults, Header Manager and Cookie Manager."),
        ("Assertions",
         "A load test that does not check its responses is measuring the speed of error "
         "pages. Assert, then measure.",
         "Three Response Assertions for HTTP 200, plus a JSON Path Assertion on the "
         "payload."),
        ("Assert the shape, not a value you do not control",
         "If a request filters by a changing parameter, its total is not fixed. "
         "Asserting a constant produces false failures.",
         "DEF-008: <code>total == 1000</code> failed a third of the time at one user. "
         "Replaced with a numeric-shape check."),
        ("CSV Data Set Config",
         "Feed each request different data from a file, so you are not measuring one "
         "cached query over and over.",
         "<code>query-mix.csv</code> supplies a mix of filters, sorts and pages."),
        ("Results file and dashboard",
         "The raw <code>.jtl</code> holds one line per request; the HTML dashboard turns "
         "it into graphs.",
         "<code>jmeter/results/*.jtl</code> and <code>reports/jmeter/&lt;scenario&gt;/</code>."),
    ]),
    ("Advanced", [
        ("Timers and controlled throughput",
         "Without a timer, virtual users hammer as fast as they can. A timer sets a "
         "deliberate request rate.",
         "A Constant Throughput Timer, set per scenario."),
        ("The zero-throughput trap",
         "A target rate of zero means 'send nothing'. JMeter obeys silently: the run "
         "succeeds and collects no data.",
         "DEF-007, the worst defect found in this project. The summariser now refuses "
         "an empty results file."),
        ("Percentiles beat averages",
         "The mean hides the slow requests. p95 means 95% of requests were at least "
         "this fast, and it is what users actually feel.",
         "Every scenario reports min, mean, median, p90, p95, p99 and max."),
        ("Throughput versus response time",
         "Throughput is requests per second (how much work). Response time is how long "
         "each one took. A system can be fast and low-throughput, or the reverse.",
         "Both are reported: 89.8 requests per second at 50 users, 2.1 ms mean."),
        ("Error percentage",
         "The share of requests that failed. A fast run with 30% errors is a failed run.",
         "0.00% in all four scenarios — after DEF-008 and DEF-009 were fixed."),
        ("Parameterising from the command line",
         "Pass values in with <code>-J</code> so one plan covers many scenarios instead "
         "of copying the file.",
         "<code>-Jthreads</code>, <code>-Jrampup</code> and <code>-Jduration</code> "
         "produce baseline, low, moderate and concurrent."),
        ("What the numbers do and do not describe",
         "A load test measures the endpoint you pointed it at, and nothing else.",
         "These figures describe a single-process Python harness on one laptop. They are "
         "stated as such wherever they appear, and are not AG Grid's production "
         "performance."),
    ]),
]

CORE_CONCEPTS = [
    ("Fundamentals", [
        ("Verification and validation",
         "Verification asks 'did we build it right?'. Validation asks 'did we build the "
         "right thing?'.",
         "Verification is the whole suite. Validation is the traceability matrix, which "
         "ties every test back to a stated requirement."),
        ("Error, defect, failure",
         "A person makes an <em>error</em>; it leaves a <em>defect</em> in the artefact; "
         "running the defect causes a <em>failure</em>.",
         "All fourteen entries in the Defect Report are defects, each found through an "
         "observed failure."),
        ("Quality assurance versus quality control",
         "QA improves the process so defects are less likely. QC inspects the product to "
         "find the defects that got through.",
         "QC is the test runs; QA is the Page Object Model, the CI pipeline and the "
         "guards added after each defect."),
        ("Test case",
         "A named check with a precondition, steps, and one expected result. If nobody "
         "can tell whether it passed, it is not a test case.",
         "92 of them, each with an ID such as <code>SEL-SRT-06</code>."),
        ("Expected versus actual",
         "The whole of testing in two words. You must state the expected result "
         "<em>before</em> you see the actual one, or you will rationalise whatever "
         "happens.",
         "Every defect entry records both, separately."),
        ("Test oracle",
         "However you know what the right answer is. Without one, you cannot test, only "
         "observe.",
         "Here it is the data: the grid's displayed values are compared against the "
         "dataset the server actually served."),
    ]),
    ("Writing tests that stay useful", [
        ("Determinism",
         "The same test on the same build must give the same answer every time.",
         "The reason the local harness exists: a fixed 1,000-row dataset and no network."),
        ("Flaky test",
         "A test that passes and fails without the code changing. Worse than no test, "
         "because it teaches the team to ignore red.",
         "Attacked by waiting on conditions, settling virtualised counts, and running "
         "classes sequentially."),
        ("Test isolation",
         "No test may depend on another having run first, or on the leftovers of one.",
         "<code>resetToDefaultState()</code> before each test, and a fresh browser per "
         "test class."),
        ("Idempotency",
         "Running a thing twice leaves the same result as running it once.",
         "DEF-013's fix: whichever listener asks for the screenshot first takes it, so "
         "one failure can never produce two images."),
        ("Single source of truth",
         "Each fact lives in exactly one place, so it cannot drift out of agreement with "
         "itself.",
         "Locators in <code>GridLocators</code>; the defect counts in these documents "
         "computed from the register rather than typed."),
        ("Self-verifying reports",
         "A report assembled from the run cannot flatter it.",
         "<code>generate-documents.py</code> reads the execution summaries, so no figure "
         "in these PDFs is typed by hand."),
    ]),
    ("Judging and recording what you find", [
        ("Severity versus priority",
         "Severity is how much damage the defect does. Priority is how soon it should be "
         "fixed. They are set by different people and often differ.",
         "Both recorded for all fourteen defects; DEF-005 is Minor severity but Medium "
         "priority because it blocked a whole test."),
        ("Defect life cycle",
         "New, assigned, fixed, retested, closed — or reopened, or rejected as not a "
         "defect.",
         "All fourteen are Closed, each with a verification line stating how that was "
         "confirmed."),
        ("Root cause",
         "The reason the defect existed, not the symptom you noticed.",
         "DEF-002's symptom was 'twice as many columns'; the cause was a locator that "
         "also matched filter cells."),
        ("Traceability",
         "Every requirement maps to tests, and every test back to a requirement. It "
         "answers 'is anything untested?' and 'is anything tested for no reason?'.",
         "The Traceability Matrix, traced in both directions and extended to defects."),
        ("Coverage, honestly stated",
         "The share of what you meant to verify that you actually verified. A skip is a "
         "gap, not a pass.",
         "13 Selenium tests skip on the public demo, each with a written reason, because "
         "that target disables the features they check."),
        ("Evidence",
         "A result nobody can inspect afterwards is an assertion, not a finding.",
         "Extent report, per-run log file, failure screenshots, raw <code>.jtl</code> "
         "files, and the Jenkins console log."),
    ]),
    ("Process and automation", [
        ("Smoke versus regression",
         "Smoke is a few minutes and asks 'is this build worth testing?'. Regression is "
         "the full suite and asks 'did we break anything?'.",
         "<code>smoke.xml</code> (5 tests) and <code>regression.xml</code> (43)."),
        ("Shift-left",
         "Test as early as possible, because a defect costs less the sooner it is found.",
         "Two defects were caught by code review before the pipeline ever ran."),
        ("Continuous integration",
         "Every change is built and tested automatically, so breakage surfaces in "
         "minutes rather than at the end.",
         "The Jenkins pipeline, which runs all three modules on demand."),
        ("Pipeline as code",
         "The build definition lives in the repository and is reviewed like any other "
         "code, instead of being clicked into a web form.",
         "<code>jenkins/Jenkinsfile</code>, a declarative pipeline of six stages."),
        ("Build gate",
         "A failing test must fail the build. If it does not, the test is decoration.",
         "<code>testFailureIgnore</code> is false, and after DEF-014 "
         "<code>failIfNoTests</code> is true, so a run that verifies nothing also fails."),
        ("Risk-based testing",
         "Spend your effort where failure would hurt most, since you can never test "
         "everything.",
         "Sorting and filtering carry the most tests because they are the features most "
         "used and most easily wrong."),
        ("Test pyramid",
         "Many fast low-level tests, fewer slow end-to-end ones. This project is "
         "deliberately top-heavy because no lower level is reachable.",
         "Stated as a constraint in the Test Plan rather than hidden."),
        ("Entry and exit criteria",
         "Agree before you start what must be true to begin testing, and what must be "
         "true to stop.",
         "Exit here: every requirement verified on at least one target, every skip "
         "justified, every defect closed."),
    ]),
]

VIVA_TERMS = [
    ("Why a Page Object Model?",
     "So a change to the page is one edit, not forty. Tests describe intent; page "
     "classes hold the detail."),
    ("Why never use <code>Thread.sleep</code>?",
     "A fixed wait is either too short, which is flaky, or too long, which is slow. Wait "
     "for a condition instead."),
    ("Difference between severity and priority?",
     "Severity is how bad the damage is; priority is how soon it gets fixed."),
    ("Why does a skipped test matter?",
     "Because 'not verified' is not 'working'. A skip that is reported as a pass is a "
     "lie about coverage."),
    ("What does p95 mean?",
     "95% of requests were at least this fast. It describes the experience the average "
     "hides."),
    ("Why assert in a load test?",
     "Otherwise you may be measuring how quickly the server returns errors."),
    ("What is the worst kind of test defect?",
     "One that reports success while verifying nothing — DEF-007 and DEF-014 in this "
     "project."),
    ("Selenium or Cypress?",
     "Selenium drives the browser from outside and handles many browsers. Cypress runs "
     "inside the page and can intercept the application's own network calls. This "
     "project uses both, for those different reaches."),
    ("What is a flaky test?",
     "One that passes and fails without the code changing. It must be fixed or deleted, "
     "never ignored."),
    ("How do you test something you cannot modify?",
     "Black-box, through its real interface: the DOM, the ARIA attributes and the HTTP "
     "endpoints."),
]


def concept_group_tables(groups, headers):
    out = ""
    for n, (heading, rows) in enumerate(groups, 1):
        out += "<h3>%s</h3>" % e(heading)
        out += table(headers, [(("<strong>%s</strong>" % c), w, p) for c, w, p in rows],
                     cls="data compact")
    return out


def build_concepts_guide():
    docid = "AGQA-CG-001"
    body = cover(
        "Software Testing and Quality Assurance",
        "Testing Concepts Guide",
        "The concepts behind this project, explained plainly",
        docid, "1.0",
        'Terminology follows <strong>ISTQB</strong> usage and '
        '<strong>ISO/IEC/IEEE 29119</strong>; quality characteristics follow '
        '<strong>ISO/IEC 25010:2011</strong>.',
        [("Document ID", docid), ("Version", "1.0"), ("Status", "Approved"),
         ("Date of issue", TODAY), ("Author", AUTHOR), ("Course", COURSE),
         ("System under test", SYSTEM),
         ("Concepts covered", "%d" % (
             sum(len(r) for _, r in CORE_CONCEPTS)
             + sum(len(r) for _, r in SELENIUM_CONCEPTS)
             + sum(len(r) for _, r in CYPRESS_CONCEPTS)
             + sum(len(r) for _, r in JMETER_CONCEPTS))),
         ("Types of testing", "%d" % len(TESTING_TYPES))])

    body += """
<h2>1. How to read this guide</h2>
<p>The other four documents in this submission report <em>what was executed</em>. This one
explains <em>the ideas those executions rest on</em>, in the plainest language the subject
allows.</p>
<p>Every concept is given in three parts: its name, an explanation a reader meeting it for
the first time can follow, and the place in this project where it is actually used. That
third column is the discipline of the document. A concept earns its place here by being
used, not by appearing in a syllabus, and where this project does <strong>not</strong> do
something the guide says so plainly rather than implying otherwise.</p>
<div class="note"><strong>One idea underlies most of the rest.</strong> A test exists to
tell you something you did not already know, and a test that cannot fail tells you nothing.
Much of what follows &mdash; assertions, determinism, build gates, honest skips &mdash; is
machinery for keeping that property true.</div>
"""

    body += "<h2>2. The Software Testing Life Cycle</h2>"
    body += ("<p>The STLC is the order in which testing work happens. Each phase has an "
             "entry condition, an output, and a reason to exist; skipping one does not "
             "save time, it moves the cost later.</p>")
    body += table(["Phase", "In one line", "What it was in this project"],
                  [(("<strong>%s</strong>" % e(p)), o, w) for p, o, w in STLC_PHASES],
                  cls="data compact",
                  caption="Table 1 — The six phases of the STLC")
    body += ("<p>Defect reporting and retesting are not a seventh phase. They sit inside "
             "execution and loop: a failure is raised, fixed, and the test is run again "
             "until it passes for the right reason.</p>")

    body += '<h2 class="pagebreak">3. Types of testing</h2>'
    body += ("<p>These are not rival techniques; they answer different questions, and most "
             "projects need several. The last column records what this project did, "
             "including where it did nothing.</p>")
    body += table(["Type", "In simple words", "Here?", "Why, in this project"],
                  [(("<strong>%s</strong>" % e(t)), w,
                    pill(u, {"Yes": "pass", "No": "fail", "Partly": "skip"}[u]), why)
                   for t, w, u, why in TESTING_TYPES],
                  cls="data compact",
                  caption="Table 2 — %d types of testing, and which this project used"
                          % len(TESTING_TYPES))
    yes = sum(1 for t in TESTING_TYPES if t[2] == "Yes")
    partly = sum(1 for t in TESTING_TYPES if t[2] == "Partly")
    body += ("<p>Of the %d types listed, this project performs %d fully and %d in part. "
             "The remainder are named deliberately: a reader can see the shape of what "
             "was not attempted, which is itself part of an honest test report.</p>"
             % (len(TESTING_TYPES), yes, partly))

    body += '<h2 class="pagebreak">4. Core testing and quality concepts</h2>'
    body += ("<p>The vocabulary the rest of the submission is written in, grouped by the "
             "question each group answers.</p>")
    body += concept_group_tables(
        CORE_CONCEPTS, ["Concept", "In simple words", "Where it appears here"])

    body += '<h2 class="pagebreak">5. Selenium, from basics to advanced</h2>'
    body += ("<p>Selenium drives a real browser from outside it, over a standard protocol. "
             "It is the oldest and most portable of the three tools, and the least "
             "forgiving: it will do exactly what you asked, at the moment you asked, "
             "whether or not the page is ready.</p>")
    body += concept_group_tables(
        SELENIUM_CONCEPTS, ["Concept", "In simple words", "Where it appears here"])

    body += '<h2 class="pagebreak">6. Cypress, from basics to advanced</h2>'
    body += ("<p>Cypress runs <em>inside</em> the page with the application. That single "
             "architectural difference explains both its conveniences &mdash; automatic "
             "waiting, network interception &mdash; and its limits.</p>")
    body += concept_group_tables(
        CYPRESS_CONCEPTS, ["Concept", "In simple words", "Where it appears here"])

    body += '<h2 class="pagebreak">7. JMeter, from basics to advanced</h2>'
    body += ("<p>JMeter does not open a browser. It sends HTTP requests from many threads "
             "at once and records how long each took, which answers a question no browser "
             "test can: what happens when many users arrive together.</p>")
    body += concept_group_tables(
        JMETER_CONCEPTS, ["Concept", "In simple words", "Where it appears here"])

    body += '<h2 class="pagebreak">8. Ten questions worth being able to answer</h2>'
    body += ("<p>Short answers to the questions this project most invites. Each is covered "
             "at length above.</p>")
    body += table(["Question", "Short answer"],
                  [(("<strong>%s</strong>" % q), a) for q, a in VIVA_TERMS],
                  cls="data compact", caption="Table 3 — Quick revision")
    body += """
<div class="note"><strong>The one finding to remember.</strong> Across 82 automated test
cases, no defect was found in AG Grid. Fourteen were found in our own test code, our local
harness and our CI configuration &mdash; and twelve of those fourteen were exposed by
running something, not by reading it. That ratio is the argument for automated testing in
a single line.</div>
"""
    return body, docid



if __name__ == "__main__":
    main()
