"""Build the JIIM submission copy (Word + PDF) from the repository sources.

  python scripts/build_submission.py --out build/submission

Manuscript: citation keys [R-...] become numbers in order of first citation; the reference list is built
from paper/references.md (column 2 = reference, column 3 = identifier). HTML comments and the drafting
front matter are removed. Nothing in the text or numbers is changed.
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


def refs_table() -> dict[str, tuple[str, str]]:
    out = {}
    for line in (REPO / "paper/references.md").read_text().splitlines():
        if line.startswith("| R-"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            out[cells[0]] = (cells[1], cells[2])
    return out


def doi_of(ident: str) -> str:
    m = re.search(r"doi:(\S+?)(?:;|$|\s)", ident)
    return f"https://doi.org/{m.group(1).rstrip(';')}" if m else ""


def manuscript(md: str, refs: dict) -> str:
    md = re.sub(r"^---\n.*?\n---\n", "", md, flags=re.S)
    md = re.sub(r"<!--.*?-->\n?", "", md, flags=re.S)
    order: list[str] = []

    def num(m: re.Match) -> str:
        keys = [k.strip() for k in m.group(1).split(";")]
        nums = []
        for k in keys:
            if k not in refs:
                raise SystemExit(f"unknown reference key {k}")
            if k not in order:
                order.append(k)
            nums.append(order.index(k) + 1)
        return "[" + ", ".join(str(n) for n in nums) + "]"

    md = re.sub(r"\[(R-[^\]]+)\]", num, md)
    head = md.index("# References")
    lst = []
    for i, k in enumerate(order, 1):
        ref, ident = refs[k]
        ref = re.sub(r"\s*\(CheXlocalize:[^)]*\)", "", ref)
        d = doi_of(ident)
        lst.append(f"{i}. {ref}" + (f" {d}" if d and d not in ref else ""))
    unused = [k for k in refs if k not in order]
    title = ("How much leakage inflation survives automated cleaning? A pre-registered benchmark of detector "
             "representations against patient-level leakage in medical image classifiers")
    front = (f"# {title}\n\n**Ayodele Kolawole**\n\nIndependent researcher, Durham, United Kingdom. "
             "ORCID 0009-0007-7758-7689\n\nCorresponding author: Ayodele Kolawole, info@ayokolawole.co.uk\n\n"
             "Article type: Original research\n\n")
    body = md[:head] + "# References\n\n" + "\n".join(lst) + "\n"
    return front + body, order, unused


def run(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True, capture_output=True)


def to_docx(md_path: Path, docx_path: Path) -> None:
    run(["pandoc", str(md_path), "-f", "markdown+pipe_tables", "-t", "docx", "-o", str(docx_path)])


def landscape_small(docx_path: Path, pt: int = 7) -> None:
    from docx import Document
    from docx.enum.section import WD_ORIENT
    from docx.shared import Cm, Pt
    doc = Document(str(docx_path))
    for sec in doc.sections:
        sec.orientation = WD_ORIENT.LANDSCAPE
        sec.page_width, sec.page_height = Cm(29.7), Cm(21.0)
        sec.left_margin = sec.right_margin = sec.top_margin = sec.bottom_margin = Cm(1.5)
    for tbl in doc.tables:
        for row in tbl.rows:
            for cell in row.cells:
                for par in cell.paragraphs:
                    for run in par.runs:
                        run.font.size = Pt(pt)
    doc.save(str(docx_path))


def clear_core_author(docx_path: Path) -> None:
    """Blank the Word file properties so no file carries an author name (double-blind review)."""
    from docx import Document
    doc = Document(str(docx_path))
    cp = doc.core_properties
    cp.author = cp.last_modified_by = ""
    doc.save(str(docx_path))


def to_pdf(docx_path: Path, outdir: Path) -> None:
    run(["soffice", "--headless", "--convert-to", "pdf", "--outdir", str(outdir), str(docx_path)])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="build/submission")
    out = REPO / ap.parse_args().out
    if out.exists():
        shutil.rmtree(out)
    src = out / "_markdown"
    src.mkdir(parents=True)
    refs = refs_table()
    text, order, unused = manuscript((REPO / "paper/manuscript.md").read_text(), refs)
    (src / "01_Manuscript_Full.md").write_text(text)
    # JIIM is double-blind: a separate title page carrying the Statements and Declarations, and a
    # blinded manuscript with no author names, affiliations or self-identifying links.
    s0, s1 = text.index("# Statements and Declarations"), text.index("# References")
    decl = text[s0:s1]
    front_end = text.index("Article type:")
    front_end = text.index("\n\n", front_end) + 2
    (src / "00_Title_Page.md").write_text(text[:front_end] + decl)
    data = re.search(r"\*\*Data availability\.\*\*.*?\n", decl).group(0)
    code = ("**Code availability.** All code needed to reproduce the experiments is available in a public "
            "repository under the Apache License 2.0; the link is withheld for double-blind review and given "
            "on the title page.\n")
    title_line = text[: text.index("\n")]
    blind = (title_line + "\n\nArticle type: Original research\n\n" + text[front_end:s0]
             + "# Data and code availability\n\n" + data + "\n" + code + "\n" + text[s1:])
    for bad in ("Kolawole", "ORCID", "Durham", "A.K."):
        if bad in blind:
            raise SystemExit(f"blinded manuscript still contains {bad!r}")
    (src / "01_Manuscript_Blinded.md").write_text(blind)
    tables = (REPO / "analysis/out/final/tables.md").read_text()
    tables = tables[: tables.index("## M. Manuscript values")]  # internal cross-check section, not supplementary
    tables = tables.replace("# Paper 3 results tables (generated by analysis/make_tables.py; do not edit by hand)",
                            "# Supplementary material: Tables S1–S13")
    demo = (REPO / "analysis/out/final/demographics.md").read_text().replace("# Table S13.", "## S13.")
    demo = re.sub(r"Produced on .*?patient-level data\.\n", "Computed from the saved split and image index used by every run. Aggregate shares only.\n", demo, flags=re.S)
    (src / "02_Supplementary_Tables.md").write_text(tables + "\n" + demo)
    for name, path in [("03_Cover_Letter.md", "docs/submission/cover_letter_jiim.md"),
                       ("04_CLAIM_2024_Checklist.md", "docs/submission/claim2024_checklist.md"),
                       ("05_Model_Card.md", "docs/submission/model_card.md"),
                       ("06_Failure_Modes.md", "docs/submission/failure_modes.md")]:
        t = (REPO / path).read_text()
        if name.startswith("03"):
            t = re.sub(r"^# Cover letter.*\n", "", t)
        (src / name).write_text(t)
    for md in sorted(src.glob("*.md")):
        d = out / (md.stem + ".docx")
        to_docx(md, d)
        clear_core_author(d)
        if md.stem.startswith(("02", "04", "06")):
            landscape_small(d, 7 if md.stem.startswith("02") else 9)
        to_pdf(d, out)
    print("references cited:", len(order), "unused:", unused)
    print("\n".join(sorted(p.name for p in out.iterdir())))


if __name__ == "__main__":
    main()
