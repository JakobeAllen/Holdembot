"""
ICM Calculator - Independent Chip Model for Tournament Strategy
Critical for making +EV decisions based on payout structure
"""
from typing import List, Dict
import math

class ICMCalculator:
    """Calculate ICM equity and adjust decisions for tournaments"""
    
    def __init__(self, payout_structure: List[float] = None):
        """
        Initialize with payout structure
        Default: Top 3 pay (50%, 30%, 20%)
        """
        self.payout_structure = payout_structure or [0.50, 0.30, 0.20]
    
    def calculate_icm_equity(self, our_chips: int, all_chip_stacks: List[int]) -> float:
        """
        Calculate our ICM equity (% of prize pool we expect to win)
        Simplified ICM calculation
        """
        total_chips = sum(all_chip_stacks)
        if total_chips == 0:
            return 0.0
        
        # Simple approximation: your chip % adjusted for position
        our_chip_pct = our_chips / total_chips
        
        # Adjust for tournament dynamics (chip value is non-linear)
        # Having 50% of chips doesn't mean 50% equity
        num_players = len(all_chip_stacks)
        
        if num_players <= len(self.payout_structure):
            # In the money - use accurate calculation
            equity = self._accurate_icm(our_chips, all_chip_stacks)
        else:
            # Far from money - chips are closer to face value
            # But still worth less than chip EV
            equity = our_chip_pct * 0.9  # Slight discount
        
        return equity
    
    def _accurate_icm(self, our_chips: int, all_stacks: List[int]) -> float:
        """
        More accurate ICM calculation for ITM scenarios
        Simplified version - full ICM requires complex probability trees
        """
        total_chips = sum(all_stacks)
        our_pct = our_chips / total_chips
        
        # Find our rank
        sorted_stacks = sorted(all_stacks, reverse=True)
        our_rank = sorted_stacks.index(our_chips) + 1
        
        # Estimate equity based on rank and chip %
        if our_rank == 1:
            # Chip leader - expect between 1st and 2nd place payout
            base_equity = self.payout_structure[0] * our_pct * 1.2
        elif our_rank == len(all_stacks):
            # Short stack - expect less than chip %
            base_equity = our_pct * 0.6
        else:
            # Middle stack - close to chip %
            base_equity = our_pct * 0.85
        
        return min(base_equity, 1.0)
    
    def should_risk_elimination(self, our_chips: int, all_stacks: List[int],
                                 pot_size: int, to_call: int,
                                 win_probability: float) -> bool:
        """
        Determine if risking elimination is +EV in tournament
        
        Returns True if the risk is worth it based on ICM
        """
        # Calculate ICM before and after winning/losing
        current_equity = self.calculate_icm_equity(our_chips, all_stacks)
        
        # If we call and win
        stacks_if_win = all_stacks.copy()
        stacks_if_win[stacks_if_win.index(our_chips)] = our_chips + pot_size
        equity_if_win = self.calculate_icm_equity(our_chips + pot_size, stacks_if_win)
        
        # If we call and lose
        chips_after_loss = max(our_chips - to_call, 0)
        if chips_after_loss < 10:
            equity_if_lose = 0.0  # Eliminated
        else:
            stacks_if_lose = all_stacks.copy()
            stacks_if_lose[stacks_if_lose.index(our_chips)] = chips_after_loss
            equity_if_lose = self.calculate_icm_equity(chips_after_loss, stacks_if_lose)
        
        # Calculate EV of calling
        ev_call = (win_probability * equity_if_win) + ((1 - win_probability) * equity_if_lose)
        
        # If EV of calling > current equity, it's a good risk
        return ev_call > current_equity
    
    def get_risk_adjustment_factor(self, our_chips: int, all_stacks: List[int]) -> float:
        """
        Get a multiplier for how risk-averse we should be
        
        Returns:
        - < 1.0: Be more conservative (near bubble, short stack)
        - 1.0: Normal risk tolerance
        - > 1.0: Can be more aggressive (chip leader, far from money)
        """
        total_chips = sum(all_stacks)
        our_pct = our_chips / total_chips
        num_players = len(all_stacks)
        
        # Near bubble (just outside money)
        if num_players == len(self.payout_structure) + 1:
            return 0.7  # Very conservative
        
        # On the bubble
        if num_players == len(self.payout_structure):
            if our_pct < 0.15:
                return 0.5  # Extremely conservative - trying to ladder
            else:
                return 1.3  # Aggressive - bully short stacks
        
        # In the money, but not final table
        if num_players < len(self.payout_structure):
            if our_pct > 0.4:
                return 1.2  # Chip leader - apply pressure
            elif our_pct < 0.15:
                return 0.8  # Short stack - survival mode
            else:
                return 1.0
        
        # Far from money
        return 1.0
    
    def should_call_all_in(self, our_chips: int, all_stacks: List[int],
                           pot: int, to_call: int, win_prob: float,
                           is_tournament: bool = True) -> bool:
        """
        Decide whether to call an all-in bet
        
        In tournaments, considers ICM
        In cash games, just uses pot odds
        """
        if not is_tournament:
            # Cash game - simple pot odds
            pot_odds = to_call / (pot + to_call)
            return win_prob > pot_odds
        
        # Tournament - use ICM
        return self.should_risk_elimination(our_chips, all_stacks, pot, to_call, win_prob)


def get_m_ratio(our_chips: int, small_blind: int, big_blind: int, ante: int = 0) -> float:
    """
    Calculate M-ratio (Harrington's M)
    M = Stack / (SB + BB + Antes)
    
    M > 20: Green zone (comfortable)
    M 10-20: Yellow zone (cautious)
    M 6-10: Orange zone (push/fold)
    M < 6: Red zone (critical)
    """
    cost_per_round = small_blind + big_blind + ante
    if cost_per_round == 0:
        return float('inf')
    return our_chips / cost_per_round


def get_strategy_zone(m_ratio: float) -> str:
    """Get strategy zone based on M-ratio"""
    if m_ratio > 20:
        return "GREEN"  # Comfortable - can play normal
    elif m_ratio > 10:
        return "YELLOW"  # Cautious - avoid marginal spots
    elif m_ratio > 6:
        return "ORANGE"  # Push/fold - limited options
    else:
        return "RED"  # Critical - survival mode
