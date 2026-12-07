"""
Test suite for gursh.engine.determinize_state (and unknown_pool).

determinize_state(state, pool) samples hidden hands for every player other
than state.current_player, from the cards that player has not seen, while
respecting each opponent's public min_value bound.

Two kinds of check:

1. Invariant checks: true on EVERY call. States are produced by playing a
   random number of random legal moves, so they carry realistic min_value
   constraints. Checks: the input state is not mutated, the current player's
   hand and all public fields are unchanged, hand sizes are preserved, every
   sampled card respects that opponent's min_value, and the sampled cards
   come out of the unknown pool (no card invented or used twice).

2. Statistical checks: invariants can't catch a *biased* sampler. These run
   many determinizations from one fixed state and compare, with a chi-square
   goodness-of-fit test, how many copies of a given rank land in the target
   opponent's hand against the hypergeometric distribution of a uniform deal.
   Covered both without constraints and with a min_value bound (where the
   deal should be uniform over the cards >= the bound).

Tests are seeded so they are deterministic.
"""
import random
from collections import Counter

import pytest
from scipy.stats import hypergeom, chisquare

from gursh import engine
from gursh.state import State, create_new_state


PLAYER_COUNTS = [2, 3, 4]


def _random_midgame_state(rng: random.Random, player_count: int) -> State:
    '''Deal a game and play a random number of random legal moves.'''
    hand_size = rng.randint(2, 8)
    state = create_new_state(player_count=player_count, hand_size=hand_size)
    for _ in range(rng.randrange(player_count * hand_size)):
        if state.is_game_over():
            break
        engine.apply_action_inplace(state, rng.choice(engine.get_legal_moves(state)))
    return state


@pytest.mark.parametrize("player_count", PLAYER_COUNTS)
def test_unknown_pool(player_count: int) -> None:
    rng = random.Random(player_count)
    for _ in range(200):
        state = _random_midgame_state(rng, player_count)
        pool = Counter(engine.unknown_pool(state))
        own = Counter(state.hands[state.current_player])
        played = Counter(c for move in state.played_moves for c in move)
        others = Counter(c for i, h in enumerate(state.hands)
                         if i != state.current_player for c in h)

        # pool + what the viewer has seen is the full deck
        assert pool + own + played == engine.FULL_DECK
        # the real hidden hands are drawn from the pool
        assert not (others - pool)


@pytest.mark.parametrize("player_count", PLAYER_COUNTS)
def test_determinize_state_invariants(player_count: int) -> None:
    rng = random.Random(100 + player_count)
    random.seed(100 + player_count)
    for _ in range(1000):
        state = _random_midgame_state(rng, player_count)
        if state.is_game_over():
            continue
        me = state.current_player
        n = len(state.hands)
        before = state.copy()
        pool = engine.unknown_pool(state)

        # sanity: the real hidden hands satisfy the public min_value bounds,
        # so the sampler always has at least one valid assignment
        for i in range(n):
            assert all(c >= state.min_value[i] for c in state.hands[i])

        det = engine.determinize_state(state, pool)

        assert state == before, "determinize_state mutated its input state"
        assert det.hands[me] == state.hands[me], "current player's hand changed"
        for field in ("min_value", "current_player", "played_moves",
                      "highest_value", "move_length", "round_leader"):
            assert getattr(det, field) == getattr(state, field), f"{field} changed"

        for i in range(n):
            assert len(det.hands[i]) == len(state.hands[i]), (
                f"player {i} hand size changed: "
                f"{len(state.hands[i])} -> {len(det.hands[i])}"
            )
            assert isinstance(det.hands[i], tuple) and list(det.hands[i]) == sorted(det.hands[i]), (
                f"player {i} hand {det.hands[i]!r} is not a sorted tuple"
            )
            if i != me:
                assert all(c >= state.min_value[i] for c in det.hands[i]), (
                    f"player {i} got {det.hands[i]}, below min_value {state.min_value[i]}"
                )

        sampled = Counter(c for i, h in enumerate(det.hands) if i != me for c in h)
        assert not (sampled - Counter(pool)), (
            f"sampled cards {sampled} not contained in unknown pool"
        )


def _merge_tail_categories(obs: list[float], exp: list[float], min_expected: float = 5.0):
    """
    Merge categories from the sparse tail inward until every category has
    expected count >= min_expected (rule of thumb for the chi-square
    approximation to be valid).
    """
    obs = list(obs)
    exp = list(exp)
    while len(exp) > 1 and exp[-1] < min_expected:
        exp[-2] += exp[-1]
        obs[-2] += obs[-1]
        exp.pop()
        obs.pop()
    return obs, exp


def _check_distribution(state: State, target: int, trials: int, alpha: float,
                        n_marker_ranks: int = 3) -> None:
    '''
    For a few marker ranks, compare how many copies land in target's sampled
    hand with the hypergeometric distribution over the cards target may hold
    (those in the unknown pool that are >= min_value[target]).
    Each rank gets its own test at level alpha / n_marker_ranks (Bonferroni).
    '''
    pool = engine.unknown_pool(state)
    bound = state.min_value[target]
    eligible = Counter(c for c in pool if c >= bound)
    eligible_size = sum(eligible.values())
    target_size = len(state.hands[target])

    marker_ranks = sorted(r for r, k in eligible.items() if k >= 2)[:n_marker_ranks]
    assert marker_ranks, "test setup has no eligible marker ranks"

    max_k = min(4, target_size)
    observed = {r: [0] * (max_k + 1) for r in marker_ranks}
    for _ in range(trials):
        det = engine.determinize_state(state, pool)
        counts = Counter(det.hands[target])
        for r in marker_ranks:
            observed[r][min(counts.get(r, 0), max_k)] += 1

    per_test_alpha = alpha / len(marker_ranks)
    for r in marker_ranks:
        expected = [hypergeom.pmf(k, eligible_size, eligible[r], target_size) * trials
                    for k in range(max_k + 1)]
        obs, exp = _merge_tail_categories(observed[r], expected)
        # chisquare needs sum(f_obs) == sum(f_exp)
        exp = [e * sum(obs) / sum(exp) for e in exp]
        _, p_value = chisquare(f_obs=obs, f_exp=exp)
        assert p_value >= per_test_alpha, (
            f"rank {r}: observed {obs} vs expected {[round(float(e), 1) for e in exp]}, "
            f"p={p_value:.5f} < {per_test_alpha:.5f}: sampler looks biased"
        )


def _fresh_deal() -> State:
    random.seed(3)
    return create_new_state(player_count=3, hand_size=6)


def _bounded_opponent() -> State:
    # Player 0 to move. Player 1 is known to hold only cards >= 9, player 2
    # is unconstrained: player 1's hand should be a uniform draw from the
    # pool cards >= 9, and the 9s/10s must not be skewed toward player 2.
    return State(
        hands=[(2, 5, 9, 13), (9, 11, 12, 14), (3, 4, 6, 10)],
        min_value=[2, 9, 2],
        current_player=0,
    )


@pytest.mark.parametrize("make_state", [
    pytest.param(_fresh_deal, id="unconstrained"),
    pytest.param(_bounded_opponent, id="min-value-bound"),
])
def test_determinize_state_distribution(make_state) -> None:
    state = make_state()
    random.seed(4)
    _check_distribution(state, target=1, trials=4000, alpha=0.01)
