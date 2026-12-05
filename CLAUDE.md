# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

A simulation-first Python engine for the trick-taking card game *Gursch* (a.k.a. Cucumber / Gurka; full rules in `rules.txt`), used to compare playing strategies (MaxN with determinization, SO-ISMCTS, simple heuristic policies) over many simulated games. There is no UI, and machine learning / training is out of scope. The package is named `gursh` (no "c").

## Environment & commands

Use the project venv at `.venv` (Python 3.12). The engine uses only the standard library; `scipy` is needed by the tests and `snakeviz` for viewing profiles. There is no requirements file or packaging config. **pytest is not installed in the venv** — install it (`.venv/bin/pip install pytest`) before running tests.

```bash
# Tournament between agents (main way to evaluate strategies)
.venv/bin/python tournament.py -a highest mixed:maxn=200,mcts=2000,limit=4 -n 500 -j 8 --seed 42
.venv/bin/python tournament.py --help        # agent spec format: name[:key=value,...]

# Timing grid for choose_move_maxn (model 1) / choose_move_mcts (model 2)
.venv/bin/python benchmark.py --model 1 2 --players 2 3 --hands 3 4 --sims 10 50

# Tests (each test file inserts the repo root into sys.path itself)
.venv/bin/python -m pytest tests/
.venv/bin/python -m pytest tests/test_get_legal_moves.py::<test_name>

# Profiling (prof.out in repo root is viewed with snakeviz)
.venv/bin/python -m cProfile -o prof.out tournament.py ... && .venv/bin/snakeviz prof.out
```

`tests/test_determinize.py` is stale (marked `#TODO fix this entire shit`): it still uses the removed `hand_info` field and an old `determinize_state(state, self_index)` signature, so it fails against the current engine.

## Architecture

State and rules are split into plain data + free functions (not methods on an engine object):

- **`gursh/state.py`** — `State` dataclass (mutable, no rules). Cards are plain ints 2–14 (A=14). `ObservableState` is a per-viewer view where opponents' cards are `None`; `state_from_observable` turns it back into a `State` with `-1` placeholders, which is what agents pass into search.
- **`gursh/engine.py`** — all rules as functions over `State`:
  - `get_legal_moves`, `apply_action` (copies) / `apply_action_inplace` (used in MCTS rollouts for speed), `get_utilities`.
  - `unknown_pool` + `determinize_state`: sample opponents' hidden hands from the cards not seen by `current_player`, honoring `min_value` constraints.
- **`gursh/minmax.py`** — perfect-information MaxN with a transposition table keyed by `_state_key`; `choose_move_maxn` averages MaxN values over many determinizations.
- **`gursh/mcts.py`** — single-observer ISMCTS (`choose_move_mcts`): one determinization per iteration, UCB using per-child `availability` instead of parent visits, utilities scaled to ~[-1, 1]. Returns root visit counts.
- **`gursh/policies.py`** — cheap heuristic `POLICIES` dict (`highest`, `random`, `dump`, `keeplow`), used both as standalone agents and as MCTS rollout policies.
- **`gursh/agents.py`** — the agent interface is `get_action(obs: ObservableState, legal_moves) -> move`. `SearchAgent` uses MaxN when the hand size ≤ `maxn_limit`, otherwise MCTS (`maxn_limit=99` → pure MaxN, `0` → pure MCTS).
- **`tournament.py`** — `AGENT_TYPES` registry maps spec names to agent constructors + parameter parsers; games run in a multiprocessing pool with seat rotation. Add new agent types here to make them usable from the CLI.

### Implicit state conventions (easy to break)

- Moves are tuples of ints. A round is `len(hands)` moves; whether a move is a lead or a response is derived from `len(played_moves) % n_players` (there is no explicit "played this round" field).
- On a lead, `move_length` is set; responders must play `move_length` cards all `>= highest_value`, or else their lowest `move_length` cards.
- `min_value[i]` is public knowledge: when player `i` plays below the highest value (forced lowest), all their remaining cards are known to be `>= max(that move)`. `determinize_state` relies on it.
- When the game ends, `apply_action_inplace` deliberately does **not** advance `current_player`; `get_utilities` uses that to map the last `n` played moves back to seats.
- Scoring (`get_utilities`): the player whose final-trick cards have the highest sum pays that value to every other player; ties split the cost; always zero-sum.
- `minmax._state_key` includes the partial round's moves only in the final round — any new `State` field that affects outcomes must also be added to this key, or the cache returns wrong values.

The "sevens are jokers" variant described in `rules.txt` is not implemented yet (see `TODO.txt`). `old_stuff/` holds earlier prototypes and is not used.
