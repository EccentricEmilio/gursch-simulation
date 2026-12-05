from collections import Counter
import itertools
import random
from .state import State


def get_legal_moves(state: State) -> list[tuple[int, ...]]:
    moves: list[tuple[int, ...]] = []
    sorted_hand = sorted(state.hands[state.current_player])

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
        
        lowest_move = tuple(sorted_hand[:state.move_length])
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

    # Update .hands
    for c in move:
        state.hands[state.current_player].remove(c)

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
    Returns unknown pool of state from .current_player's perspective
    The pool is not shuffled
    '''
    known = Counter(state.hands[state.current_player]) + Counter([v for move in state.played_moves for v in move])
    pool_counts = FULL_DECK - known
    unknown_pool = list(pool_counts.elements())
    return unknown_pool

def determinize_state(state: State, unknown_pool: list[int]) -> State:
    '''
    Sample a plausible joint assignment of hands for every player other than .current_player
    '''
    other_i = [i for i in range(len(state.hands)) if i != state.current_player]
    det_state = state.copy()

    pool = unknown_pool[:]
    random.shuffle(pool)

    # If no restrictions
    if all(state.min_value[i] <= 2 for i in other_i):
        pos = 0
        for i in other_i:
           n = len(state.hands[i])
           det_state.hands[i] = pool[pos:pos +n]
           pos += n
        return det_state

    # Claude
    for i in sorted(other_i, key=lambda j: state.min_value[j], reverse=True):
        need = len(state.hands[i])
        bound = state.min_value[i]
        chosen, rest = [ ], []
        for c in pool:
            if len(chosen) < need and c >= bound:
                chosen.append(c)
            else:
                rest.append(c)
        if len(chosen) < need:
            raise RuntimeError  
        det_state.hands[i] = chosen
        pool = rest
    return det_state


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