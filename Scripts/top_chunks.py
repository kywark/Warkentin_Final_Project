"""
List the chunks where a topic is strongest, for close reading.

For one topic in one model, prints the top chunks with their layer, the topic's
proportion in each, and the opening of the chunk's text. If chunk_index.csv is
given, also prints the paragraph IDs, so you can find the passage in your
coding spreadsheet.

Usage:
  python3 top_chunks.py --doctopics 300/sweep_s1/k13_doctopics.txt --topic 1 \
      --chunks 300/3chunks_nc --index 300/chunk_index.csv
  python3 top_chunks.py ... --topic 1 --layer mixed     # only mixed chunks
"""

import argparse
import csv
import re
from pathlib import Path

LAYER = re.compile(r"_(frame|mixed|dialect)(?:_[a-z]+)?_\d+\.txt$")


def main():
    p = argparse.ArgumentParser(description="Top chunks for a topic.")
    p.add_argument("--doctopics", required=True)
    p.add_argument("--topic", type=int, required=True)
    p.add_argument("--chunks", required=True, help="folder with the chunk .txt files")
    p.add_argument("--index", help="optional chunk_index.csv")
    p.add_argument("--n", type=int, default=5, help="how many chunks to show")
    p.add_argument("--layer", choices=["frame", "mixed", "dialect"], help="limit to one layer")
    p.add_argument("--chars", type=int, default=300, help="characters of text to show")
    args = p.parse_args()

    index = {}
    if args.index:
        with open(args.index, encoding="utf-8") as f:
            for row in csv.DictReader(f):
                index[row["chunk_file"]] = row

    scores = []
    for line in Path(args.doctopics).read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        parts = line.split()
        name = Path(parts[1].replace("file:", "")).name
        values = parts[2:]
        prop = 0.0
        if any(v.isdigit() for v in values):
            # (topic, proportion) pairs
            for i in range(0, len(values) - 1, 2):
                if int(values[i]) == args.topic:
                    prop = float(values[i + 1])
        elif args.topic < len(values):
            # every topic's proportion, in order
            prop = float(values[args.topic])
        m = LAYER.search(name)
        layer = m.group(1) if m else "?"
        if args.layer and layer != args.layer:
            continue
        scores.append((prop, name, layer))

    scores.sort(reverse=True)
    for rank, (prop, name, layer) in enumerate(scores[: args.n], start=1):
        text = (Path(args.chunks) / name).read_text(encoding="utf-8").replace("\n", " ")
        paras = index.get(name, {}).get("para_ids", "")
        print(f"\n{rank}. {name}   [{layer}]   topic {args.topic}: {prop:.1%}")
        if paras:
            print(f"   paragraphs: {paras}")
        print(f"   {text[: args.chars]}...")


if __name__ == "__main__":
    main()
