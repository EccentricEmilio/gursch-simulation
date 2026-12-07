#!/usr/bin/env bash
# Runs one tournament for every combination of the parameters below and writes
# each tournament's summary (tournament.py --json) to its own JSON file in
#   output/tournaments/<RUN_NAME>/
#
# Usage:
#   ./run_tournaments.sh
#   RUN_NAME=big-sweep ./run_tournaments.sh         # write to another folder
#   PYTHON=.venv/bin/python ./run_tournaments.sh    # force an interpreter
#
# On Windows, run it from Git Bash (bash run_tournaments.sh); the Windows venv
# layout (.venv/Scripts/python.exe) is picked up automatically.
#
# Resumable: tournaments whose JSON file already exists in the folder are
# skipped, so after Ctrl+C just run the script again with the same RUN_NAME.
# File names include every setting that affects results (also games and seed),
# so changing a parameter runs new tournaments instead of reusing old ones.
# To start over, delete the folder or pick a new RUN_NAME.
#
# Edit the lists below to choose what to sweep. Every list may hold one or more
# values; the number of tournaments is the product of all list lengths.

set -uo pipefail
cd "$(dirname "$0")"

# ---------------------------------------------------------------------------
# Parameters
# ---------------------------------------------------------------------------

# Search agent under test ("mixed": MaxN for hands <= limit cards, MCTS otherwise).
# limit=0 -> pure MCTS, limit=99 -> pure MaxN (slow for big hands).
MAXN_SIMS=(100 200)
MCTS_ITERS=(1000 2000)
MCTS_C=(0.7)
LIMITS=(4)
ROLLOUTS=(random highest)      # random | highest | dump | keeplow

# Opponent filling every other seat: highest | random | keeplow, or any agent spec.
OPPONENTS=(highest random)

PLAYER_COUNTS=(2 3)            # total players, including the search agent
HAND_SIZES=(5 7)

NUM_GAMES=100
WORKERS=6                      # 0 = all CPUs
SEED=42                        # same seed for every tournament, so they all play the same deals

RUN_NAME="${RUN_NAME:-sweep}"  # results go to output/tournaments/$RUN_NAME/

# ---------------------------------------------------------------------------

if [[ -z "${PYTHON:-}" ]]; then
    if command -v pypy3 >/dev/null 2>&1; then PYTHON=pypy3
    elif [[ -x .venv/bin/python ]]; then PYTHON=.venv/bin/python             # Linux / macOS venv
    elif [[ -x .venv/Scripts/python.exe ]]; then PYTHON=.venv/Scripts/python.exe  # Windows venv (Git Bash)
    else PYTHON=python3; fi
fi

OUT_DIR="output/tournaments/$RUN_NAME"
mkdir -p "$OUT_DIR"
rm -f "$OUT_DIR"/*.json.tmp     # leftovers from a tournament that was interrupted

fmt_time() {   # seconds -> "1h 02m 03s"
    local t=$1
    if (( t >= 3600 )); then printf '%dh %02dm %02ds' $((t / 3600)) $((t % 3600 / 60)) $((t % 60))
    elif (( t >= 60 )); then printf '%dm %02ds' $((t / 60)) $((t % 60))
    else printf '%ds' "$t"; fi
}

# Build every combination first, dropping deals that don't fit in the deck.
combos=(); skipped=0; existing=0
for players in "${PLAYER_COUNTS[@]}"; do
for hand in "${HAND_SIZES[@]}"; do
for opponent in "${OPPONENTS[@]}"; do
for limit in "${LIMITS[@]}"; do
for maxn in "${MAXN_SIMS[@]}"; do
for mcts in "${MCTS_ITERS[@]}"; do
for c in "${MCTS_C[@]}"; do
for rollout in "${ROLLOUTS[@]}"; do
    if (( players * hand > 52 )); then
        echo "skip: $players players x $hand cards exceeds the deck"
        skipped=$((skipped + 1))
        continue
    fi
    name="p${players}_h${hand}_vs-${opponent}_maxn${maxn}_mcts${mcts}_c${c}_lim${limit}_${rollout}_n${NUM_GAMES}_seed${SEED}"
    name="${name//[^A-Za-z0-9._-]/-}"     # keep file names safe for any opponent spec
    if [[ -f "$OUT_DIR/$name.json" ]]; then
        existing=$((existing + 1))
        continue
    fi
    combos+=("$name $players $hand $opponent $limit $maxn $mcts $c $rollout")
done; done; done; done; done; done; done; done

# Run them in random order. Each tournament uses the same SEED, so the order
# doesn't change any result, but it makes the average time of the finished
# tournaments a fair estimate for the remaining ones (cheap and expensive
# settings are spread out instead of all the slow ones coming last).
if (( ${#combos[@]} > 0 )); then
    mapfile -t combos < <(printf '%s\n' "${combos[@]}" | shuf)
fi

total=${#combos[@]}
echo "Writing JSON to $OUT_DIR"
if (( existing > 0 )); then
    echo "Resuming: $existing tournaments already have results and are skipped"
fi
if (( total == 0 )); then
    echo "Nothing to run: every tournament already has a result."
    exit 0
fi
echo "Running $total tournaments ($NUM_GAMES games each) with $PYTHON"
echo "ETA is shown after the first tournament and gets more accurate as more finish."

trap 'echo; echo "Interrupted. Finished tournaments are saved; run the script again (same RUN_NAME) to resume."; exit 130' INT

start=$SECONDS; done_count=0; failed=0
for (( i = 1; i <= total; i++ )); do
    read -r name players hand opponent limit maxn mcts c rollout <<< "${combos[i - 1]}"

    agent="mixed:maxn=$maxn,mcts=$mcts,c=$c,limit=$limit,rollout=$rollout"
    agents=("$agent")
    for (( s = 1; s < players; s++ )); do agents+=("$opponent"); done

    echo
    echo "[$i/$total] $name"
    t0=$SECONDS
    # Write to a .tmp file and rename only on success, so an interrupted or
    # failed tournament never leaves a JSON file that would be skipped later.
    if "$PYTHON" tournament.py -a "${agents[@]}" -n "$NUM_GAMES" --hand-size "$hand" \
            -j "$WORKERS" --seed "$SEED" --json "$OUT_DIR/$name.json.tmp"; then
        mv "$OUT_DIR/$name.json.tmp" "$OUT_DIR/$name.json"
    else
        rm -f "$OUT_DIR/$name.json.tmp"
        echo "[$i/$total] FAILED: $name"
        failed=$((failed + 1))
    fi
    done_count=$i

    elapsed=$((SECONDS - start))
    remaining=$(( elapsed * (total - done_count) / done_count ))
    msg="[$i/$total] took $(fmt_time $((SECONDS - t0))) | elapsed $(fmt_time $elapsed)"
    if (( done_count < total )); then
        msg+=" | ETA $(fmt_time $remaining) (done ~$(date -d "+$remaining seconds" +%H:%M))"
    fi
    echo "$msg"
done

echo
echo "Done in $(fmt_time $((SECONDS - start))): $((total - failed)) succeeded, $failed failed, $existing already done, $skipped skipped (too many cards). Results in $OUT_DIR"
(( failed == 0 ))
