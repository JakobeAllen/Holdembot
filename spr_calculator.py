def calculate_spr(effective_stack: int, pot: int) -> float:
    if pot == 0:
        return float('inf')
    return effective_stack / pot


def get_spr_strategy(spr: float, hand_type: str) -> dict:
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
    
    elif any(x in hand_type.lower() for x in ["straight", "flush", "full_house", "four_of_kind"]):
        return {
            "commitment": "VERY HIGH",
            "advice": "Almost always get full stack in",
            "action": "Max value - bet/raise aggressively"
        }
    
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
    strategy = get_spr_strategy(spr, hand_type)
    
    if spr < 2:
        return hand_strength > 0.4
    
    if spr < 6:
        return hand_strength > 0.6
    
    if spr < 10:
        return hand_strength > 0.75
    
    return hand_strength > 0.85


def calculate_effective_stack(our_chips: int, opponent_chips: int) -> int:
    return min(our_chips, opponent_chips)


def get_spr_adjusted_bet_size(spr: float, pot: int, hand_strength: float) -> int:
    if spr < 2:
        return int(pot * 1.0)
    elif spr < 6:
        return int(pot * 0.85)
    elif spr < 10:
        if hand_strength > 0.75:
            return int(pot * 0.75)
        else:
            return int(pot * 0.55)
    else:
        return int(pot * 0.60)
