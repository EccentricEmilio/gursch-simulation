from bisect import bisect_left
from collections import Counter
import itertools
import random
from .state import State


def get_legal_moves(state: State) -> list[tuple[int, ...]]:
    moves: list[tuple[int, ...]] = []
    sorted_hand = state.hands[state.current_player]  # hands are kept sorted

    if len(state.played_moves) % len(state.hands) == 0:
        # Lead
        counts = Counter(sorted_hand)
        for rank in counts:
            for k in range(1, counts[rank] + 1):
                moves.append((rank,) * k)
    else:
        # Response
        # Both the lowest, and all possible moves that are higher than the current highest value are legal
        
        # Above or matching the highest value
        cards_above_highest = [c for c in sorted_hand if c >= state.highest_value]
        moves_above_highest = set(itertools.combinations(cards_above_highest, state.move_length))
        
        lowest_move = sorted_hand[:state.move_length]
        moves = sorted(moves_above_highest)
        # Lowest move
        # Dont add the lowest move if it is already in moves_above_highest
        if lowest_move not in moves_above_highest:
            moves.append(lowest_move)
    return moves


def apply_action_inplace(state: State, move: tuple[int, ...]) -> None:
    '''
    Remove move from current_player's hand
    Update .highest_value and .round_leader if necessary
    Update .hand_info for current_player if necessary
    Update .played_moves
    Update .move_length if necessary
    Increment .current_player
    '''

    is_lead_move = (len(state.played_moves) % len(state.hands) == 0)
    is_last_move = (len(state.played_moves) % len(state.hands) == len(state.hands)-1)

    # If Lead move, update .move_length
    if is_lead_move:
        state.move_length = len(move)

    # Update .hands: replace the mover's tuple (removing cards keeps it sorted)
    hand = list(state.hands[state.current_player])
    for c in move:
        hand.remove(c)
    state.hands[state.current_player] = tuple(hand)

    # Update .played_moves
    state.played_moves.append(move)

    if all([(c >= state.highest_value) for c in move]):
        # Response over highest value, or leading the round
        # Update highest_value and assign new eventual winner
        state.highest_value = max(move)
        state.round_leader = state.current_player
    else:
        # Played their smallest card and is not the first round
        # max(move) == lowest card left in hand
        state.min_value[state.current_player] = max(state.min_value[state.current_player], max(move))

    # Reset game
    if is_last_move:
        if state.is_game_over():
            # If game is over
            # Dont change current_player so that get_utilites knows the round order
            return

        # Last player has played
        # The person which played the highest value this round
        # shall be the new .current_player
        state.current_player = state.round_leader

        # Reset game for new round
        state.highest_value = -1
        state.round_leader = -1
    else:
        # Another player shall play
        # Increment .current_player
        state.current_player = (state.current_player + 1) % len(state.hands)


def apply_action(state: State, move: tuple[int, ...]) -> State:
    next_state = state.copy()
    apply_action_inplace(next_state, move)
    return next_state


FULL_DECK = Counter({rank: 4 for rank in range(2, 15)})
def unknown_pool(state: State) -> list[int]:
    '''
    Returns unknown pool of state from .current_player's perspective,
    sorted ascending (determinize_state relies on the order)
    '''
    known = Counter(state.hands[state.current_player]) + Counter([v for move in state.played_moves for v in move])
    pool_counts = FULL_DECK - known
    return sorted(pool_counts.elements())


def determinize_state(state: State, unknown_pool: list[int]) -> State:
    '''
    Sample a plausible joint assignment of hands for every player other than .current_player.
    unknown_pool must be sorted ascending, as unknown_pool() returns it.

    Opponents with a min_value bound are dealt first, highest bound first, each
    a uniform sample of the remaining cards >= its bound; everyone else then
    gets a uniform sample of what is left. Cards are drawn with a partial
    Fisher-Yates shuffle that stops once every hand is dealt, instead of
    shuffling the whole pool.
    '''
    me = state.current_player
    hands = state.hands
    n = len(hands)
    min_value = state.min_value
    randrange = random.randrange

    new_hands: list = [None] * n
    new_hands[me] = hands[me]  # immutable tuple, safe to share

    # Dealt cards are swapped to pool[end:] and end moves down. pool[:end]
    # stays partitioned around each later (lower) bound - its cards below the
    # bound come before its cards >= the bound - so bisect still finds them.
    pool = unknown_pool[:]
    end = len(pool)

    def deal(i: int, start: int) -> None:
        nonlocal end
        need = len(hands[i])
        if end - start < need:
            raise RuntimeError(
                f"player {i} needs {need} cards >= {min_value[i]}, "
                f"only {end - start} left in the pool"
            )
        for _ in range(need):
            j = randrange(start, end)
            end -= 1
            pool[j], pool[end] = pool[end], pool[j]
        new_hands[i] = tuple(sorted(pool[end:end + need]))

    others = [i for i in range(n) if i != me]
    others.sort(key=lambda j: min_value[j], reverse=True)
    for i in others:
        bound = min_value[i]
        deal(i, bisect_left(pool, bound, 0, end) if bound > 2 else 0)

    return State(
        hands=new_hands,
        min_value=min_value[:],
        current_player=me,
        played_moves=state.played_moves[:],
        highest_value=state.highest_value,
        move_length=state.move_length,
        round_leader=state.round_leader,
    )


def get_utilities(state: State):
    '''
    Assumes is_game_over == True. Returns one utility value per player
    Accesses state.hands, state.current_player, state.played_moves[-n:]

    Payment model: whoever holds the highest final card (value V) is the
    loser ("gurka") and pays V to every other player. If k players tie
    for the highest card, they share that cost evenly: each winner still
    receives the same total V (not k*V), but each of the k tied losers
    only pays V/k to each winner, rather than each paying the full V.
    If every player ties (k == n, no winners), no payment occurs and
    every utility is 0.0. This is a zero-sum transfer either way:
    sum(get_utilities()) == 0.0 always, which is a good sanity check.
    '''

    n = len(state.hands)
    # [(2, (9, 9)), (3, (10, 11)), (0, (2, 7)), (1, (11, 6))]
    assigned_moves = [ 
        ((state.current_player - (n - 1 - i)) % n, move)
        for i, move in enumerate(state.played_moves[-n:])
    ]
    # [(0, (2, 7)), (1, (11, 6)), (2, (9, 9)), (3, (10, 11))]
    sorted_moves = sorted(assigned_moves, key = lambda x: x[0])
    # [9, 17, 18, 21]
    move_values = [sum(m[1]) for m in sorted_moves]
    max_value = max(move_values)

    losers = [i for i in range(n) if move_values[i] == max_value]
    k = len(losers)
    winners_count = n - k

    utilities = [0.0] * n
    if winners_count == 0:
        # Everyone tied - no winners to pay, nothing changes hands.
        return utilities

    share_per_loser = max_value / k
    for i in range(n):
        if i in losers:
            utilities[i] = -share_per_loser * winners_count
        else:
            utilities[i] = max_value

    return utilities 