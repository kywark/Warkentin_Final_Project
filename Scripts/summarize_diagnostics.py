"""
Summarize MALLET diagnostics files: one row per topic with its size, coherence and
top words, so you can compare topic counts (k) quickly.

Reads the --diagnostics-file output of train-topics. Prints a table for each file
and saves a CSV next to it.

Usage:
  python3 summarize_diagnostics.py 300/sweep_s1/k7_diagnostics.xml
  python3 summarize_diagnostics.py 300/sweep_s1/k*_diagnostics.xml
  python3 summarize_diagnostics.py --hide hide_words.txt 300/sweep_s1/k13_diagnostics.xml
"""

import argparse
import csv
import re
import xml.etree.ElementTree as ET
from pathlib import Path


def k_of(path):
    m = re.search(r"k(\d+)", path.name)
    return int(m.group(1)) if m else 0


def main():
    parser = argparse.ArgumentParser(description="Summarize MALLET diagnostics.")
    parser.add_argument("files", nargs="+")
    parser.add_argument("--hide", help="optional hide_words.txt, to filter the words shown")
    parser.add_argument("--words", type=int, default=8)
    args = parser.parse_args()

    hide = set()
    if args.hide:
        hide = {w.strip().lower() for w in Path(args.hide).read_text(encoding="utf-8").splitlines()
                if w.strip()}

    summary = []
    for path in sorted(map(Path, args.files), key=k_of):
        root = ET.parse(path).getroot()
        topics = root.findall("topic")
        total = sum(float(t.get("tokens", 0)) for t in topics) or 1
        rows = []
        for t in topics:
            words = [w.text for w in t.findall("word") if w.text and w.text not in hide]
            rows.append({
                "topic": t.get("id"),
                "share": float(t.get("tokens", 0)) / total,
                "tokens": float(t.get("tokens", 0)),
                "coherence": float(t.get("coherence", "nan")),
                "exclusivity": float(t.get("exclusivity", "nan")),
                "words": " ".join(words[: args.words]),
            })

        print(f"\n{path.name}: {len(rows)} topics")
        print(f"{'topic':>5} {'share':>6} {'tokens':>7} {'coher.':>8} {'excl.':>6}   top words")
        for r in rows:
            print(f"{r['topic']:>5} {r['share']:6.1%} {r['tokens']:7.0f} {r['coherence']:8.1f} "
                  f"{r['exclusivity']:6.2f}   {r['words']}")

        out = path.with_suffix(".csv")
        with open(out, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)

        coh = [r["coherence"] for r in rows]
        smallest = min(r["tokens"] for r in rows)
        # Per-pair coherence is computed topic by topic, since a small topic can list
        # fewer than the requested number of top words.
        per_pair, counts = [], []
        for t in topics:
            n = len(t.findall("word"))
            counts.append(n)
            pairs = n * (n - 1) / 2
            if pairs:
                per_pair.append(float(t.get("coherence", "nan")) / pairs)
        excl = [r["exclusivity"] for r in rows]
        summary.append((k_of(path), sum(coh) / len(coh), smallest,
                        sum(per_pair) / len(per_pair), sum(excl) / len(excl), min(counts)))

    if len(summary) > 1:
        print("\nAcross k:")
        print(f"{'k':>4} {'mean coherence':>15} {'per word pair':>14} {'mean excl.':>11} {'smallest topic (tokens)':>24}")
        for k, mc, sm, pp, ex, nw in summary:
            print(f"{k:>4} {mc:15.1f} {pp:14.3f} {ex:11.2f} {sm:24.0f}")
        out = Path(args.files[0]).parent / "diagnostics_across_k.csv"
        with open(out, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["k", "mean_coherence", "mean_coherence_per_word_pair", "mean_exclusivity",
                        "smallest_topic_tokens", "fewest_top_words_in_a_topic"])
            for k, mc, sm, pp, ex, nw in summary:
                w.writerow([k, round(mc, 1), round(pp, 3), round(ex, 3), int(sm), nw])
        print(f"\nSaved {out}")


if __name__ == "__main__":
    main()
