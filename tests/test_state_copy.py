import random

from gursh import engine, state


def test_state_copy_is_independent():
    error_msg = "state.copy() did not create a deep copy of the state"
    state_1 = state.create_new_state()
    state_2 = state_1.copy()

    state_2.hands[0] = (99,)
    assert state_1.hands[0] != (99,), error_msg
    state_2.played_moves.append((99,))
    assert (99,) not in state_1.played_moves, error_msg
    state_2.min_value[0] = 99
    assert state_1.min_value[0] != 99, error_msg
    state_2.current_player = 1
    assert state_1.current_player != 1, error_msg
    state_2.highest_value = 99
    assert state_1.highest_value != 99, error_msg


def test_state_copy_is_equal():
    original = state.create_new_state(player_count=3, hand_size=4)
    assert original.copy() == original


def test_hands_stay_sorted_tuples():
    random.seed(1)
    s = state.create_new_state(hands=[[9, 3, 3], [14, 2, 5]], player_count=2)
    assert s.hands == [(3, 3, 9), (2, 5, 14)], "create_new_state must sort hands into tuples"
    for _ in range(50):
        s = state.create_new_state(player_count=3, hand_size=5)
        while not s.is_game_over():
            for h in s.hands:
                assert isinstance(h, tuple) and list(h) == sorted(h), f"bad hand {h!r}"
            engine.apply_action_inplace(s, random.choice(engine.get_legal_moves(s)))
