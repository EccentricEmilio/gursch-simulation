import random
from .state import State

def highest_policy(state: State, actions: list[tuple[int, ...]]) -> tuple[int, ...]:
    return max(actions, key=lambda m: (max(m), len(m)))


def random_policy(state: State, actions: list[tuple[int, ...]]) -> tuple[int, ...]:
    return random.choice(actions)


def dump_policy(state: State, actions: list[tuple[int, ...]]) -> tuple[int, ...]:
    # maximize sum
    return max(actions, key=lambda m: (sum(m), max(m)))


def keeplow_policy(state: State, actions: list[tuple[int, ...]]) -> tuple[int, ...]:
    # minimizing the squared value left in hand
    return max(actions, key=lambda m: (sum(c * c for c in m), max(m)))

POLICIES = {
    "highest": highest_policy,
    "random": random_policy,
    "dump": dump_policy,
    "keeplow": keeplow_policy,
}