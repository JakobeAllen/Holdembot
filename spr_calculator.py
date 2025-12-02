"""
SPR (Stack-to-Pot Ratio) Calculator
Critical for determining how committed you should be to a pot
"""

def calculate_spr(effective_stack: int, pot: int) -> float:
    """
    Calculate Stack-to-Pot Ratio
    SPR = Effective Stack / Pot
    
    Effective Stack = smaller of our stack or opponent's stack
    """
    if pot == 0:
        return float('inf')
    return effective_stack / pot


def get_spr_strategy(spr: float, hand_type: str) -> dict:
    """
    Get recommended strategy based on SPR and hand type
    
    Low SPR (0-3): Commit with top pair or better
    Medium SPR (4-6): Need two pair or better to stack off
    High SPR (7-13): Need very strong hands (sets, straights)
    Very High SPR (14+): Only stack off with nuts
    """
    
    # One pair hands
    if "pair" in hand_type.lower() and "two_pair" not in hand_type.lower():
        if spr < 3:
            return {
                "commitment": "HIGH",
                "advice": "Can commit full stack with top pair good kicker",
                "action": "Bet/raise aggressively"
            }
        elif spr < 7:
            return {
                "commitment": "MEDIUM",
                "advice": "Proceed cautiously, pot control",
                "action": "Bet for value but be ready to fold to aggression"
            }
        else:
            return {
                "commitment": "LOW",
                "advice": "Don't commit large % of stack",
                "action": "Check/call small bets, fold to large bets"
            }
    
    # Two pair or better
    elif "two_pair" in hand_type.lower() or "three_of_kind" in hand_type.lower():
        if spr < 7:
            return {
                "commitment": "HIGH",
                "advice": "Get it in - too strong to fold",
                "action": "Bet/raise aggressively for value"
            }
        else:
            return {
                "commitment": "MEDIUM-HIGH",
                "advice": "Strong hand but watch for scary boards",
                "action": "Bet for value, be cautious on river if board gets scary"
            }
    
    # Very strong hands (straights, flushes, full house+)
    elif any(x in hand_type.lower() for x in ["straight", "flush", "full_house", "four_of_kind"]):
        return {
            "commitment": "VERY HIGH",
            "advice": "Almost always get full stack in",
            "action": "Max value - bet/raise aggressively"
        }
    
    # Weak hands (high card, draws)
    else:
        if spr < 3:
            return {
                "commitment": "LOW",
                "advice": "Only commit with draws + fold equity",
                "action": "Semi-bluff or fold"
            }
        else:
            return {
                "commitment": "VERY LOW",
                "advice": "Avoid big pots",
                "action": "Small bets or check/fold"
            }


def should_commit_based_on_spr(spr: float, hand_strength: float, hand_type: str) -> bool:
    """
    Determine if you should commit your stack based on SPR
    """
    strategy = get_spr_strategy(spr, hand_type)
    
    # Low SPR - already committed
    if spr < 2:
        return hand_strength > 0.4  # Even medium hands are committed
    
    # Medium SPR
    if spr < 6:
        return hand_strength > 0.6  # Need good hand
    
    # High SPR
    if spr < 10:
        return hand_strength > 0.75  # Need very strong hand
    
    # Very high SPR
    return hand_strength > 0.85  # Only commit with nuts


def calculate_effective_stack(our_chips: int, opponent_chips: int) -> int:
    """
    Effective stack is the smaller of two stacks
    (You can only win as much as opponent has)
    """
    return min(our_chips, opponent_chips)


def get_spr_adjusted_bet_size(spr: float, pot: int, hand_strength: float) -> int:
    """
    Calculate bet size based on SPR
    
    Low SPR: Bet large (geometrically sizing to get it all in)
    High SPR: Bet smaller (build pot gradually)
    """
    if spr < 2:
        # Low SPR - bet large to commit
        return int(pot * 0.8)
    elif spr < 6:
        # Medium SPR - standard sizing
        return int(pot * 0.65)
    elif spr < 10:
        # High SPR - smaller bets
        if hand_strength > 0.75:
            return int(pot * 0.55)  # Strong hand - build pot
        else:
            return int(pot * 0.4)  # Weak hand - pot control
    else:
        # Very high SPR - very small bets
        return int(pot * 0.35)
