'''
Cheap heuristic policies: policy(state) -> move for state.current_player.

They compute their move directly from the hand instead of enumerating every
legal move first, since they also serve as MCTS rollout policies and run on
every rollout step. Each returns exactly the move that picking the best of
engine.get_legal_moves(state) by the key in its docstring would return
(tests/test_policies.py checks this). Only `random` enumerates the moves.
'''
import random
from . import engine
from .state import State


def _is_lead(state: State) -> bool:
    return len(state.played_moves) % len(state.hands) == 0


def _best_lead(hand: list[int], weight) -> tuple[int, ...]:
    '''All copies of the rank maximizing (weight(rank) * count, rank).'''
    best_key, best_move = None, ()
    i = 0
    while i < len(hand):
        rank = hand[i]
        j = i + 1
        while j < len(hand) and hand[j] == rank:
            j += 1
        key = (weight(rank) * (j - i), rank)
        if best_key is None or key > best_key:
            best_key, best_move = key, (rank,) * (j - i)
        i = j
    return best_move


def _n_above(hand: list[int], value: int) -> int:
    '''Number of cards >= value in the sorted hand.'''
    n = 0
    for c in reversed(hand):
        if c < value:
            break
        n += 1
    return n


def _top_or_lowest(state: State, hand: list[int]) -> tuple[int, ...]:
    '''The top move_length cards if they all beat highest_value, else the lowest ones.'''
    k = state.move_length
    if _n_above(hand, state.highest_value) >= k:
        return tuple(hand[-k:])
    return tuple(hand[:k])


def highest_policy(state: State) -> tuple[int, ...]:
    '''Best legal move by (max(m), len(m)), ties to the first in legal-move order.'''
    hand = sorted(state.hands[state.current_player])
    if _is_lead(state):
        top = hand[-1]
        return (top,) * hand.count(top)
    k = state.move_length
    n_above = _n_above(hand, state.highest_value)
    if n_above >= k:
        # The lexicographically first combination of cards >= highest_value
        # that contains the top card: the lowest k-1 of them plus the top.
        start = len(hand) - n_above
        return tuple(hand[start:start + k - 1]) + (hand[-1],)
    return tuple(hand[:k])


def random_policy(state: State) -> tuple[int, ...]:
    return random.choice(engine.get_legal_moves(state))


def dump_policy(state: State) -> tuple[int, ...]:
    '''Best legal move by (sum(m), max(m)): get rid of as much value as possible.'''
    hand = sorted(state.hands[state.current_player])
    if _is_lead(state):
        return _best_lead(hand, lambda r: r)
    return _top_or_lowest(state, hand)


def keeplow_policy(state: State) -> tuple[int, ...]:
    '''Best legal move by (sum of squares, max(m)): minimize the squared value left in hand.'''
    hand = sorted(state.hands[state.current_player])
    if _is_lead(state):
        return _best_lead(hand, lambda r: r * r)
    return _top_or_lowest(state, hand)


POLICIES = {
    "highest": highest_policy,
    "random": random_policy,
    "dump": dump_policy,
    "keeplow": keeplow_policy,
}
