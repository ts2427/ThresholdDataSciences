"""The sample deliverable: demos/docs/analysis_plan.md, word for word, as a US Letter PDF.

Rendered at build time (build.py calls render()) with fpdf2, a pure-Python wheel, and the site's own self-hosted
fonts (woff2 converted to TTF by fonttools, as the share cards already do). Source Serif 4 headings, IBM Plex Sans
body, IBM Plex Mono for code. Every page has the mark and "Threshold Data Sciences" at the top and
"Sample deliverable · public data, not client work · page N of M" at the bottom. The text is the Markdown's text:
nothing is added to, cut from or edited in the body.
"""
from pathlib import Path

import markdown
from fpdf import FPDF
from fpdf.fonts import FontFace

INK = (15, 35, 56)
MUTED = (81, 98, 111)
SIGNAL = (199, 98, 27)
FOOTER = "Sample deliverable · public data, not client work · page {n} of {m}"


class _Doc(FPDF):
    def header(self):
        x, y = self.l_margin, 12
        # the mark: a flat line, one rise, a flat line (64-unit viewBox scaled to 8 mm)
        s = 8 / 64
        self.set_fill_color(*INK)
        self.rect(x + 2 * s, y + 41 * s, 27 * s, 7 * s, style="F")
        self.rect(x + 36 * s, y + 16 * s, 26 * s, 7 * s, style="F")
        self.set_fill_color(*SIGNAL)
        self.rect(x + 29 * s, y + 16 * s, 7 * s, 32 * s, style="F")
        self.set_xy(x + 10, y + 1)
        self.set_font("Serif", "", 11)
        self.set_text_color(*INK)
        self.cell(0, 6, "Threshold Data Sciences")
        self.set_draw_color(201, 209, 216)
        self.line(self.l_margin, y + 11, self.w - self.r_margin, y + 11)
        self.set_y(y + 17)

    def footer(self):
        self.set_y(-15)
        self.set_font("Sans", "", 8)
        self.set_text_color(*MUTED)
        self.cell(0, 6, FOOTER.format(n=self.page_no(), m="{nb}"), align="C")


def render(source: Path, out: Path, ttf) -> int:
    """Write the PDF; return its page count. `ttf(name)` gives a TTF path for a shipped woff2 font."""
    html = markdown.markdown(source.read_text(encoding="utf-8"), extensions=["tables"])
    pdf = _Doc(format="letter", unit="mm")
    pdf.set_title("Sample analysis plan")
    pdf.set_author("Threshold Data Sciences")
    pdf.set_margins(22, 18, 22)
    pdf.set_auto_page_break(True, margin=22)
    for family, styles in {
        "Serif": {"": "source-serif-4-600.woff2", "B": "source-serif-4-700.woff2"},
        "Sans": {"": "ibm-plex-sans-400.woff2", "B": "ibm-plex-sans-600.woff2", "I": "ibm-plex-sans-400i.woff2",
                 "BI": "ibm-plex-sans-600.woff2"},
        "Mono": {"": "ibm-plex-mono-400.woff2", "B": "ibm-plex-mono-500.woff2", "I": "ibm-plex-mono-400.woff2",
                 "BI": "ibm-plex-mono-500.woff2"},
    }.items():
        for style, name in styles.items():
            pdf.add_font(family, style, str(ttf(name)))
    # "→" and "χ" are not in the site's font subsets: a two-glyph DejaVu Sans subset supplies them (pdf_fonts/)
    pdf.add_font("Fallback", "", str(Path(__file__).resolve().parent / "pdf_fonts" / "dejavu-sans-fallback.ttf"))
    pdf.set_fallback_fonts(["Fallback"], exact_match=False)
    pdf.add_page()
    pdf.set_font("Sans", "", 10)
    pdf.set_text_color(*INK)
    pdf.write_html(html, font_family="Sans", tag_styles={
        "h1": FontFace(family="Serif", emphasis="BOLD", size_pt=17, color=INK),
        "h2": FontFace(family="Serif", emphasis="", size_pt=13, color=INK),
        "h3": FontFace(family="Serif", emphasis="", size_pt=11, color=INK),
        "code": FontFace(family="Mono", size_pt=9),
    })
    out.parent.mkdir(parents=True, exist_ok=True)
    pdf.output(str(out))
    # the plan's sections (its '##' headings) and the page each starts on, from the PDF's own outline
    SECTIONS[:] = [(s.name, s.page_number) for s in pdf._outline if s.level == 1]
    return pdf.pages_count


SECTIONS: list = []  # filled by render(): [(heading text, page)] for the sample page's contents block
