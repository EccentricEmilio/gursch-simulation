# Gursch Simulation

A Python engine for the card game *Gursch* (also called Cucumber or Gurka), built to
simulate many games between different playing strategies and compare how well they do.
There is no user interface: games are played between automated agents from the command line.

The rules are in [`rules.txt`](rules.txt).

## Setup

Requires Python 3.12. The engine uses only the standard library; the tests also need `pytest` and `scipy`.

```bash
python -m venv .venv
.venv/bin/pip install pytest scipy
```

## Usage

### Tournaments

`tournament.py` plays a series of games between agents and prints statistics per agent
(utility, decision times). Seats rotate between games by default, so no agent always leads first.

```bash
python tournament.py                                   # default matchup, 50 games
python tournament.py -a highest mixed:maxn=200,mcts=2000,limit=4 -n 500
python tournament.py -a random highest mcts:iters=1000 --hand-size 5 -j 8 --seed 42
python tournament.py -n 200 --csv games.csv --json summary.json
```

Agent spec format: `name[:key=value,key=value]`

| Agent | Parameters | Strategy |
|---|---|---|
| `highest`, `random`, `keeplow` | none | Simple fixed rules (`gursh/policies.py`) |
| `maxn` | `sims` | MaxN game-tree search, averaged over sampled opponent hands |
| `mcts` | `iters`, `c`, `rollout` | Monte Carlo tree search over sampled opponent hands |
| `mixed` | `maxn`, `mcts`, `c`, `limit`, `rollout` | MaxN when the hand has at most `limit` cards, MCTS otherwise |

Run `python tournament.py --help` for all options.

### Benchmark

`benchmark.py` times a single move decision for MaxN and MCTS across player counts,
hand sizes and simulation counts:

```bash
python benchmark.py --model 1 2 --players 2 3 --hands 3 4 --sims 10 50 --budget 10
```

### Tests

```bash
python -m pytest tests/
```

## Code layout

- `gursh/state.py`: `State`, the full game data, and `ObservableState`, one player's view with opponents' cards hidden.
- `gursh/engine.py`: the rules as functions: legal moves, applying a move, scoring, and sampling hidden hands.
- `gursh/policies.py`, `gursh/minmax.py`, `gursh/mcts.py`: the strategies.
- `gursh/agents.py`: agents that pick a move given an `ObservableState` and the legal moves.

Cards are plain integers from 2 to 14 (ace = 14). A move is a tuple of cards.

## Not implemented

- The variant where sevens act as jokers (described in `rules.txt`).
