from statistics import mean
from .state import State
from . import engine


def _state_key(state: State) -> tuple:
    '''
    Hashable key capturing everything that can influence maxn's result.
    '''
    n = len(state.hands)
    pos = len(state.played_moves) % n  # moves already played this round

    # get_utilities() only looks at the last n played moves, so the partial
    # round matters ONLY if this is the final round. The current player hasn't
    # moved yet this round, so it's the final round iff their remaining hand
    # equals the lead's move length.
    round_moves: tuple = ()
    if pos and len(state.hands[state.current_player]) == state.move_length:
        round_moves = tuple(tuple(sorted(m)) for m in state.played_moves[-pos:])

    return (
        state.current_player,
        tuple(tuple(sorted(h)) for h in state.hands),
        state.highest_value,
        state.move_length,
        state.round_leader,
        round_moves,
    )


def maxn(state: State, cache: dict | None = None) -> list[float]:
    '''
    N-player minimax with memoization (transposition table).
    ... (keep your original docstring) ...
    The returned vector may be shared via the cache: treat it as read-only.
    '''
    if state.is_game_over():
        return engine.get_utilities(state)

    if cache is None:
        cache = {}

    key = _state_key(state)
    cached = cache.get(key)
    if cached is not None:
        return cached

    player = state.current_player
    best_vector = None

    for action in engine.get_legal_moves(state):
        child_state = engine.apply_action(state, action)
        vector = maxn(child_state, cache)
        if best_vector is None or vector[player] > best_vector[player]:
            best_vector = vector
    assert best_vector is not None, "No legal actions available for non-terminal state."

    cache[key] = best_vector
    return best_vector


def choose_move_maxn(state: State, simulations: int = 100) -> dict[tuple[int, ...], float]:
    self_index = state.current_player
    legal_actions = engine.get_legal_moves(state)
    unknown_pool = engine.unknown_pool(state)

    values = {action: [] for action in legal_actions}

    # One cache for the whole call: the value of a perfect-information state
    # doesn't depend on which determinization produced it, so entries are
    # reusable across actions AND across simulations (late-game hands overlap
    # a lot, so that's where most hits will come from).
    cache: dict = {}


    for _ in range(simulations):
        det_state = engine.determinize_state(state, unknown_pool)

        for action in legal_actions:
            child_state = engine.apply_action(det_state, action)
            vector = maxn(child_state, cache)
            values[action].append(vector[self_index])

    return {action: mean(vals) for action, vals in values.items()}