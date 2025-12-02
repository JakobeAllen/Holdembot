from typing import Dict, List, Optional
import math
import random
from icm_calculator import ICMCalculator, get_m_ratio, get_strategy_zone
from spr_calculator import (
    calculate_spr, get_spr_strategy, should_commit_based_on_spr,
    calculate_effective_stack, get_spr_adjusted_bet_size
)

class DecisionEngine:
    def __init__(self):
        self.aggression_factor = 1.8
        self.bluff_frequency = 0.18
        self.icm = ICMCalculator()
        
    def decide(self, hand_cards: List[str], community_cards: List[str], 
               hand_strength: Dict, phase: str, pot: int, to_call: int,
               our_chips: int, position: str, num_players: int,
               opponent_profiles: List[Dict], current_bet: int,
               all_chip_stacks: List[int] = None, small_blind: int = 5,
               big_blind: int = 10) -> Dict:
        
        strength = hand_strength.get("strength", 0.0)
        hand_type = hand_strength.get("hand_type", "unknown")
        
        m_ratio = get_m_ratio(our_chips, small_blind, big_blind)
        strategy_zone = get_strategy_zone(m_ratio)
        
        opponent_chip_avg = our_chips
        if opponent_profiles:
            opponent_chip_avg = sum([op.get('chips', our_chips) for op in opponent_profiles]) / len(opponent_profiles)
        effective_stack = calculate_effective_stack(our_chips, int(opponent_chip_avg))
        spr = calculate_spr(effective_stack, max(pot, big_blind))
        
        icm_risk_factor = 1.0
        if all_chip_stacks and len(all_chip_stacks) > 1:
            icm_risk_factor = self.icm.get_risk_adjustment_factor(
                our_chips, all_chip_stacks
            )
        
        if to_call > 0:
            pot_odds = to_call / (pot + to_call) if (pot + to_call) > 0 else 1.0
        else:
            pot_odds = 0.0
        
        position_multiplier = self.get_position_multiplier(position)
        adjusted_strength = self.adjust_for_players(strength, num_players)
        adjusted_strength *= position_multiplier
        adjusted_strength *= icm_risk_factor
        
        if strategy_zone == "RED":
            adjusted_strength *= 1.15
        elif strategy_zone == "ORANGE":
            adjusted_strength *= 1.08
        elif strategy_zone == "YELLOW":
            pass
        else:
            adjusted_strength *= 0.95
        
        avg_aggression = 1.0
        avg_passivity = 1.0
        avg_vpip = 0.2
        opponent_types = []
        if opponent_profiles:
            total_agg = sum([op.get('aggression', 1.0) for op in opponent_profiles])
            total_pass = sum([op.get('passivity', 1.0) for op in opponent_profiles])
            total_vpip = sum([op.get('vpip', 0.2) for op in opponent_profiles])
            avg_aggression = total_agg / len(opponent_profiles)
            avg_passivity = total_pass / len(opponent_profiles)
            avg_vpip = total_vpip / len(opponent_profiles)
            opponent_types = [op.get('type', 'unknown') for op in opponent_profiles]
        
        base_aggression = 1.8
        if 'Rock' in opponent_types or avg_passivity > 1.2:
            self.aggression_factor = 2.2 + (avg_passivity - avg_aggression) * 0.3
            self.bluff_frequency = 0.25
        elif 'Fish' in opponent_types or avg_vpip > 0.35:
            self.aggression_factor = 2.0 + (avg_passivity - avg_aggression) * 0.25
            self.bluff_frequency = 0.10
        else:
            self.aggression_factor = base_aggression + (avg_passivity - avg_aggression) * 0.25
            self.bluff_frequency = 0.18 + (0.25 - avg_vpip) * 0.12
        
        self.aggression_factor = max(1.2, min(self.aggression_factor, 2.5))
        self.bluff_frequency = max(0.08, min(self.bluff_frequency, 0.30))


        import logging
        logging.basicConfig(filename='bot_decisions.log', level=logging.INFO, format='%(asctime)s %(message)s')
        logging.info(f"Phase: {phase}, Strength: {strength:.2f}, Pot: {pot}, ToCall: {to_call}, Position: {position}, Players: {num_players}, M-Ratio: {m_ratio:.1f}, Zone: {strategy_zone}, SPR: {spr:.1f}, ICM-Risk: {icm_risk_factor:.2f}, AggFactor: {self.aggression_factor:.2f}, BluffFreq: {self.bluff_frequency:.2f}")

        if all_chip_stacks and to_call >= our_chips * 0.5:
            should_call = self.icm.should_call_all_in(
                pot, to_call, strength, our_chips, all_chip_stacks, m_ratio
            )
            if not should_call:
                import logging
                logging.info(f"ICM fold: strength={strength:.2f}, to_call={to_call}, chips={our_chips}, M={m_ratio:.1f}")
                return {"action": "fold"}
        
        if phase == "PREFLOP":
            return self.decide_preflop(
                adjusted_strength, hand_type, pot, to_call, our_chips,
                position, num_players, pot_odds, strategy_zone, spr, m_ratio,
                icm_risk_factor, all_chip_stacks, hand_cards, 
                getattr(self, 'hand_evaluator', None)
            )
        else:
            return self.decide_postflop(
                adjusted_strength, hand_type, hand_strength, pot, to_call,
                our_chips, position, num_players, pot_odds, phase,
                strategy_zone, spr, m_ratio, icm_risk_factor, all_chip_stacks
            )
    
    def decide_preflop(self, strength: float, hand_type: str, pot: int,
                       to_call: int, our_chips: int, position: str,
                       num_players: int, pot_odds: float, strategy_zone: str,
                       spr: float, m_ratio: float, icm_risk_factor: float,
                       all_chip_stacks: List[int] = None, hand_cards: List[str] = None,
                       hand_evaluator = None) -> Dict:
        
        position_numeric = {"early": 0, "middle": 1, "late": 2, "heads-up": 2, "unknown": 1}.get(position, 1)
        
        if hand_evaluator and hand_cards and strategy_zone not in ["RED", "ORANGE"]:
            facing_raise = (to_call > 0)
            is_playable = hand_evaluator.is_playable_hand(
                hand_cards, position_numeric, num_players, facing_raise
            )
            
            if not is_playable:
                import logging
                logging.info(f"Position fold: hand not playable from {position} (facing_raise={facing_raise})")
                if to_call > 0:
                    return {"action": "fold"}
                else:
                    return {"action": "check"}
            
            # Apply position multiplier to strength
            position_mult = hand_evaluator.get_position_multiplier(position_numeric, num_players)
            strength *= position_mult
        
        if strategy_zone == "RED":
            if strength >= 0.45:
                return {"action": "raise", "amount": our_chips}
            else:
                if to_call == 0:
                    return {"action": "check"}
                else:
                    return {"action": "check"}
        
        if strategy_zone == "ORANGE":
            if strength >= 0.55:
                return {"action": "raise", "amount": our_chips}
            elif strength >= 0.40 and to_call == 0:
                return {"action": "raise", "amount": our_chips}
            elif to_call > 0:
                if strength >= 0.50:
                    return {"action": "call"}
                else:
                    return {"action": "fold"}
            else:
                return {"action": "check"}
        
        if strength >= 0.90:
            if to_call == 0:
                raise_amount = max(pot * 1.8, pot + 60)
                return {"action": "raise", "amount": min(raise_amount, our_chips)}
            elif to_call < our_chips * 0.3:
                raise_amount = to_call * 4.5 + pot * 1.0
                return {"action": "raise", "amount": min(raise_amount, our_chips)}
            else:
                if strength >= 0.95:
                    return {"action": "raise", "amount": our_chips}
                else:
                    return {"action": "call"}
        
        elif strength >= 0.75:
            if to_call == 0:
                raise_amount = pot * 1.3 + 35
                return {"action": "raise", "amount": min(raise_amount, our_chips)}
            elif to_call < our_chips * 0.2:
                if position in ["late", "middle"] and to_call < pot:
                    raise_amount = to_call * 3.5 + pot * 0.75
                    return {"action": "raise", "amount": min(raise_amount, our_chips)}
                else:
                    return {"action": "call"}
            elif to_call < our_chips * 0.35 and position in ["late", "middle"]:
                return {"action": "call"}
            else:
                return {"action": "fold"}
        
        elif strength >= 0.55:
            if to_call == 0:
                if position == "late":
                    raise_amount = pot * 1.2 + 30
                    return {"action": "raise", "amount": min(raise_amount, our_chips)}
                elif position == "middle":
                    raise_amount = pot * 0.9 + 25
                    return {"action": "raise", "amount": min(raise_amount, our_chips)}
                else:
                    return {"action": "check"}
            elif to_call < pot * 0.5:
                return {"action": "call"}
            elif to_call < our_chips * 0.15 and num_players <= 4:
                return {"action": "call"}
            else:
                return {"action": "fold"}
        
        elif strength >= 0.40:
            if to_call == 0:
                if position == "late" and num_players <= 4:
                    raise_amount = pot * 1.5 + 25
                    return {"action": "raise", "amount": min(raise_amount, our_chips)}
                elif position == "middle" and num_players <= 3:
                    raise_amount = pot * 1.0 + 15
                    return {"action": "raise", "amount": min(raise_amount, our_chips)}
                else:
                    return {"action": "check"}
            elif to_call < pot * 0.3 and num_players >= 3:
                return {"action": "call"}
            else:
                return {"action": "fold"}
        
        else:
            if to_call == 0 and position == "late" and num_players <= 3:
                raise_amount = pot * 0.75 + 10
                return {"action": "raise", "amount": min(raise_amount, our_chips)}
            elif to_call == 0:
                return {"action": "check"}
            else:
                return {"action": "fold"}
    
    def decide_postflop(self, strength: float, hand_type: str,
                        hand_strength: Dict, pot: int, to_call: int,
                        our_chips: int, position: str, num_players: int,
                        pot_odds: float, phase: str, strategy_zone: str,
                        spr: float, m_ratio: float, icm_risk_factor: float,
                        all_chip_stacks: List[int] = None) -> Dict:
        draw_potential = hand_strength.get("draw_potential", 0.0)
        
        should_commit = should_commit_based_on_spr(spr, strength, hand_type)
        
        spr_strategy = get_spr_strategy(spr, hand_type)
        
        import logging
        logging.info(f"SPR Analysis: spr={spr:.1f}, commitment={spr_strategy['commitment']}, advice={spr_strategy['advice']}")
        
        effective_strength = strength + draw_potential * (0.7 if num_players <= 3 else 0.5)
        
        if strength >= 0.75:
            if to_call == 0:
                bet_size = get_spr_adjusted_bet_size(spr, pot, strength)
                bet_size = int(bet_size * 1.5 * icm_risk_factor)
                return {"action": "raise", "amount": min(bet_size, our_chips)}
            elif to_call < pot * 1.0:
                if should_commit or spr < 3:
                    raise_amount = to_call * 3.5 + pot * 0.8
                    return {"action": "raise", "amount": min(raise_amount, our_chips)}
                else:
                    return {"action": "call"}
            else:
                if should_commit and strength >= 0.80:
                    return {"action": "call"}
                elif strength >= 0.85 and spr < 5:
                    return {"action": "call"}
                else:
                    if to_call > pot * 1.5 and spr > 7:
                        return {"action": "fold"}
                    return {"action": "call"}
        
        elif strength >= 0.55:
            if to_call == 0:
                bet_size = get_spr_adjusted_bet_size(spr, pot, strength)
                bet_size = int(bet_size * 1.35 * icm_risk_factor)
                return {"action": "raise", "amount": min(bet_size, our_chips)}
            elif pot_odds < 0.3 and to_call < pot:
                return {"action": "call"}
            elif to_call > pot * 0.7:
                if spr < 4 and strength >= 0.60:
                    return {"action": "call"}
                elif strength >= 0.65 and phase != "RIVER":
                    return {"action": "call"}
                else:
                    return {"action": "fold"}
            else:
                return {"action": "call"}
        
        elif strength >= 0.40:
            if to_call == 0:
                if num_players <= 2:
                    bet_size = pot * (0.4 + self.aggression_factor * 0.1)
                    return {"action": "raise", "amount": min(bet_size, our_chips)}
                else:
                    return {"action": "check"}
            elif pot_odds < 0.25:
                return {"action": "call"}
            else:
                return {"action": "fold"}
        
        elif effective_strength >= 0.35:
            if draw_potential >= 0.25:
                if to_call == 0:
                    if num_players <= 3:
                        bet_size = pot * (0.5 + self.bluff_frequency * 0.5)
                        return {"action": "raise", "amount": min(bet_size, our_chips)}
                    else:
                        return {"action": "check"}
                elif pot_odds < draw_potential * 0.8:
                    return {"action": "call"}
                else:
                    return {"action": "fold"}
            else:
                if to_call == 0:
                    return {"action": "check"}
                else:
                    return {"action": "fold"}
        
        else:
            if to_call == 0:
                if self.should_bluff(position, num_players, phase, pot, our_chips):
                    bet_size = pot * (0.65 + self.bluff_frequency * 0.5)
                    return {"action": "raise", "amount": min(bet_size, our_chips)}
                else:
                    return {"action": "check"}
            else:
                return {"action": "fold"}
    
    def calculate_value_bet(self, pot: int, strength: float, num_players: int) -> float:
        base_multiplier = 0.5 + (strength - 0.75) * 0.8
        
        player_adjustment = 1.0 if num_players <= 2 else 0.8
        
        bet_size = pot * base_multiplier * player_adjustment * self.aggression_factor
        
        return max(bet_size, pot * 0.4)
    
    def should_bluff(self, position: str, num_players: int, phase: str,
                     pot: int, our_chips: int) -> bool:
        if our_chips < pot * 2:
            return False
        
        if position == "late":
            bluff_chance = self.bluff_frequency * 1.5
        elif position == "middle":
            bluff_chance = self.bluff_frequency
        else:
            bluff_chance = self.bluff_frequency * 0.5
        
        if num_players > 2:
            bluff_chance *= 0.5
        
        if phase == "RIVER":
            bluff_chance *= 1.3
        
        import random
        return random.random() < bluff_chance
    
    def get_position_multiplier(self, position: str) -> float:
        multipliers = {
            "late": 1.2,
            "middle": 1.0,
            "early": 0.85,
            "heads-up": 1.15,
            "unknown": 1.0
        }
        return multipliers.get(position, 1.0)
    
    def adjust_for_players(self, strength: float, num_players: int) -> float:
        if num_players >= 6:
            return strength * 0.85
        elif num_players >= 4:
            return strength * 0.92
        elif num_players == 2:
            return strength * 1.08
        else:
            return strength
    
    def calculate_ev(self, win_prob: float, pot: int, to_call: int) -> float:
        ev = (win_prob * (pot + to_call)) - ((1 - win_prob) * to_call)
        return ev
    
    def get_min_equity_to_call(self, pot: int, to_call: int) -> float:
        if pot + to_call == 0:
            return 1.0
        return to_call / (pot + to_call)

    def plan_multi_street(self, strength: float, phase: str, pot: int, stack_size: int) -> Dict:
        streets = ["FLOP", "TURN", "RIVER"]
        current_idx = streets.index(phase) if phase in streets else 0
        
        plan = {
            "current_street": phase,
            "remaining_streets": streets[current_idx + 1:],
            "street_strategy": {}
        }
        
        for future_street in plan["remaining_streets"]:
            improvement_factor = 1.05 if strength < 0.5 else 1.02
            future_strength = min(strength * improvement_factor, 0.95)
            
            plan["street_strategy"][future_street] = {
                "expected_strength": future_strength,
                "check_if_weak": future_strength < 0.4,
                "value_bet_if_strong": future_strength > 0.65,
                "fold_if_faced_with_big_bet": future_strength < 0.25
            }
        
        return plan

    def balanced_action(self, strength: float, hand_type: str, phase: str, opponent_model: Dict) -> str:
        if strength >= 0.75:
            if random.random() < 0.8:
                return "raise"
            else:
                return "call"
        elif strength >= 0.5:
            if random.random() < self.bluff_frequency:
                return "raise"
            else:
                return "call"
        elif strength >= 0.3:
            if random.random() < 0.3:
                return "raise"
            else:
                return "call"
        else:
            return "fold"

    def position_adjusted_raise(self, pot: int, position: str, strength: float) -> int:
        """Calculate position-aware raise sizing"""
        base_raise = pot
        position_multiplier = self.get_position_multiplier(position)
        strength_multiplier = 1.5 + (strength * 1.5)  # 1.5x to 3x pot
        
        raise_amount = int(base_raise * position_multiplier * strength_multiplier)
        return max(raise_amount, int(pot * 0.75))
