import random

import pytest

from gursh import engine, policies
from gursh.state import State, create_new_state


# Each policy must return the move that picking the best legal move by this
# key would (max() keeps the first of equal keys, in get_legal_moves order).
REFERENCE_KEYS = {
    "highest": lambda m: (max(m), len(m)),
    "dump": lambda m: (sum(m), max(m)),
    "keeplow": lambda m: (sum(c * c for c in m), max(m)),
}


def _random_states(rng: random.Random, count: int):
    '''Non-terminal states reached by random play, covering leads and responses.'''
    for _ in range(count):
        state = create_new_state(player_count=rng.choice((2, 3, 4)),
                                 hand_size=rng.randint(1, 9))
        for _ in range(rng.randrange(len(state.hands) * len(state.hands[0]))):
            if state.is_game_over():
                break
            engine.apply_action_inplace(state, rng.choice(engine.get_legal_moves(state)))
        if not state.is_game_over():
            yield state


@pytest.mark.parametrize("name", sorted(REFERENCE_KEYS))
def test_policy_matches_best_legal_move(name):
    random.seed(7)
    rng = random.Random(7)
    policy, key = policies.POLICIES[name], REFERENCE_KEYS[name]
    for state in _random_states(rng, 3000):
        legal = engine.get_legal_moves(state)
        expected = max(legal, key=key)
        assert policy(state) == expected, (
            f"{name} picked {policy(state)}, expected {expected}; "
            f"hand {sorted(state.hands[state.current_player])}, "
            f"highest {state.highest_value}, length {state.move_length}"
        )


@pytest.mark.parametrize("hand, expected", [
    pytest.param([3, 9, 10, 14], {"highest": (9, 14), "dump": (10, 14), "keeplow": (10, 14)},
                 id="can-beat"),
    pytest.param([3, 4, 14], {"highest": (3, 4), "dump": (3, 4), "keeplow": (3, 4)},
                 id="cannot-beat-plays-lowest"),
])
def test_policy_response_exact(hand, expected):
    # Player 0 led (9, 9); player 1 must answer with two cards.
    state = State(hands=[(2, 9, 9), (2, 3)], min_value=[2, 2], current_player=0)
    state = engine.apply_action(state, (9, 9))
    state.hands[1] = tuple(hand)
    for name, move in expected.items():
        assert policies.POLICIES[name](state) == move, f"{name} on {hand}"


def test_random_policy_plays_legal_moves():
    random.seed(11)
    for state in _random_states(random.Random(11), 300):
        assert policies.random_policy(state) in engine.get_legal_moves(state)
