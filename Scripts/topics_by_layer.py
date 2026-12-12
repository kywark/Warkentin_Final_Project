"""
Average topic proportions by narrative layer (frame, mixed, dialect).

Reads a MALLET doc-topics file and its keys file, works out each chunk's layer from
its filename (e.g. 3_mixed_opening_01.txt), and prints, for every topic, its first
words and its average share in frame, mixed and dialect chunks. Also saves a CSV.

Usage:
  python3 topics_by_layer.py --doctopics 300/models/k7_s1_doctopics.txt \
                             --keys 300/models/k7_s1_keys.txt
"""

import argparse
import csv
import re
import sys
from collections import defaultdict
from pathlib import Path

LAYERS = ["frame", "mixed", "dialect"]
LAYER_IN_NAME = re.compile(r"_(frame|mixed|dialect)(?:_[a-z]+)?_\d+\.txt$")


def read_keys(path):
    words = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        parts = line.split("\t")
        if len(parts) >= 3:
            words[int(parts[0])] = parts[2].split()
    return words


def read_doctopics(path, num_topics):
    """Handle both MALLET formats: all proportions in order, or (topic, proportion) pairs."""
    docs = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        parts = line.split()
        name = parts[1]
        values = parts[2:]
        props = [0.0] * num_topics
        if len(values) == num_topics:
            props = [float(v) for v in values]
        else:
            for i in range(0, len(values) - 1, 2):
                props[int(values[i])] = float(values[i + 1])
        docs.append((Path(name.replace("file:", "")).name, props))
    return docs


def main():
    parser = argparse.ArgumentParser(description="Topic shares by narrative layer.")
    parser.add_argument("--doctopics", required=True)
    parser.add_argument("--keys", required=True)
    parser.add_argument("--words", type=int, default=10, help="words to show per topic")
    args = parser.parse_args()

    keys = read_keys(args.keys)
    k = len(keys)
    docs = read_doctopics(args.doctopics, k)

    totals = {layer: [0.0] * k for layer in LAYERS}
    counts = defaultdict(int)
    skipped = 0
    for name, props in docs:
        m = LAYER_IN_NAME.search(name)
        if not m:
            skipped += 1
            continue
        layer = m.group(1)
        counts[layer] += 1
        for t in range(k):
            totals[layer][t] += props[t]
    if not counts:
        sys.exit("No chunk filenames matched story_layer_number.txt. Check the doc-topics file.")

    means = {layer: [totals[layer][t] / counts[layer] if counts[layer] else 0 for t in range(k)]
             for layer in LAYERS}

    print(f"{len(docs) - skipped} chunks: " + ", ".join(f"{l} {counts[l]}" for l in LAYERS))
    print(f"\n{'topic':>5}  {'frame':>6} {'mixed':>6} {'dialect':>7}   top words")
    for t in range(k):
        row = "  ".join(f"{means[l][t]:6.1%}" for l in LAYERS)
        print(f"{t:>5}  {row}   {' '.join(keys[t][:args.words])}")

    out = Path(args.doctopics).with_name(Path(args.doctopics).stem + "_by_layer.csv")
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["topic", "frame", "mixed", "dialect", "top_words"])
        for t in range(k):
            w.writerow([t] + [round(means[l][t], 4) for l in LAYERS] + [" ".join(keys[t][:20])])
    print(f"\nSaved {out}")


if __name__ == "__main__":
    main()
