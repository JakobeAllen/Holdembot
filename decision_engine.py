from typing import Dict, List, Optional
import math
import random
from icm_calculator import ICMCalculator, get_m_ratio, get_strategy_zone
from spr_calculator import (
    calculate_spr, get_spr_strategy, should_commit_based_on_spr,
    calculate_effective_stack, get_spr_adjusted_bet_size
)

class DecisionEngine:
    # Poker bot decision engine
    
    def __init__(self):
        self.aggression_factor = 1.8  # How aggressive the bot is (optimized for value extraction)
        self.bluff_frequency = 0.18   # 18% bluff rate (optimal for profit)
        self.icm = ICMCalculator()  # Tournament equity calculator
        
    def decide(self, hand_cards: List[str], community_cards: List[str], 
               hand_strength: Dict, phase: str, pot: int, to_call: int,
               our_chips: int, position: str, num_players: int,
               opponent_profiles: List[Dict], current_bet: int,
               all_chip_stacks: List[int] = None, small_blind: int = 5,
               big_blind: int = 10) -> Dict:
        # Decide action with ICM, SPR, and M-ratio integration
        
        strength = hand_strength.get("strength", 0.0)
        hand_type = hand_strength.get("hand_type", "unknown")
        
        # Calculate M-ratio for blind pressure awareness
        m_ratio = get_m_ratio(our_chips, small_blind, big_blind)
        strategy_zone = get_strategy_zone(m_ratio)
        
        # Calculate SPR for commitment decisions
        opponent_chip_avg = our_chips  # Default if no opponent data
        if opponent_profiles:
            opponent_chip_avg = sum([op.get('chips', our_chips) for op in opponent_profiles]) / len(opponent_profiles)
        effective_stack = calculate_effective_stack(our_chips, int(opponent_chip_avg))
        spr = calculate_spr(effective_stack, max(pot, big_blind))
        
        # Get ICM risk adjustment if we have all chip stacks
        icm_risk_factor = 1.0
        if all_chip_stacks and len(all_chip_stacks) > 1:
            icm_risk_factor = self.icm.get_risk_adjustment_factor(
                our_chips, all_chip_stacks
            )
        
        # Calculate pot odds
        if to_call > 0:
            pot_odds = to_call / (pot + to_call) if (pot + to_call) > 0 else 1.0
        else:
            pot_odds = 0.0
        
        # Position multiplier (late position = more aggressive)
        position_multiplier = self.get_position_multiplier(position)
        
        # Adjust strength based on number of players
        adjusted_strength = self.adjust_for_players(strength, num_players)
        
        # Adjust based on position
        adjusted_strength *= position_multiplier
        
        # CRITICAL: ICM Risk Adjustment
        # Reduce risk tolerance based on ICM pressure
        adjusted_strength *= icm_risk_factor
        
        # M-ratio Strategy Zone Adjustments
        if strategy_zone == "RED":
            # Desperation mode - push/fold strategy
            # Need to increase hand ranges to avoid being blinded out
            adjusted_strength *= 1.15
        elif strategy_zone == "ORANGE":
            # Must play more aggressively
            adjusted_strength *= 1.08
        elif strategy_zone == "YELLOW":
            # Standard tight-aggressive
            pass  # No adjustment
        else:  # GREEN
            # Can play more patiently
            adjusted_strength *= 0.95
        
        # Integrate opponent profiles for EXPLOITATIVE play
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
        
        # EXPLOITATIVE ADJUSTMENTS - punish opponent weaknesses
        # vs Rock/TAG (tight passive): Bluff more, steal their blinds
        # vs Fish/LAG (loose aggressive): Value bet bigger, avoid bluffing
        base_aggression = 1.8  # Increased base
        if 'Rock' in opponent_types or avg_passivity > 1.2:
            # Tight opponents - STEAL MORE
            self.aggression_factor = 2.2 + (avg_passivity - avg_aggression) * 0.3
            self.bluff_frequency = 0.25  # Bluff more vs tight players
        elif 'Fish' in opponent_types or avg_vpip > 0.35:
            # Loose opponents - VALUE BET, DON'T BLUFF
            self.aggression_factor = 2.0 + (avg_passivity - avg_aggression) * 0.25
            self.bluff_frequency = 0.10  # Bluff less vs calling stations
        else:
            # Balanced opponents - standard aggressive approach
            self.aggression_factor = base_aggression + (avg_passivity - avg_aggression) * 0.25
            self.bluff_frequency = 0.18 + (0.25 - avg_vpip) * 0.12
        
        # Clamp values
        self.aggression_factor = max(1.2, min(self.aggression_factor, 2.5))  # Raised ceiling
        self.bluff_frequency = max(0.08, min(self.bluff_frequency, 0.30))  # Raised ceiling

        # Logging for analysis
        import logging
        logging.basicConfig(filename='bot_decisions.log', level=logging.INFO, format='%(asctime)s %(message)s')
        logging.info(f"Phase: {phase}, Strength: {strength:.2f}, Pot: {pot}, ToCall: {to_call}, Position: {position}, Players: {num_players}, M-Ratio: {m_ratio:.1f}, Zone: {strategy_zone}, SPR: {spr:.1f}, ICM-Risk: {icm_risk_factor:.2f}, AggFactor: {self.aggression_factor:.2f}, BluffFreq: {self.bluff_frequency:.2f}")

        # CRITICAL: Check for all-in situations with ICM
        if all_chip_stacks and to_call >= our_chips * 0.5:
            # Facing a big decision - use ICM calculator
            should_call = self.icm.should_call_all_in(
                pot, to_call, strength, our_chips, all_chip_stacks, m_ratio
            )
            if not should_call:
                import logging
                logging.info(f"ICM fold: strength={strength:.2f}, to_call={to_call}, chips={our_chips}, M={m_ratio:.1f}")
                return {"action": "fold"}
        
        # Phase-specific strategy with ICM, SPR, M-ratio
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
        # Preflop logic with M-ratio push/fold strategy and position-based ranges
        
        # POSITION-BASED RANGE FILTERING
        # Convert position string to numeric (0=early, 1=middle, 2=late)
        position_numeric = {"early": 0, "middle": 1, "late": 2, "heads-up": 2, "unknown": 1}.get(position, 1)
        
        # Check if hand is playable from this position (only if not in RED/ORANGE zone)
        if hand_evaluator and hand_cards and strategy_zone not in ["RED", "ORANGE"]:
            facing_raise = (to_call > 0)
            is_playable = hand_evaluator.is_playable_hand(
                hand_cards, position_numeric, num_players, facing_raise
            )
            
            if not is_playable:
                # Hand not in opening range for this position
                import logging
                logging.info(f"Position fold: hand not playable from {position} (facing_raise={facing_raise})")
                if to_call > 0:
                    return {"action": "fold"}
                else:
                    return {"action": "check"}
            
            # Apply position multiplier to strength
            position_mult = hand_evaluator.get_position_multiplier(position_numeric, num_players)
            strength *= position_mult
        
        # RED ZONE (M < 6): Push/Fold strategy
        if strategy_zone == "RED":
            # Only push or fold - no calling
            if strength >= 0.45:  # Wide pushing range in desperation
                return {"action": "raise", "amount": our_chips}  # All-in
            else:
                if to_call == 0:
                    return {"action": "check"}
                else:
                    return {"action": "fold"}
        
        # ORANGE ZONE (M 6-10): Very aggressive
        if strategy_zone == "ORANGE":
            if strength >= 0.55:
                # Push aggressively
                return {"action": "raise", "amount": our_chips}
            elif strength >= 0.40 and to_call == 0:
                # Open push
                return {"action": "raise", "amount": our_chips}
            elif to_call > 0:
                if strength >= 0.50:
                    return {"action": "call"}
                else:
                    return {"action": "fold"}
            else:
                return {"action": "check"}
        
        # Premium hands (AA, KK, QQ, AK)
        if strength >= 0.90:
            # Always raise with premium hands - BUILD THE POT
            if to_call == 0:
                # No one has bet - make a MASSIVE raise to extract value
                raise_amount = max(pot * 1.8, pot + 60)  # Increased to 1.8x pot
                return {"action": "raise", "amount": min(raise_amount, our_chips)}
            elif to_call < our_chips * 0.3:
                # 3-BET HUGE with premium hands to build pot and isolate
                raise_amount = to_call * 4.5 + pot * 1.0  # Increased to 4.5x + full pot
                return {"action": "raise", "amount": min(raise_amount, our_chips)}
            else:
                # Big bet in front - call or push
                if strength >= 0.95:
                    return {"action": "raise", "amount": our_chips}  # All-in with AA/KK
                else:
                    return {"action": "call"}
        
        # Strong hands (JJ, TT, AQ, AJ suited)
        elif strength >= 0.75:
            if to_call == 0:
                # Increased bet sizing for value
                raise_amount = pot * 1.3 + 35  # Increased to 1.3x pot
                return {"action": "raise", "amount": min(raise_amount, our_chips)}
            elif to_call < our_chips * 0.2:
                # 3-bet strong hands more often
                if position in ["late", "middle"] and to_call < pot:
                    raise_amount = to_call * 3.5 + pot * 0.75  # Increased 3-bet
                    return {"action": "raise", "amount": min(raise_amount, our_chips)}
                else:
                    return {"action": "call"}
            elif to_call < our_chips * 0.35 and position in ["late", "middle"]:
                return {"action": "call"}
            else:
                return {"action": "fold"}
        
        # Medium hands (pairs 77-99, suited connectors, broadway)
        elif strength >= 0.55:
            if to_call == 0:
                # Open raise from good position - STEAL THOSE BLINDS
                if position == "late":
                    raise_amount = pot * 1.2 + 30  # HUGE raise from button
                    return {"action": "raise", "amount": min(raise_amount, our_chips)}
                elif position == "middle":
                    raise_amount = pot * 0.9 + 25
                    return {"action": "raise", "amount": min(raise_amount, our_chips)}
                else:
                    return {"action": "check"}
            elif to_call < pot * 0.5:  # Increased calling range
                # Good odds - call
                return {"action": "call"}
            elif to_call < our_chips * 0.15 and num_players <= 4:
                # Small bet, few players - call
                return {"action": "call"}
            else:
                return {"action": "fold"}
        
        # Speculative hands (small pairs, suited cards)
        elif strength >= 0.40:
            if to_call == 0:
                if position == "late" and num_players <= 4:
                    # BLIND STEAL - take those free chips from BUTTON!
                    raise_amount = pot * 1.5 + 25  # MASSIVE steal sizing
                    return {"action": "raise", "amount": min(raise_amount, our_chips)}
                elif position == "middle" and num_players <= 3:
                    # Steal from middle too
                    raise_amount = pot * 1.0 + 15
                    return {"action": "raise", "amount": min(raise_amount, our_chips)}
                else:
                    return {"action": "check"}
            elif to_call < pot * 0.3 and num_players >= 3:
                # Multiway pot with good odds
                return {"action": "call"}
            else:
                return {"action": "fold"}
        
        # Weak hands
        else:
            if to_call == 0 and position == "late" and num_players <= 3:
                # AGGRESSIVE blind steal with any two cards from button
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
        # Postflop logic with SPR-based commitment
        
        draw_potential = hand_strength.get("draw_potential", 0.0)
        
        # SPR-based commitment check
        should_commit = should_commit_based_on_spr(spr, strength, hand_type)
        
        # Get SPR strategy
        spr_strategy = get_spr_strategy(spr, hand_type)
        
        import logging
        logging.info(f"SPR Analysis: spr={spr:.1f}, commitment={spr_strategy['commitment']}, advice={spr_strategy['advice']}")
        
        # Calculate effective strength (made hand + draws)
        effective_strength = strength + draw_potential * (0.7 if num_players <= 3 else 0.5)
        
        # Very strong hands (two pair or better)
        if strength >= 0.75:
            if to_call == 0:
                # Use SPR-adjusted bet sizing - EXTRACT MAXIMUM VALUE
                bet_size = get_spr_adjusted_bet_size(spr, pot, strength)
                # Boost bet size MASSIVELY for value extraction (50% increase)
                bet_size = int(bet_size * 1.5 * icm_risk_factor)
                return {"action": "raise", "amount": min(bet_size, our_chips)}
            elif to_call < pot * 1.0:  # Call up to pot-sized bets
                # Check SPR commitment level
                if should_commit or spr < 3:
                    # Low SPR or strong hand - get it in AGGRESSIVELY
                    raise_amount = to_call * 3.5 + pot * 0.8  # HUGE re-raise
                    return {"action": "raise", "amount": min(raise_amount, our_chips)}
                else:
                    return {"action": "call"}
            else:
                # Large bet in front - use SPR to decide
                if should_commit and strength >= 0.80:
                    return {"action": "call"}
                elif strength >= 0.85 and spr < 5:
                    return {"action": "call"}
                else:
                    # High SPR - can fold strong hands to huge bets
                    if to_call > pot * 1.5 and spr > 7:
                        return {"action": "fold"}
                    return {"action": "call"}
        
        # Strong hands (top pair good kicker, overpair)
        elif strength >= 0.55:
            if to_call == 0:
                # SPR-adjusted bet sizing - BET BIG FOR VALUE
                bet_size = get_spr_adjusted_bet_size(spr, pot, strength)
                # Increase bet size by 35% for value
                bet_size = int(bet_size * 1.35 * icm_risk_factor)
                return {"action": "raise", "amount": min(bet_size, our_chips)}
            elif pot_odds < 0.3 and to_call < pot:
                # Good price - call
                return {"action": "call"}
            elif to_call > pot * 0.7:
                # Big bet - check SPR commitment
                if spr < 4 and strength >= 0.60:
                    # Low SPR - committed with top pair
                    return {"action": "call"}
                elif strength >= 0.65 and phase != "RIVER":
                    return {"action": "call"}
                else:
                    return {"action": "fold"}
            else:
                return {"action": "call"}
        
        # Medium hands (middle pair, weak top pair)
        elif strength >= 0.40:
            if to_call == 0:
                # Check or small bet
                if num_players <= 2:
                    bet_size = pot * (0.4 + self.aggression_factor * 0.1)
                    return {"action": "raise", "amount": min(bet_size, our_chips)}
                else:
                    return {"action": "check"}
            elif pot_odds < 0.25:
                return {"action": "call"}
            else:
                return {"action": "fold"}
        
        # Draws and weak hands
        elif effective_strength >= 0.35:
            # We have a draw
            if draw_potential >= 0.25:
                # Strong draw
                if to_call == 0:
                    # Semi-bluff
                    if num_players <= 3:
                        bet_size = pot * (0.5 + self.bluff_frequency * 0.5)
                        return {"action": "raise", "amount": min(bet_size, our_chips)}
                    else:
                        return {"action": "check"}
                elif pot_odds < draw_potential * 0.8:
                    # Good pot odds for draw
                    return {"action": "call"}
                else:
                    return {"action": "fold"}
            else:
                # Weak hand, no draw
                if to_call == 0:
                    return {"action": "check"}
                else:
                    return {"action": "fold"}
        
        # Bluffs and very weak hands
        else:
            if to_call == 0:
                # Bluff opportunity
                if self.should_bluff(position, num_players, phase, pot, our_chips):
                    bet_size = pot * (0.65 + self.bluff_frequency * 0.5)
                    return {"action": "raise", "amount": min(bet_size, our_chips)}
                else:
                    return {"action": "check"}
            else:
                # Fold to any bet with nothing
                return {"action": "fold"}
    
    def calculate_value_bet(self, pot: int, strength: float, num_players: int) -> float:
        # Value bet size
        # Stronger hands bet more
        base_multiplier = 0.5 + (strength - 0.75) * 0.8
        
        # Fewer players = can bet more
        player_adjustment = 1.0 if num_players <= 2 else 0.8
        
        bet_size = pot * base_multiplier * player_adjustment * self.aggression_factor
        
        return max(bet_size, pot * 0.4)  # At least 40% pot
    
    def should_bluff(self, position: str, num_players: int, phase: str,
                     pot: int, our_chips: int) -> bool:
        # Should bluff
        
        # Don't bluff if short-stacked
        if our_chips < pot * 2:
            return False
        
        # More likely to bluff in late position
        if position == "late":
            bluff_chance = self.bluff_frequency * 1.5
        elif position == "middle":
            bluff_chance = self.bluff_frequency
        else:
            bluff_chance = self.bluff_frequency * 0.5
        
        # Less likely to bluff multiway
        if num_players > 2:
            bluff_chance *= 0.5
        
        # More likely to bluff on river (fewer cards to come)
        if phase == "RIVER":
            bluff_chance *= 1.3
        
        # Random decision based on bluff frequency
        import random
        return random.random() < bluff_chance
    
    def get_position_multiplier(self, position: str) -> float:
        # Position multiplier
        multipliers = {
            "late": 1.2,
            "middle": 1.0,
            "early": 0.85,
            "heads-up": 1.15,
            "unknown": 1.0
        }
        return multipliers.get(position, 1.0)
    
    def adjust_for_players(self, strength: float, num_players: int) -> float:
        # Adjust for player count
        # More players = need stronger hand
        if num_players >= 6:
            return strength * 0.85
        elif num_players >= 4:
            return strength * 0.92
        elif num_players == 2:
            return strength * 1.08  # Heads-up - can play more hands
        else:
            return strength
    
    def calculate_ev(self, win_prob: float, pot: int, to_call: int) -> float:
        # Expected Value
        # EV = (Prob of winning * Pot) - (Prob of losing * Cost to call)
        ev = (win_prob * (pot + to_call)) - ((1 - win_prob) * to_call)
        return ev
    
    def get_min_equity_to_call(self, pot: int, to_call: int) -> float:
        # Min equity to call
        if pot + to_call == 0:
            return 1.0
        return to_call / (pot + to_call)

    def plan_multi_street(self, strength: float, phase: str, pot: int, stack_size: int) -> Dict:
        """Plan action through all remaining streets"""
        streets = ["FLOP", "TURN", "RIVER"]
        current_idx = streets.index(phase) if phase in streets else 0
        
        plan = {
            "current_street": phase,
            "remaining_streets": streets[current_idx + 1:],
            "street_strategy": {}
        }
        
        # Estimate strength improvements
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
        """Generate balanced range of actions (GTO-inspired)"""
        if strength >= 0.75:
            if random.random() < 0.8:
                return "raise"  # Value bet strong hands
            else:
                return "call"   # Trap with slow play occasionally
        elif strength >= 0.5:
            if random.random() < self.bluff_frequency:
                return "raise"  # Strategic bluff
            else:
                return "call"
        elif strength >= 0.3:
            if random.random() < 0.3:
                return "raise"  # Aggressive with marginal hands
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
