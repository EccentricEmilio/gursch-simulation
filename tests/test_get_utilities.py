import random

import pytest

from gursh import agents, engine, state as gu_state


@pytest.mark.parametrize("played_moves, expected", [
    # Seats (current_player=0 moved last): [2, 7] -> 0, [9, 9] -> 1, [10, 11] -> 2.
    # Seat 2 has the highest sum (21) and pays 21 to each other player.
    pytest.param([(9, 9), (10, 11), (2, 7)], [21, 21, -42], id="single-loser"),
    # Seats 1 and 2 tie on 21 and share the cost of paying seat 0.
    pytest.param([(10, 11), (14, 7), (2, 3)], [21, -10.5, -10.5], id="two-tied-losers"),
    # Everyone ties: nothing changes hands.
    pytest.param([(9,), (9,), (9,)], [0.0, 0.0, 0.0], id="all-tied"),
])
def test_get_utilities_exact(played_moves, expected):
    state = gu_state.create_new_state(hands=[[], [], []], player_count=3,
                                      played_moves=played_moves)
    assert engine.get_utilities(state) == expected


@pytest.mark.parametrize("seed", range(20))
def test_random_game_is_zero_sum(seed):
    random.seed(seed)
    player_count = random.choice((2, 3, 4))
    players = [agents.PolicyAgent("random") for _ in range(player_count)]
    state = gu_state.create_new_state(player_count=player_count, hand_size=5)

    while not state.is_game_over():
        legal = engine.get_legal_moves(state)
        action = players[state.current_player].get_action(
            state.get_observable_state(state.current_player), legal)
        assert action in legal, f"illegal action {action}; legal: {legal}"
        state = engine.apply_action(state, action)

    utils = engine.get_utilities(state)
    assert len(utils) == player_count
    assert sum(utils) == pytest.approx(0)
