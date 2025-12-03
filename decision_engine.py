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
        self.action_history = []
        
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
        
        randomization = random.uniform(0.97, 1.03)
        adjusted_strength *= randomization
        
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
        opponent_ranges = []
        if opponent_profiles:
            total_agg = sum([op.get('aggression', 1.0) for op in opponent_profiles])
            total_pass = sum([op.get('passivity', 1.0) for op in opponent_profiles])
            total_vpip = sum([op.get('vpip', 0.2) for op in opponent_profiles])
            avg_aggression = total_agg / len(opponent_profiles)
            avg_passivity = total_pass / len(opponent_profiles)
            avg_vpip = total_vpip / len(opponent_profiles)
            opponent_types = [op.get('type', 'unknown') for op in opponent_profiles]
            opponent_ranges = [op.get('range', 'random') for op in opponent_profiles]
        
        if num_players >= 7:
            base_aggression = 1.0
        elif num_players >= 5:
            base_aggression = 1.3
        else:
            base_aggression = 1.6
        
        if 'LAG' in opponent_types or 'maniac' in opponent_types:
            self.aggression_factor = 1.1 if num_players <= 4 else 0.9
            self.bluff_frequency = 0.06 if num_players <= 4 else 0.03
        elif 'Rock' in opponent_types or avg_passivity > 1.2:
            self.aggression_factor = (1.5 + (avg_passivity - avg_aggression) * 0.2) if num_players <= 4 else 1.2
            self.bluff_frequency = 0.20 if num_players <= 4 else 0.10
        elif 'Fish' in opponent_types or avg_vpip > 0.35:
            self.aggression_factor = (1.4 + (avg_passivity - avg_aggression) * 0.15) if num_players <= 4 else 1.1
            self.bluff_frequency = 0.04 if num_players <= 4 else 0.02
        else:
            self.aggression_factor = base_aggression + (avg_passivity - avg_aggression) * 0.15
            self.bluff_frequency = (0.12 + (0.25 - avg_vpip) * 0.08) if num_players <= 4 else 0.06
        
        stack_multiplier = 1.0
        if our_chips > 1500:
            stack_multiplier = 1.10
        elif our_chips < 500:
            stack_multiplier = 0.90
        
        self.aggression_factor *= stack_multiplier
        self.aggression_factor = max(0.9, min(self.aggression_factor, 1.8))
        self.bluff_frequency = max(0.03, min(self.bluff_frequency, 0.25))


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
            decision = self.decide_preflop(
                adjusted_strength, hand_type, pot, to_call, our_chips,
                position, num_players, pot_odds, strategy_zone, spr, m_ratio,
                icm_risk_factor, all_chip_stacks, hand_cards, 
                getattr(self, 'hand_evaluator', None)
            )
        else:
            hand_strength['community_cards'] = community_cards
            hand_strength['our_cards'] = hand_cards
            decision = self.decide_postflop(
                adjusted_strength, hand_type, hand_strength, pot, to_call,
                our_chips, position, num_players, pot_odds, phase,
                strategy_zone, spr, m_ratio, icm_risk_factor, all_chip_stacks,
                opponent_profiles
            )
        
        self.action_history.append({
            'phase': phase,
            'action': decision.get('action'),
            'amount': decision.get('amount', 0)
        })
        if len(self.action_history) > 10:
            self.action_history.pop(0)
        
        return decision
    
    def decide_preflop(self, strength: float, hand_type: str, pot: int,
                       to_call: int, our_chips: int, position: str,
                       num_players: int, pot_odds: float, strategy_zone: str,
                       spr: float, m_ratio: float, icm_risk_factor: float,
                       all_chip_stacks: List[int] = None, hand_cards: List[str] = None,
                       hand_evaluator = None) -> Dict:
        
        position_numeric = {"early": 0, "middle": 1, "late": 2, "heads-up": 2, "unknown": 1}.get(position, 1)
        
        if hand_evaluator and hand_cards:
            facing_raise = (to_call > 0)
            is_playable = hand_evaluator.is_playable_hand(
                hand_cards, position_numeric, num_players, facing_raise
            )
            
            if not is_playable:
                import logging
                logging.info(f"Fold: unplayable hand from {position}")
                if to_call > 0:
                    return {"action": "fold"}
                else:
                    return {"action": "check"}
            
            # Position multiplier already applied in main decide() method - don't double-apply
        
        if strategy_zone == "RED":
            if strength >= 0.45:
                return {"action": "raise", "amount": our_chips}
            else:
                if to_call == 0:
                    return {"action": "check"}
                else:
                    return {"action": "fold"}
        
        if strategy_zone == "ORANGE":
            threshold = 0.58 if num_players >= 6 else 0.55
            if strength >= threshold:
                return {"action": "raise", "amount": our_chips}
            elif strength >= 0.50 and to_call == 0:
                return {"action": "raise", "amount": our_chips}
            elif to_call > 0:
                if strength >= 0.55:
                    return {"action": "call"}
                else:
                    return {"action": "fold"}
            else:
                return {"action": "check"}
        
        if strength >= 0.90:
            if to_call == 0:
                size_mult = 1.4 if num_players >= 6 else 1.8
                raise_amount = max(pot * size_mult, pot + 50)
                return {"action": "raise", "amount": min(raise_amount, our_chips)}
            elif to_call < our_chips * 0.3:
                size_mult = 3.5 if num_players >= 6 else 4.5
                raise_amount = to_call * size_mult + pot * 0.8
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
        
        elif strength >= 0.62 if num_players >= 6 else 0.58:
            if to_call == 0:
                if position == "late":
                    size_mult = 0.8 if num_players >= 6 else 1.0
                    raise_amount = pot * size_mult + 20
                    return {"action": "raise", "amount": min(raise_amount, our_chips)}
                elif position == "middle" and num_players <= 5:
                    raise_amount = pot * 0.7 + 15
                    return {"action": "raise", "amount": min(raise_amount, our_chips)}
                else:
                    return {"action": "check"}
            elif to_call < pot * 0.4:
                return {"action": "call"}
            elif to_call < our_chips * 0.12:
                return {"action": "call"}
            else:
                return {"action": "fold"}
        
        elif strength >= 0.40:
            if to_call == 0:
                if position == "late" and num_players <= 5:
                    raise_amount = pot * 1.5 + 25
                    return {"action": "raise", "amount": min(raise_amount, our_chips)}
                elif position == "middle" and num_players <= 3:
                    raise_amount = pot * 1.0 + 15
                    return {"action": "raise", "amount": min(raise_amount, our_chips)}
                else:
                    return {"action": "check"}
            elif to_call > 0 and to_call < pot * 0.5 and num_players >= 3 and position == "late":
                if strength >= 0.55 and random.random() < 0.35:
                    raise_amount = to_call * 4.5 + pot * 0.4
                    return {"action": "raise", "amount": min(raise_amount, our_chips)}
                else:
                    return {"action": "call"}
            elif to_call < pot * 0.3 and num_players >= 3:
                return {"action": "call"}
            else:
                return {"action": "fold"}
        
        else:
            # Hands below 0.40 strength should mostly fold/check
            if to_call == 0:
                # Only steal blinds from late position in 3-player or less with decent strength
                if position == "late" and num_players <= 3 and strength >= 0.30:
                    if pot <= 20 and random.random() < 0.35:
                        raise_amount = pot * 1.0 + 12
                        import logging
                        logging.info(f"Blind steal from late position (strength={strength:.2f})")
                        return {"action": "raise", "amount": min(raise_amount, our_chips)}
                return {"action": "check"}
            else:
                return {"action": "fold"}
    
    def decide_postflop(self, strength: float, hand_type: str,
                        hand_strength: Dict, pot: int, to_call: int,
                        our_chips: int, position: str, num_players: int,
                        pot_odds: float, phase: str, strategy_zone: str,
                        spr: float, m_ratio: float, icm_risk_factor: float,
                        all_chip_stacks: List[int] = None,
                        opponent_profiles: List[Dict] = None) -> Dict:
        draw_potential = hand_strength.get("draw_potential", 0.0)
        
        last_action = self.action_history[-1] if self.action_history else None
        was_preflop_raiser = (last_action and last_action.get('phase') == 'PREFLOP' 
                             and last_action.get('action') in ['raise', 'bet'])
        
        if phase == 'FLOP' and was_preflop_raiser and to_call == 0:
            cbet_chance = random.random()
            tight_opponent_count = sum(1 for op in opponent_profiles 
                                      if op.get('vpip', 0.3) < 0.20) if opponent_profiles else 0
            cbet_frequency = 0.75 if tight_opponent_count > 0 else 0.65
            
            if cbet_chance < cbet_frequency:
                cbet_size = int(pot * random.uniform(0.5, 0.7))
                print(f"🎯 C-BET: Firing on flop | Was preflop raiser | Bet ${cbet_size} ({cbet_size/pot*100:.0f}% pot) | Tight opps: {tight_opponent_count}")
                return {"action": "raise", "amount": min(cbet_size, our_chips)}
        
        should_commit = should_commit_based_on_spr(spr, strength, hand_type)
        
        spr_strategy = get_spr_strategy(spr, hand_type)
        
        import logging
        logging.info(f"SPR Analysis: spr={spr:.1f}, commitment={spr_strategy['commitment']}, advice={spr_strategy['advice']}")
        
        board_texture = self.analyze_board_texture(hand_strength.get('community_cards', []))
        blocker_value = 0.0
        if 'our_cards' in hand_strength:
            blocker_value = self.calculate_blockers(hand_strength['our_cards'], board_texture)
        
        multi_street_plan = self.plan_multi_street(strength, phase, pot, our_chips, draw_potential)
        
        draw_weight = 0.5 if num_players <= 3 else 0.3
        if num_players >= 6:
            draw_weight = 0.2
        effective_strength = strength + draw_potential * draw_weight + blocker_value
        
        # Removed trapping logic - just bet strong hands for value
        # Trapping loses money in 8-player poker
        
        if strength >= 0.75:
            if to_call == 0:
                base_bet_pct = random.uniform(0.60, 0.75)
                if strength >= 0.85:
                    base_bet_pct = random.uniform(0.65, 0.80)
                
                bet_size = int(pot * base_bet_pct)
                
                if opponent_profiles:
                    fish_count = sum(1 for op in opponent_profiles if op.get('type') == 'Fish')
                    loose_count = sum(1 for op in opponent_profiles if op.get('vpip', 0.3) > 0.35)
                    if fish_count > 0 or loose_count > 0:
                        bet_size = int(bet_size * 1.15)
                
                if board_texture['texture'] == 'wet' and strength >= 0.85:
                    bet_size = int(bet_size * 1.10)
                elif board_texture['texture'] == 'dry' and phase == 'RIVER':
                    bet_size = int(bet_size * 1.05)
                
                bet_size = int(bet_size * icm_risk_factor)
                return {"action": "raise", "amount": min(max(bet_size, 5), our_chips)}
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
        
        elif strength >= 0.65 if num_players >= 6 else 0.60:
            if to_call == 0:
                base_bet_pct = random.uniform(0.50, 0.65)
                bet_size = int(pot * base_bet_pct)
                
                if opponent_profiles:
                    fish_count = sum(1 for op in opponent_profiles if op.get('type') == 'Fish')
                    if fish_count > 0:
                        bet_size = int(bet_size * 1.10)
                
                bet_size = int(bet_size * icm_risk_factor)
                
                if board_texture['texture'] == 'wet':
                    bet_size = int(bet_size * 1.05)
                
                return {"action": "raise", "amount": min(bet_size, our_chips)}
            elif pot_odds < 0.25 if num_players >= 6 else 0.3 and to_call < pot:
                return {"action": "call"}
            elif to_call > pot * 0.6:
                if spr < 4 and strength >= 0.65:
                    return {"action": "call"}
                elif strength >= 0.70 and phase != "RIVER":
                    return {"action": "call"}
                else:
                    return {"action": "fold"}
            else:
                return {"action": "call"}
        
        elif strength >= 0.40:
            if to_call == 0:
                tight_count = sum(1 for op in opponent_profiles 
                                 if op.get('vpip', 0.3) < 0.20) if opponent_profiles else 0
                
                bluff_chance = self.bluff_frequency + (tight_count * 0.08)
                
                if random.random() < bluff_chance or num_players <= 2:
                    bluff_size_pct = random.uniform(0.35, 0.45)
                    bet_size = int(pot * bluff_size_pct)
                    return {"action": "raise", "amount": min(max(bet_size, 5), our_chips)}
                else:
                    return {"action": "check"}
            elif pot_odds < 0.25:
                return {"action": "call"}
            elif phase == "RIVER" and strength >= 0.45 and to_call <= pot * 1.0:
                if opponent_profiles:
                    lag_count = sum(1 for op in opponent_profiles if op.get('type') in ['LAG', 'maniac'])
                    loose_count = sum(1 for op in opponent_profiles if op.get('vpip', 0.3) > 0.40)
                    if (lag_count > 0 or loose_count > 0) and to_call <= pot * 1.5 and strength >= 0.40:
                        return {"action": "call"}
                return {"action": "fold"}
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
                elif draw_potential >= 0.35 and phase != "RIVER":
                    implied_odds = (pot + min(our_chips, pot * 1.5)) / max(to_call, 1)
                    if implied_odds >= 3.0:
                        return {"action": "call"}
                    else:
                        return {"action": "fold"}
                else:
                    return {"action": "fold"}
            else:
                if to_call == 0:
                    return {"action": "check"}
                else:
                    return {"action": "fold"}
        
        else:
            # Don't bluff with garbage hands - just check/fold
            if to_call == 0:
                return {"action": "check"}
            else:
                return {"action": "fold"}
    
    def calculate_value_bet(self, pot: int, strength: float, num_players: int) -> float:
        if strength >= 0.85:
            base_multiplier = 0.9 + (strength - 0.85) * 1.2
        elif strength >= 0.75:
            base_multiplier = 0.7 + (strength - 0.75) * 1.0
        else:
            base_multiplier = 0.5 + (strength - 0.65) * 0.8
        
        player_adjustment = 1.1 if num_players <= 2 else 0.85
        
        bet_size = pot * base_multiplier * player_adjustment * self.aggression_factor
        
        return max(bet_size, pot * 0.5)
    
    def should_bluff(self, position: str, num_players: int, phase: str,
                     pot: int, our_chips: int) -> bool:
        if our_chips < pot * 2:
            return False
        
        fold_equity = 0.5
        if position == "late":
            fold_equity = 0.6
            bluff_chance = self.bluff_frequency * 1.5
        elif position == "middle":
            fold_equity = 0.5
            bluff_chance = self.bluff_frequency
        else:
            fold_equity = 0.3
            bluff_chance = self.bluff_frequency * 0.5
        
        # Severely reduce bluffing in multi-way pots (8-player)
        if num_players >= 7:
            bluff_chance *= 0.08
            fold_equity *= 0.35
        elif num_players >= 5:
            bluff_chance *= 0.20
            fold_equity *= 0.50
        elif num_players > 2:
            bluff_chance *= 0.4
            fold_equity *= 0.65
        
        if phase == "RIVER":
            bluff_chance *= 1.3
        
        if fold_equity < 0.4:
            return False
        
        import random
        return random.random() < bluff_chance
    
    def analyze_board_texture(self, community_cards: List[str]) -> Dict:
        if len(community_cards) < 3:
            return {"texture": "unknown", "wetness": 0.5, "paired": False}
        
        ranks = [c[0] for c in community_cards]
        suits = [c[1] for c in community_cards]
        
        suit_counts = {}
        for s in suits:
            suit_counts[s] = suit_counts.get(s, 0) + 1
        
        flush_draw = max(suit_counts.values()) >= 3
        
        rank_counts = {}
        for r in ranks:
            rank_counts[r] = rank_counts.get(r, 0) + 1
        paired = max(rank_counts.values()) >= 2
        
        rank_values = []
        for r in ranks:
            if r == 'A': rank_values.append(14)
            elif r == 'K': rank_values.append(13)
            elif r == 'Q': rank_values.append(12)
            elif r == 'J': rank_values.append(11)
            elif r == 'T': rank_values.append(10)
            else: rank_values.append(int(r))
        
        rank_values.sort()
        straight_draw = False
        if len(rank_values) >= 3:
            if rank_values[-1] - rank_values[0] <= 4:
                straight_draw = True
        
        wetness = 0.3
        if flush_draw: wetness += 0.3
        if straight_draw: wetness += 0.25
        if paired: wetness += 0.15
        
        texture = "dry"
        if wetness > 0.7:
            texture = "wet"
        elif wetness > 0.5:
            texture = "medium"
        
        return {"texture": texture, "wetness": wetness, "paired": paired, "flush_draw": flush_draw, "straight_draw": straight_draw}
    
    def calculate_blockers(self, our_cards: List[str], board_texture: Dict) -> float:
        blocker_value = 0.0
        
        for card in our_cards:
            rank = card[0]
            if rank in ['A', 'K']:
                blocker_value += 0.15
            elif rank in ['Q', 'J']:
                blocker_value += 0.08
        
        return min(blocker_value, 0.3)
    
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

    def plan_multi_street(self, strength: float, phase: str, pot: int, stack_size: int, draw_potential: float = 0.0) -> Dict:
        streets = ["FLOP", "TURN", "RIVER"]
        current_idx = streets.index(phase) if phase in streets else 0
        
        remaining_streets = len(streets) - current_idx - 1
        
        plan = {
            "current_street": phase,
            "remaining_streets": streets[current_idx + 1:],
            "pot_commitment": 0.0,
            "future_action_cost": 0.0,
            "street_strategy": {}
        }
        
        expected_pot_growth = pot * (0.5 ** remaining_streets)
        future_bet_size = pot * 0.65
        plan["future_action_cost"] = future_bet_size * remaining_streets
        plan["pot_commitment"] = (pot + plan["future_action_cost"]) / max(stack_size, 1)
        
        for i, future_street in enumerate(plan["remaining_streets"]):
            if draw_potential > 0.2 and i == 0:
                improvement_factor = 1.0 + (draw_potential * 0.8)
            else:
                improvement_factor = 1.02 if strength < 0.5 else 1.01
            
            future_strength = min(strength * improvement_factor, 0.95)
            
            plan["street_strategy"][future_street] = {
                "expected_strength": future_strength,
                "should_bet": future_strength > 0.60,
                "should_check": 0.35 < future_strength < 0.60,
                "should_fold_to_bet": future_strength < 0.35,
                "commit_stack": future_strength > 0.80 and plan["pot_commitment"] < 0.7
            }
        
        return plan

    def balanced_action(self, strength: float, hand_type: str, phase: str, opponent_model: Dict) -> str:
        if strength >= 0.75:
            if random.random() < 0.85:
                return "raise"
            else:
                return "call"
        elif strength >= 0.5:
            rand_val = random.random()
            if rand_val < self.bluff_frequency:
                return "raise"
            elif rand_val < 0.7:
                return "call"
            else:
                return "call"
        elif strength >= 0.3:
            if random.random() < 0.25:
                return "raise"
            else:
                return "call"
        else:
            if random.random() < 0.05:
                return "raise"
            return "fold"

    def position_adjusted_raise(self, pot: int, position: str, strength: float) -> int:
        base_raise = pot
        position_multiplier = self.get_position_multiplier(position)
        strength_multiplier = 1.5 + (strength * 1.5)  # 1.5x to 3x pot
        
        raise_amount = int(base_raise * position_multiplier * strength_multiplier)
        return max(raise_amount, int(pot * 0.75))
