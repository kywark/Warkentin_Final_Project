#!/bin/bash
# Topic-count sweep for The Conjure Woman.
# Re-imports the chunks with the current names.txt, then trains one model for every
# k from 2 to 20, plus 25, 30 and 35, all with the same seed.
#
# Run from chesnutt_project:
#   bash run_sweep.sh
#
# Change the settings below to run another condition (e.g. a different seed or
# chunk folder) into a separate output folder.

MALLET="mallet-2.1.1/bin/mallet"
CHUNKS="300/3chunks_nc"
NAMES="names.txt"
SEED=1
OUT="300/sweep_s${SEED}"
TOPIC_COUNTS="$(seq 2 20) 25 30 35"

set -e
mkdir -p "$OUT"
LOG="$OUT/commands.txt"
echo "Sweep started $(date)" > "$LOG"

# 1. Import (names are removed here, so this picks up any edits to names.txt).
IMPORT=("$MALLET" import-dir --input "$CHUNKS" --output "$OUT/conjure.mallet"
        --keep-sequence --token-regex "[\p{L}']+" --stoplist-file "$NAMES")
echo "${IMPORT[*]}" >> "$LOG"
"${IMPORT[@]}"

# 2. Train one model per topic count.
for K in $TOPIC_COUNTS; do
  echo "Training k=$K (seed $SEED)..."
  TRAIN=("$MALLET" train-topics --input "$OUT/conjure.mallet" --num-topics "$K"
         --optimize-interval 20 --num-iterations 2000 --random-seed "$SEED"
         --num-top-words 200
         --output-topic-keys "$OUT/k${K}_keys.txt"
         --output-doc-topics "$OUT/k${K}_doctopics.txt"
         --word-topic-counts-file "$OUT/k${K}_wtc.txt"
         --output-state "$OUT/k${K}_state.gz"
         --inferencer-filename "$OUT/k${K}.inf"
	--diagnostics-file 300/sweep_s1/k${K}_diagnostics.xml)
  echo "${TRAIN[*]}" >> "$LOG"
  "${TRAIN[@]}" > "$OUT/k${K}_log.txt" 2>&1
done

echo "Sweep finished $(date)" >> "$LOG"
echo "Done. Models are in $OUT/ and the exact commands are in $LOG"
