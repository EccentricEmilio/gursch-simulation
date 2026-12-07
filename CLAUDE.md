# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

A simulation-first Python engine for the trick-taking card game *Gursch* (a.k.a. Cucumber / Gurka; full rules in `documentation/rules.txt`), used to compare playing strategies (MaxN with determinization, SO-ISMCTS, simple heuristic policies) over many simulated games. There is no UI, and machine learning / training is out of scope. The package is named `gursh` (no "c").

## Environment & commands

Use the project venv at `.venv` (Python 3.12). The engine uses only the standard library; `scipy` is needed by the tests and `snakeviz` for viewing profiles. Dependencies are pinned in `documentation/requirements.txt`; there is no packaging config. `tournament.py` is meant to be run with PyPy (`pypy3`) for speed.

```bash
# Tournament between agents (main way to evaluate strategies)
.venv/bin/python tournament.py -a highest mixed:maxn=200,mcts=2000,limit=4 -n 500 -j 8 --seed 42
.venv/bin/python tournament.py --help        # agent spec format: name[:key=value,...]

# Tests (configured in pytest.ini: repo root on the import path, tests/ collected)
.venv/bin/python -m pytest
.venv/bin/python -m pytest tests/test_get_legal_moves.py::test_exact_moves
.venv/bin/python -m pytest "tests/test_get_legal_moves.py::test_exact_moves[response-cannot-beat]"

# Profiling (outputs go in output/)
.venv/bin/python -m cProfile -o output/prof.out tournament.py ... && .venv/bin/snakeviz output/prof.out
```

`test_determinize.py` is seeded and includes chi-square checks that the sampler deals uniformly; keep it passing when changing `determinize_state` or `unknown_pool`. Test conventions: plain `assert` with a message (no `print`), cases via `pytest.mark.parametrize` with readable `id`s, every randomized test seeded, no `sys.path` hacks or `__main__` runners.

## Architecture

State and rules are split into plain data + free functions (not methods on an engine object):

- **`gursh/state.py`** — `State` dataclass (mutable, no rules). Cards are plain ints 2–14 (A=14). Each hand is an immutable tuple sorted ascending, so `State.copy()` shares hand tuples and applying a move replaces only the mover's tuple. `ObservableState` is a per-viewer view where opponents' cards are `None`; `state_from_observable` turns it back into a `State` with `-1` placeholders, which is what agents pass into search.
- **`gursh/engine.py`** — all rules as functions over `State`:
  - `get_legal_moves`, `apply_action` (copies) / `apply_action_inplace` (used in MCTS rollouts for speed), `get_utilities`.
  - `unknown_pool` + `determinize_state`: sample opponents' hidden hands from the cards not seen by `current_player`, honoring `min_value` constraints. `unknown_pool` returns the pool sorted ascending and `determinize_state` relies on that (it bisects for each bound and deals with a partial Fisher-Yates).
- **`gursh/minmax.py`** — perfect-information MaxN with a transposition table keyed by `_state_key`; `choose_move_maxn` averages MaxN values over many determinizations.
- **`gursh/mcts.py`** — single-observer ISMCTS (`choose_move_mcts`): one determinization per iteration, UCB using per-child `availability` instead of parent visits, utilities scaled to ~[-1, 1]. Returns root visit counts.
- **`gursh/policies.py`** — cheap heuristic `POLICIES` dict (`highest`, `random`, `dump`, `keeplow`), used both as standalone agents and as MCTS rollout policies. A policy is `policy(state) -> move` and computes its move straight from the hand (only `random` enumerates legal moves); `tests/test_policies.py` checks each one against picking the best of `get_legal_moves` by its key.
- **`gursh/agents.py`** — the agent interface is `get_action(obs: ObservableState, legal_moves) -> move`. `SearchAgent` uses MaxN when the hand size ≤ `maxn_limit`, otherwise MCTS (`maxn_limit=99` → pure MaxN, `0` → pure MCTS).
- **`tournament.py`** — `AGENT_TYPES` registry maps spec names to agent constructors + parameter parsers; games run in a multiprocessing pool with seat rotation. Add new agent types here to make them usable from the CLI.

### Implicit state conventions (easy to break)

- Hands are sorted tuples, never lists: `get_legal_moves`, the policies and `minmax._state_key` rely on it (no re-sorting), and anything building a `State` by hand must pass sorted tuples (`create_new_state` sorts for you).
- Moves are tuples of ints. A round is `len(hands)` moves; whether a move is a lead or a response is derived from `len(played_moves) % n_players` (there is no explicit "played this round" field).
- On a lead, `move_length` is set; responders must play `move_length` cards all `>= highest_value`, or else their lowest `move_length` cards.
- `min_value[i]` is public knowledge: when player `i` plays below the highest value (forced lowest), all their remaining cards are known to be `>= max(that move)`. `determinize_state` relies on it.
- When the game ends, `apply_action_inplace` deliberately does **not** advance `current_player`; `get_utilities` uses that to map the last `n` played moves back to seats.
- Scoring (`get_utilities`): the player whose final-trick cards have the highest sum pays that value to every other player; ties split the cost; always zero-sum.
- `minmax._state_key` includes the partial round's moves only in the final round — any new `State` field that affects outcomes must also be added to this key, or the cache returns wrong values.

The "sevens are jokers" variant described in `documentation/rules.txt` is not implemented and currently out of scope. Planned work, ranked by priority, is in `documentation/TODO.txt`; notes and results are also in `documentation/`.
