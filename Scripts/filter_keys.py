"""
Hide very frequent words from MALLET keys files, for reading and display only.
The models are not changed.

Reads a list of words to hide (one per line) and writes a filtered copy of each
keys file, next to the original, ending in _filtered.txt. Each topic keeps its
number and weight, followed by its remaining top words.

Usage:
  python3 filter_keys.py --hide hide_words.txt 300/sweep_s1/k7_keys.txt 300/sweep_s1/k13_keys.txt
  python3 filter_keys.py --hide hide_words.txt 300/sweep_s1/k*_keys.txt      # every k
"""

import argparse
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description="Filter frequent words out of keys files.")
    parser.add_argument("keys", nargs="+", help="one or more keys files")
    parser.add_argument("--hide", default="hide_words.txt", help="words to hide, one per line")
    parser.add_argument("--show", type=int, default=30, help="words to keep per topic")
    args = parser.parse_args()

    hide = {w.strip().lower() for w in Path(args.hide).read_text(encoding="utf-8").splitlines()
            if w.strip()}
    print(f"Hiding {len(hide)} words listed in {args.hide}")

    for path in map(Path, args.keys):
        if path.name.endswith("_filtered.txt"):
            continue
        lines = []
        for line in path.read_text(encoding="utf-8").splitlines():
            parts = line.split("\t")
            if len(parts) < 3:
                continue
            kept = [w for w in parts[2].split() if w not in hide][: args.show]
            lines.append(f"{parts[0]}\t{parts[1]}\t{' '.join(kept)}")
        out = path.with_name(path.stem + "_filtered.txt")
        out.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"  {out}")


if __name__ == "__main__":
    main()
