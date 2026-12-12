"""
Step 2: Build the coding spreadsheet from the story text files.

What this script does:
  1. Reads every .txt file in a folder (one story per file).
  2. Splits each story into paragraphs at blank lines, and rejoins the hard line
     breaks inside each paragraph. Spelling and punctuation are never changed.
  3. Writes an Excel workbook with one row per paragraph and empty columns for
     you to code: class, speaker, notes.
  4. Adds dropdown menus for class and narrator, and a Codebook tab.

Stories are numbered in filename order, so name files with a leading number
(1_goophered_grapevine.txt, 2_po_sandy.txt, ...) to keep the book's order.

Usage:
  python3 -m pip install openpyxl
  python3 make_coding_sheet.py --stories stories/ --output conjure_coding.xlsx
"""

import argparse
import re
import sys
from pathlib import Path

try:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.worksheet.datavalidation import DataValidation
except ImportError:
    sys.exit("This script needs openpyxl. Install it with: python3 -m pip install openpyxl")

CLASSES = ["frame", "dialect", "mixed"]
NARRATORS = ["John", "Julius"]

CODEBOOK = [
    ("Unit", "One paragraph. Code every row."),
    ("frame", "John's standard-English narration, with no dialect speech in the paragraph."),
    ("dialect", "Julius's tale, once it has begun, up to the point where the frame resumes."),
    ("mixed", "Frame conversation where Julius's dialect appears alongside standard English "
              "(openings and closings of the tales, exchanges with John and Annie)."),
    ("narrator", "Who tells the paragraph: John (the frame) or Julius (inside his tale). "
                 "In mixed paragraphs, the narrator is John."),
    ("voices", "Everyone whose speech is quoted in the paragraph, separated by semicolons "
               "(e.g. Julius; Annie, or Aunt Peggy; Mars Dugal). Leave blank for pure narration. "
               "Spell names the same way every time. Always mark Annie."),
    ("notes", "Record every hard case and the reason for your decision."),
    ("Borderline rules", "Write your rules here before coding, and add to them as cases come up."),
]


def story_number(path, fallback):
    match = re.match(r"(\d+)", path.stem)
    return int(match.group(1)) if match else fallback


def paragraphs(text):
    """Split at blank lines and rejoin wrapped lines inside each paragraph."""
    text = text.replace("\r\n", "\n")
    for block in re.split(r"\n\s*\n", text):
        joined = " ".join(line.strip() for line in block.splitlines() if line.strip())
        if joined:
            yield joined


def build_workbook(story_files):
    wb = Workbook()
    ws = wb.active
    ws.title = "Paragraphs"

    headers = ["story", "story_title", "para_id", "words", "text", "class", "narrator", "voices", "notes"]
    ws.append(headers)
    for cell in ws[1]:
        cell.font = Font(bold=True)
        cell.fill = PatternFill("solid", fgColor="DDDDDD")

    total = 0
    for i, path in enumerate(story_files, start=1):
        num = story_number(path, i)
        for para_id, para in enumerate(paragraphs(path.read_text(encoding="utf-8")), start=1):
            ws.append([num, path.stem, para_id, len(para.split()), para, "", "", "", ""])
            total += 1
        print(f"  story {num}: {path.name}  ({para_id} paragraphs)")

    # Column widths and wrapping so the text is readable while coding.
    widths = {"A": 7, "B": 24, "C": 8, "D": 7, "E": 90, "F": 11, "G": 11, "H": 24, "I": 40}
    for col, width in widths.items():
        ws.column_dimensions[col].width = width
    for row in ws.iter_rows(min_row=2):
        row[4].alignment = Alignment(wrap_text=True, vertical="top")
        row[7].alignment = Alignment(wrap_text=True, vertical="top")
        row[8].alignment = Alignment(wrap_text=True, vertical="top")
    ws.freeze_panes = "F2"  # keep the header and the text columns in view

    # Dropdowns, so codes are always spelled the same way.
    last = total + 1
    for col, options in (("F", CLASSES), ("G", NARRATORS)):
        dv = DataValidation(type="list", formula1='"' + ",".join(options) + '"', allow_blank=True)
        dv.error = "Choose from the list."
        ws.add_data_validation(dv)
        dv.add(f"{col}2:{col}{last}")

    cb = wb.create_sheet("Codebook")
    cb.append(["Term", "Definition"])
    for cell in cb[1]:
        cell.font = Font(bold=True)
    for row in CODEBOOK:
        cb.append(row)
    cb.column_dimensions["A"].width = 18
    cb.column_dimensions["B"].width = 100
    for row in cb.iter_rows(min_row=2):
        row[1].alignment = Alignment(wrap_text=True, vertical="top")

    return wb, total


def main():
    parser = argparse.ArgumentParser(description="Make the paragraph coding spreadsheet.")
    parser.add_argument("--stories", default="stories", help="folder of story .txt files")
    parser.add_argument("--output", default="conjure_coding.xlsx", help="spreadsheet to write")
    args = parser.parse_args()

    files = sorted(Path(args.stories).glob("*.txt"),
                   key=lambda p: (story_number(p, 10**6), p.name))
    if not files:
        sys.exit(f"No .txt files found in {args.stories}/")

    print(f"Reading {len(files)} stories from {args.stories}/")
    wb, total = build_workbook(files)
    wb.save(args.output)
    print(f"Wrote {total} paragraphs to {args.output}")


if __name__ == "__main__":
    main()
