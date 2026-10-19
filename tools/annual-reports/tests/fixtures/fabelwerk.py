"""The test fixture: a fictional six-page annual report, "Fabelwerk AG Geschäftsbericht 2025".

Generated with reportlab (BSD, a test-only dependency), byte for byte the same on every run
(`invariant`). Everything in it is invented. It holds what the converter must handle:

- bookmarks on three levels, a part and its chapters, and one bookmark whose heading is
  not on its page (`Glossar`); page labels starting at 2
- a running header and a page-number footer on every page
- a cover page before the first bookmark (front matter)
- a hyphenated line break, a German suspended hyphen ("Forschungs- und …"), a list, and
  a footnote
- a page with two text columns, a paragraph running from one column into the next, a
  margin note in a narrow third column, and a rotated margin label
- a table with ruling lines and a caption, a `|` inside a cell, and a table with only
  horizontal lines that continues on the next page
- a remuneration chapter about a (fictional) person, which is excluded

Ligatures, thin spaces, soft hyphens and the bullet cannot be set reliably in the standard
PDF fonts (pdfminer cannot map reportlab's bullet); their handling is tested on text
(`test_text.py`), and the list here uses en dashes.

    uv run python -m tests.fixtures.fabelwerk <output.pdf>
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from reportlab.lib.pagesizes import A4
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen.canvas import Canvas

PAGE_WIDTH, PAGE_HEIGHT = A4
BODY: Final = ("Helvetica", 9.0)
HEADING_FONT: Final = "Helvetica-Bold"
LEFT: Final = 56.0
RIGHT: Final = 530.0
LEADING: Final = 12.0

PROSE_LEFT_COLUMN: Final = (
    "Die Fabelwerk AG erzielte im Geschäftsjahr einen deutlich höheren Umsatz in allen "
    "Regionen, getragen von neuen Produkten aus der eigenen Entwicklung und von einer "
    "stabilen Nachfrage nach Wartungsverträgen. Die Investitionen in immaterielle "
    "Vermögenswerte stiegen erneut, vor allem für selbst erstellte Software und für "
    "erworbene Patente. Die Zahl der Beschäftigten in Forschung und Entwicklung wuchs, "
    "und mehrere Kooperationen mit Hochschulen wurden verlängert oder neu geschlossen. "
    "Gleichzeitig wurden die Prozesse der Konzernsteuerung vereinfacht "
    "und die Berichtswege verkürzt, damit Entscheidungen schneller fallen und die "
    "Verantwortung in den Geschäftsbereichen"
)
PROSE_RIGHT_COLUMN: Final = (
    "klar verankert bleibt. Für das kommende Jahr erwartet der Vorstand ein moderates "
    "Wachstum bei stabilen Margen, sofern sich die gesamtwirtschaftlichen Bedingungen "
    "nicht wesentlich verschlechtern. Die Entwicklungsausgaben sollen auf dem hohen "
    "Niveau des Berichtsjahres bleiben, und ein größerer Teil davon wird voraussichtlich "
    "aktiviert, weil mehrere Projekte die Kriterien des IAS 38 erfüllen. Die Marke "
    "Fabelwerk bleibt ein wichtiger Werttreiber, auch wenn sie nicht in der Bilanz steht."
)


@dataclass
class _Writer:
    canvas: Canvas
    page_label: int = 2
    top: float = 70.0

    def y(self, top: float) -> float:
        return PAGE_HEIGHT - top

    def furniture(self) -> None:
        canvas = self.canvas
        canvas.setFont("Helvetica", 7)
        canvas.drawString(LEFT, self.y(30), "Fabelwerk AG Geschäftsbericht 2025")
        canvas.drawRightString(RIGHT, self.y(820), str(self.page_label))

    def heading(self, text: str, size: float, key: str | None = None) -> None:
        if key is not None:
            self.canvas.bookmarkPage(key, fit="XYZ", left=0, top=self.y(self.top) + 2)
        self.canvas.setFont(HEADING_FONT, size)
        self.canvas.drawString(LEFT, self.y(self.top + size), text)
        self.top += size + 14

    def lines(self, lines: list[str], *, x: float = LEFT, size: float = BODY[1]) -> None:
        self.canvas.setFont(BODY[0], size)
        for line in lines:
            self.canvas.drawString(x, self.y(self.top + size), line)
            self.top += LEADING if size >= BODY[1] else size + 2
        self.top += 8

    def next_page(self) -> None:
        self.canvas.showPage()
        self.page_label += 1
        self.top = 70.0
        self.furniture()


def wrap(text: str, width: float, size: float = BODY[1]) -> list[str]:
    lines: list[str] = []
    current = ""
    for word in text.split():
        candidate = f"{current} {word}".strip()
        if current and stringWidth(candidate, BODY[0], size) > width:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines


def build_fixture_pdf(path: Path) -> None:
    canvas = Canvas(str(path), pagesize=A4, invariant=True, pageCompression=0)
    canvas.setTitle("Fabelwerk AG Geschäftsbericht 2025")
    canvas.addPageLabel(0, style="ARABIC", start=2)
    writer = _Writer(canvas)
    writer.furniture()
    _cover(writer)
    writer.next_page()
    _foundations(writer)
    writer.next_page()
    _business_report(writer)
    writer.next_page()
    _notes(writer)
    writer.next_page()
    _notes_continued(writer)
    writer.next_page()
    _remuneration_and_glossary(writer)
    for title, key, level in (
        ("A Zusammengefasster Lagebericht", "part_a", 0),
        ("1. Grundlagen des Konzerns", "chapter_1", 1),
        ("1.1 Immaterielle Ressourcen", "section_1_1", 2),
        ("2. Wirtschaftsbericht", "chapter_2", 1),
        ("B Konzernabschluss", "part_b", 0),
        ("Anhang", "notes", 1),
        ("14. Immaterielle Vermögenswerte", "note_14", 2),
        ("C Vergütungsbericht", "part_c", 0),
        ("Glossar", "glossary", 0),
    ):
        canvas.addOutlineEntry(title, key, level=level)
    canvas.save()


def _cover(writer: _Writer) -> None:
    canvas = writer.canvas
    canvas.setFont(HEADING_FONT, 24)
    canvas.drawString(LEFT, writer.y(300), "Fabelwerk AG")
    canvas.setFont("Helvetica", 16)
    canvas.drawString(LEFT, writer.y(330), "Geschäftsbericht 2025")


def _foundations(writer: _Writer) -> None:
    writer.heading("A Zusammengefasster Lagebericht", 16, "part_a")
    writer.heading("1. Grundlagen des Konzerns", 13, "chapter_1")
    writer.lines(
        [
            "Die Fabelwerk AG entwickelt Werkzeuge für Fabeln und Märchen. Das Unterneh-",
            "mensziel ist profitables Wachstum. Die Forschungs-",
            "und Entwicklungskosten stiegen im Berichtsjahr.",
        ]
    )
    writer.heading("1.1 Immaterielle Ressourcen", 11, "section_1_1")
    writer.lines(["Zu unseren immateriellen Ressourcen zählen:"])
    writer.lines(["– Patente und Lizenzen", "– Kundenbeziehungen", "– die Marke Fabelwerk"])
    writer.top = 760
    writer.lines(["1 Alle Angaben in diesem Bericht sind erfunden."], size=7)


def _business_report(writer: _Writer) -> None:
    writer.heading("2. Wirtschaftsbericht", 13, "chapter_2")
    start = writer.top
    left_lines = wrap(PROSE_LEFT_COLUMN, 230)
    writer.lines(left_lines, x=LEFT)
    writer.top = start
    writer.lines(wrap(PROSE_RIGHT_COLUMN, 205), x=306)
    writer.top = start
    writer.lines(["Randnotiz:", "siehe", "Anhang 14"], x=525, size=7)
    canvas = writer.canvas
    canvas.saveState()
    canvas.translate(20, writer.y(400))
    canvas.rotate(90)
    canvas.setFont("Helvetica", 7)
    canvas.drawString(0, 0, "Lagebericht")
    canvas.restoreState()


def _notes(writer: _Writer) -> None:
    writer.heading("B Konzernabschluss", 16, "part_b")
    writer.heading("Anhang", 13, "notes")
    writer.heading("14. Immaterielle Vermögenswerte", 11, "note_14")
    writer.lines(["Die immateriellen Vermögenswerte entwickelten sich wie folgt:"])
    writer.lines(["Entwicklung der immateriellen Vermögenswerte"])
    writer.top -= 6
    rows = [
        ("in Mio. €", "2025", "2024"),
        ("Geschäfts- oder Firmenwert", "1.234", "1.100"),
        ("Selbst erstellte Software", "456", "420"),
        ("Marken | Lizenzen", "78", "–"),
        ("Gesamt", "1.768", "1.520"),
    ]
    _table(writer, rows, ruled=True)
    writer.lines(["Die Nutzungsdauern betragen:"])
    rows = [
        ("Nutzungsdauer in Jahren", "von", "bis"),
        ("Software", "3", "5"),
        ("Marken", "10", "20"),
    ]
    _table(writer, rows, ruled=False)


def _notes_continued(writer: _Writer) -> None:
    _table(writer, [("Patente", "8", "15"), ("Kundenbeziehungen", "5", "12")], ruled=False)
    writer.lines(["Wertminderungen wurden im Berichtsjahr nicht erfasst."])


def _remuneration_and_glossary(writer: _Writer) -> None:
    writer.heading("C Vergütungsbericht", 16, "part_c")
    writer.lines(["Die Vorstandsvorsitzende Erika Beispiel erhielt eine erfundene Vergütung."])
    writer.top += 20
    writer.canvas.bookmarkPage("glossary", fit="XYZ", left=0, top=writer.y(writer.top) + 2)
    writer.lines(
        ["Goodwill ist der Mehrbetrag eines Kaufpreises über das erworbene Nettovermögen."]
    )


def _table(writer: _Writer, rows: list[tuple[str, str, str]], *, ruled: bool) -> None:
    canvas = writer.canvas
    columns = (LEFT, 330.0, 430.0)
    right_edges = (300.0, 400.0, 500.0)
    canvas.setLineWidth(0.5)
    if ruled:
        top = writer.top - 3
        bottom = writer.top + LEADING * len(rows) - 3
        for x in (*columns, right_edges[-1]):
            canvas.line(x - 4, writer.y(top), x - 4, writer.y(bottom))
    for row in rows:
        canvas.line(LEFT - 4, writer.y(writer.top - 3), right_edges[-1], writer.y(writer.top - 3))
        canvas.setFont(BODY[0], BODY[1])
        canvas.drawString(columns[0], writer.y(writer.top + BODY[1]), row[0])
        for text, edge in zip(row[1:], right_edges[1:], strict=True):
            canvas.drawRightString(edge, writer.y(writer.top + BODY[1]), text)
        writer.top += LEADING
    writer.top += 12


if __name__ == "__main__":
    build_fixture_pdf(Path(sys.argv[1]))
