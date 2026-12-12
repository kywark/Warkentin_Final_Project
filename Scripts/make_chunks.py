"""
Step 4: Turn the coded spreadsheet into MALLET-ready chunk files.

What this script does:
  1. Reads the Paragraphs tab of your coded spreadsheet (from make_coding_sheet.py).
  2. Groups consecutive paragraphs that share a story, a class and (for mixed, i.e.
     threshold, paragraphs) a position into "runs". Position is opening, closing or
     interruption. The position column is optional; mixed rows without it get a warning.
  3. Splits each run into chunks of about --target words (default 300), breaking
     only between paragraphs, or between sentences when one paragraph is very long.
  4. Merges a leftover chunk under --min words (default 100) into the chunk before it.
  5. Writes each chunk as a .txt file named story_class_number (e.g. 1_frame_01.txt),
     or story_mixed_position_number for thresholds (e.g. 1_mixed_opening_01.txt).
  6. Writes chunk_index.csv, mapping every chunk back to its paragraph IDs.
  7. Writes every paragraph where Annie is listed in "voices" to a separate folder,
     for inferring her topics later (step 9). These are not training documents.
     Paragraphs whose notes contain "listener response" are flagged in the index.

The text is copied exactly as it is in the spreadsheet. Nothing is normalized.

Usage:
  python3 make_chunks.py --sheet conjure_coding.xlsx
  python3 make_chunks.py --sheet conjure_coding.xlsx --target 300 --min 100
"""

import argparse
import csv
import re
import sys
from pathlib import Path

try:
    from openpyxl import load_workbook
except ImportError:
    sys.exit("This script needs openpyxl. Install it with: python3 -m pip install openpyxl")

VALID_CLASSES = {"frame", "dialect", "mixed"}
VALID_POSITIONS = {"opening", "closing", "interruption"}

# Split after . ! or ? (and any closing quote), followed by a space.
SENTENCE_END = re.compile(r"(?<=[.!?])([\"'”’]*)\s+")


def read_paragraphs(sheet_path):
    """Read and check the coded rows."""
    ws = load_workbook(sheet_path)["Paragraphs"]
    rows = ws.iter_rows(values_only=True)
    header = [str(h).strip().lower() if h else "" for h in next(rows)]
    needed = ["story", "para_id", "text", "class", "narrator", "voices"]
    missing = [h for h in needed if h not in header]
    if missing:
        sys.exit(f"The spreadsheet is missing columns: {', '.join(missing)}")
    col = {h: header.index(h) for h in needed}
    for optional in ("position", "notes"):
        if optional in header:
            col[optional] = header.index(optional)

    paras, problems = [], []
    for row in rows:
        # Rows can come back shorter than the header when trailing cells are empty,
        # or entirely empty after edits in Excel. Pad them, and skip rows with no text.
        row = tuple(row) + (None,) * (len(header) - len(row))
        if row[col["text"]] is None or not str(row[col["text"]]).strip():
            continue
        p = {h: row[i] for h, i in col.items()}
        p["class"] = (p["class"] or "").strip().lower()
        p["voices"] = (p["voices"] or "").strip()
        p["narrator"] = (p["narrator"] or "").strip()
        p["position"] = (p.get("position") or "").strip().lower()
        p["notes"] = str(p.get("notes") or "")
        if p["class"] != "mixed":
            p["position"] = ""
        elif p["position"] and p["position"] not in VALID_POSITIONS:
            problems.append(f"story {p['story']}, paragraph {p['para_id']}: position is "
                            f"'{p['position']}' (use opening, closing or interruption)")
        if p["class"] not in VALID_CLASSES:
            problems.append(f"story {p['story']}, paragraph {p['para_id']}: class is "
                            f"'{p['class'] or 'blank'}'")
        paras.append(p)

    if problems:
        print("Every paragraph needs a class (frame, dialect or mixed). Fix these rows first:")
        for line in problems[:30]:
            print("  " + line)
        if len(problems) > 30:
            print(f"  ...and {len(problems) - 30} more")
        sys.exit(1)
    unplaced = [p for p in paras if p["class"] == "mixed" and not p["position"]]
    if unplaced:
        print(f"Note: {len(unplaced)} mixed paragraphs have no position "
              "(opening, closing or interruption). They will be chunked without one.")
    return paras


def runs(paras):
    """Group consecutive paragraphs with the same story, class and position."""
    current = []
    for p in paras:
        key = (p["story"], p["class"], p["position"])
        if current and key != (current[-1]["story"], current[-1]["class"], current[-1]["position"]):
            yield current
            current = []
        current.append(p)
    if current:
        yield current


def pieces(paragraph, target):
    """Yield (text, para_id) pieces. A very long paragraph is split at sentence ends."""
    text = str(paragraph["text"])
    if len(text.split()) <= target * 1.5:
        yield text, paragraph["para_id"]
        return
    # Rebuild sentences with their closing quotes attached.
    parts = SENTENCE_END.split(text)
    sentences = []
    for i in range(0, len(parts), 2):
        quote = parts[i + 1] if i + 1 < len(parts) else ""
        sentences.append(parts[i] + quote)
    buffer = []
    for s in sentences:
        buffer.append(s)
        if len(" ".join(buffer).split()) >= target:
            yield " ".join(buffer), paragraph["para_id"]
            buffer = []
    if buffer:
        yield " ".join(buffer), paragraph["para_id"]


def chunk_run(run, target, minimum):
    """Split one run into chunks of about `target` words."""
    chunks, current = [], []
    for p in run:
        for text, pid in pieces(p, target):
            current.append((text, pid, p))
            if sum(len(t.split()) for t, _, _ in current) >= target:
                chunks.append(current)
                current = []
    if current:
        words = sum(len(t.split()) for t, _, _ in current)
        if chunks and words < minimum:
            chunks[-1].extend(current)  # merge a short leftover into the chunk before
        else:
            chunks.append(current)
    return chunks


def main():
    parser = argparse.ArgumentParser(description="Make MALLET chunk files from the coded sheet.")
    parser.add_argument("--sheet", default="conjure_coding.xlsx", help="your coded spreadsheet")
    parser.add_argument("--out", default="chunks", help="folder for the chunk files")
    parser.add_argument("--annie", default="annie", help="folder for Annie's paragraphs")
    parser.add_argument("--target", type=int, default=300, help="target words per chunk")
    parser.add_argument("--min", type=int, default=100, help="smallest chunk allowed at the end of a run")
    args = parser.parse_args()

    paras = read_paragraphs(args.sheet)
    out, annie_dir = Path(args.out), Path(args.annie)
    out.mkdir(exist_ok=True)
    annie_dir.mkdir(exist_ok=True)

    counters, index_rows = {}, []
    for run in runs(paras):
        story, cls, pos = run[0]["story"], run[0]["class"], run[0]["position"]
        label = f"{cls}_{pos}" if pos else cls
        for chunk in chunk_run(run, args.target, args.min):
            counters[(story, label)] = counters.get((story, label), 0) + 1
            name = f"{story}_{label}_{counters[(story, label)]:02d}.txt"
            text = "\n\n".join(t for t, _, _ in chunk)
            (out / name).write_text(text + "\n", encoding="utf-8")

            para_ids = sorted({pid for _, pid, _ in chunk})
            voices = sorted({v.strip() for _, _, p in chunk for v in p["voices"].split(";") if v.strip()})
            narrators = sorted({p["narrator"] for _, _, p in chunk if p["narrator"]})
            index_rows.append({
                "chunk_file": name, "story": story, "class": cls, "position": pos,
                "words": len(text.split()),
                "para_ids": ";".join(str(i) for i in para_ids),
                "narrators": ";".join(narrators), "voices": ";".join(voices),
                "listener_response": ";".join(str(p["para_id"]) for _, _, p in chunk
                                              if "listener response" in p["notes"].lower()),
            })

    with open("chunk_index.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(index_rows[0].keys()))
        writer.writeheader()
        writer.writerows(index_rows)

    annie_count = 0
    for p in paras:
        if "annie" in [v.strip().lower() for v in p["voices"].split(";")]:
            name = f"{p['story']}_p{int(p['para_id']):03d}.txt"
            (annie_dir / name).write_text(str(p["text"]) + "\n", encoding="utf-8")
            annie_count += 1

    # Summary, so you can see whether the layers are balanced.
    print(f"Wrote {len(index_rows)} chunks to {out}/ and chunk_index.csv")
    for cls in ("frame", "dialect", "mixed"):
        rows = [r for r in index_rows if r["class"] == cls]
        if rows:
            words = [r["words"] for r in rows]
            print(f"  {cls:8s} {len(rows):4d} chunks, {sum(words):6,d} words, "
                  f"chunk size {min(words)} to {max(words)}")
    print(f"Wrote {annie_count} Annie paragraphs to {annie_dir}/")


if __name__ == "__main__":
    main()
