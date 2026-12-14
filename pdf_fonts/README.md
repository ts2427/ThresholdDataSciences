# Fonts for the sample PDF (not served)

`dejavu-sans-fallback.ttf` is a subset of DejaVu Sans (from matplotlib's copy) holding only the space, "→" (U+2192)
and "χ" (U+03C7). The site's own subsets of IBM Plex Sans and Source Serif 4 do not include these two characters,
and the sample analysis plan uses both; `sample_pdf.py` falls back to this font for them only. Licence:
`LICENSE_DEJAVU` (Bitstream Vera licence and public-domain DejaVu changes), which allows redistribution of
modified copies under a name without "Bitstream" or "Vera".
