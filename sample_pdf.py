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

import logo

INK = (15, 35, 56)
MUTED = (81, 98, 111)
SIGNAL = (199, 98, 27)
FOOTER = "Sample deliverable · public data, not client work · page {n} of {m}"


class _Doc(FPDF):
    def header(self):
        """Lockup B (logo.py: the refined mark, THRESHOLD over DATA SCIENCES, the same tracking as the site)."""
        x, y = self.l_margin, 11
        m = 10                                              # the mark's box, mm
        s = m / 64
        for part, mx, my, w, h in logo.MARK:
            self.set_fill_color(*(SIGNAL if part == "rise" else INK))
            self.rect(x + mx * s, y + my * s, w * s, h * s, style="F")
        size1 = 13                                          # THRESHOLD, pt
        size2 = size1 * logo.B_RATIO
        tx = x + m + 2.6
        self.set_text_color(*INK)
        self.set_font("Serif", "", size1)
        self.set_char_spacing(logo.B_TRACK_1 * size1)
        self.set_xy(tx, y + 1.4)
        self.cell(0, 4.6, "THRESHOLD")
        self.set_text_color(*MUTED)
        self.set_font("SansMedium", "", size2)
        self.set_char_spacing(logo.b_track_2() * size2)
        self.set_xy(tx, y + 6.4)
        self.cell(0, 2.2, "DATA SCIENCES")
        self.set_char_spacing(0)
        self.set_draw_color(201, 209, 216)
        self.line(self.l_margin, y + 13, self.w - self.r_margin, y + 13)
        self.set_y(y + 19)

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
        "SansMedium": {"": "ibm-plex-sans-500.woff2"},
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
