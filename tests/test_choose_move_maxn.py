import random

import pytest

from gursh import engine, minmax
from gursh.state import State, create_new_state


def _endgame() -> State:
    # Player 0 leads holding [2, 14]; player 1 holds [5, 6].
    return State(hands=[(2, 14), (5, 6)], min_value=[2, 2], current_player=0)


@pytest.mark.parametrize("lead, expected", [
    # Lead 14: player 1 must play its lowest (5). Player 0 then leads 2,
    # player 1 plays 6 and loses the last trick: pays 6.
    pytest.param((14,), [6, -6], id="lead-ace-wins"),
    # Lead 2: player 1 wins the trick with 5 or 6, then leads the other card.
    # Player 0 is left with 14 in the last trick: pays 14.
    pytest.param((2,), [-14, 14], id="lead-two-loses"),
])
def test_maxn_solves_endgame(lead, expected):
    child = engine.apply_action(_endgame(), lead)
    assert minmax.maxn(child) == expected


def test_choose_move_maxn_picks_winning_lead():
    # Whatever two cards player 1 holds, leading 14 never loses
    # and leading 2 never wins.
    random.seed(0)
    values = minmax.choose_move_maxn(_endgame(), simulations=50)

    assert set(values) == {(2,), (14,)}
    assert values[(14,)] >= 0 >= values[(2,)]
    assert max(values, key=lambda m: values[m]) == (14,)


@pytest.mark.parametrize("player_count, hand_size", [(2, 3), (3, 3), (2, 4)])
def test_choose_move_maxn_values_every_legal_move(player_count, hand_size):
    random.seed(player_count * 10 + hand_size)
    state = create_new_state(player_count=player_count, hand_size=hand_size)
    values = minmax.choose_move_maxn(state, simulations=10)

    assert set(values) == set(engine.get_legal_moves(state))
    # a player can lose at most 14 per card in the last trick to every opponent
    bound = 14 * hand_size * (player_count - 1)
    assert all(-bound <= v <= bound for v in values.values())
