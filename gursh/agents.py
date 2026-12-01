from .state import ObservableState, state_from_observable
from . import minmax, mcts
from .policies import POLICIES

class PolicyAgent:
    def __init__(self, policy: str) -> None:
        self.policy = POLICIES[policy]
    
    def get_action(self, obs: ObservableState, actions: list[tuple[int, ...]]) -> tuple[int, ...]:
        return self.policy(state_from_observable(obs), actions)


class SearchAgent:
    """MaxN when the hand is small, MCTS otherwise.
    size_limit=0 -> always MCTS, size_limit=99 -> always MaxN."""
    def __init__(self, maxn_sims: int = 100, mcts_iters: int = 1000, c: float = 0.7,
                 maxn_limit: int = 5, rollout: str = "random"):
        self.maxn_sims = maxn_sims
        self.mcts_iters = mcts_iters
        self.c = c
        self.maxn_limit = maxn_limit
        self.rollout = rollout

    def get_action(self, obs: ObservableState, legal: list[tuple[int, ...]]) -> tuple[int, ...]:
        state = state_from_observable(obs)
        if len(state.hands[state.current_player]) <= self.maxn_limit:
            values = minmax.choose_move_maxn(state, self.maxn_sims)
        else:
            values = mcts.choose_move_mcts(state, self.mcts_iters, self.c, self.rollout)
        return max(values, key=lambda k: values[k])