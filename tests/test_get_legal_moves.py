import random
from collections import Counter

import pytest

from gursh import engine, state as gu_state


def _assert_well_formed(moves, hand, move_length=None):
    assert moves, "there must always be at least one legal move"
    assert len(set(moves)) == len(moves), f"duplicate moves in {moves}"
    for move in moves:
        assert isinstance(move, tuple) and move, f"bad move {move!r}"
        assert all(isinstance(card, int) for card in move), f"non-int card in {move}"
        # every move must be playable from the hand
        assert not (Counter(move) - Counter(hand)), f"{move} not in hand {hand}"
        if move_length is not None:
            assert len(move) == move_length, f"{move} has wrong length"


@pytest.mark.parametrize("seed", range(10))
def test_lead_moves_well_formed(seed):
    random.seed(seed)
    state = gu_state.create_new_state(player_count=4, hand_size=4)
    hand = state.hands[state.current_player]
    moves = engine.get_legal_moves(state)

    _assert_well_formed(moves, hand)
    # a lead is always one or more cards of a single rank
    assert all(len(set(move)) == 1 for move in moves)


@pytest.mark.parametrize("seed", range(10))
def test_response_moves_well_formed(seed):
    random.seed(seed)
    state = gu_state.create_new_state(player_count=4, hand_size=4)
    state = engine.apply_action(state, random.choice(engine.get_legal_moves(state)))
    hand = state.hands[state.current_player]
    moves = engine.get_legal_moves(state)

    _assert_well_formed(moves, hand, move_length=state.move_length)
    # each move either matches/beats the highest card or is the lowest cards
    lowest = tuple(sorted(hand)[:state.move_length])
    for move in moves:
        assert min(move) >= state.highest_value or move == lowest, (
            f"{move} neither beats {state.highest_value} nor is the lowest {lowest}"
        )


@pytest.mark.parametrize("lead, responder_hand, expected", [
    pytest.param(None, [5, 9, 9, 12], [(5,), (9,), (9, 9), (12,)],
                 id="lead-every-rank-and-count"),
    pytest.param((9, 9), [3, 4, 9, 10, 14], [(3, 4), (9, 10), (9, 14), (10, 14)],
                 id="response-beat-or-lowest"),
    pytest.param((9, 9), [10, 11, 12], [(10, 11), (10, 12), (11, 12)],
                 id="response-lowest-not-duplicated"),
    pytest.param((9,), [2, 3], [(2,)],
                 id="response-cannot-beat"),
])
def test_exact_moves(lead, responder_hand, expected):
    state = gu_state.create_new_state(hands=[[9, 9, 13], [2, 3, 4]], player_count=2)
    if lead is None:
        state.hands[0] = tuple(responder_hand)
    else:
        state = engine.apply_action(state, lead)
        state.hands[1] = tuple(responder_hand)
    assert sorted(engine.get_legal_moves(state)) == expected
