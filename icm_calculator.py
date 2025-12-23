from typing import List, Dict
import math

class ICMCalculator:
    def __init__(self, payout_structure: List[float] = None):
        self.payout_structure = payout_structure or [0.50, 0.30, 0.20]
    
    def calculate_icm_equity(self, our_chips: int, all_chip_stacks: List[int]) -> float:
        # Safety check - ensure we have a list
        if not isinstance(all_chip_stacks, list):
            return 0.5
        
        total_chips = sum(all_chip_stacks)
        if total_chips == 0:
            return 0.0
        
        our_chip_pct = our_chips / total_chips
        
        num_players = len(all_chip_stacks)
        
        if num_players <= len(self.payout_structure):
            equity = self._accurate_icm(our_chips, all_chip_stacks)
        else:
            equity = our_chip_pct * 0.9
        
        return equity
    
    def _accurate_icm(self, our_chips: int, all_stacks: List[int]) -> float:
        total_chips = sum(all_stacks)
        our_pct = our_chips / total_chips
        
        sorted_stacks = sorted(all_stacks, reverse=True)
        our_rank = sorted_stacks.index(our_chips) + 1
        
        if our_rank == 1:
            base_equity = self.payout_structure[0] * our_pct * 1.2
        elif our_rank == len(all_stacks):
            base_equity = our_pct * 0.6
        else:
            base_equity = our_pct * 0.85
        
        return min(base_equity, 1.0)
    
    def should_risk_elimination(self, our_chips: int, all_stacks: List[int],
                                 pot_size: int, to_call: int,
                                 win_probability: float) -> bool:
        current_equity = self.calculate_icm_equity(our_chips, all_stacks)
        
        stacks_if_win = all_stacks.copy()
        stacks_if_win[stacks_if_win.index(our_chips)] = our_chips + pot_size
        equity_if_win = self.calculate_icm_equity(our_chips + pot_size, stacks_if_win)
        
        chips_after_loss = max(our_chips - to_call, 0)
        if chips_after_loss < 10:
            equity_if_lose = 0.0
        else:
            stacks_if_lose = all_stacks.copy()
            stacks_if_lose[stacks_if_lose.index(our_chips)] = chips_after_loss
            equity_if_lose = self.calculate_icm_equity(chips_after_loss, stacks_if_lose)
        
        ev_call = (win_probability * equity_if_win) + ((1 - win_probability) * equity_if_lose)
        
        return ev_call > current_equity
    
    def get_risk_adjustment_factor(self, our_chips: int, all_stacks: List[int]) -> float:
        # Filter out negative/invalid chip stacks
        valid_stacks = [max(0, chips) for chips in all_stacks]
        total_chips = sum(valid_stacks)
        if total_chips == 0:
            return 1.0
        our_pct = our_chips / total_chips
        num_players = len(valid_stacks)
        
        if num_players == len(self.payout_structure) + 1:
            return 0.7
        
        if num_players == len(self.payout_structure):
            if our_pct < 0.15:
                return 0.5
            else:
                return 1.3
        
        # In the money, but not final table
        if num_players < len(self.payout_structure):
            if our_pct > 0.4:
                return 1.2
            elif our_pct < 0.15:
                return 0.8
            else:
                return 1.0
        
        return 1.0
    
    def should_call_all_in(self, our_chips: int, all_stacks: List[int],
                           pot: int, to_call: int, win_prob: float,
                           is_tournament: bool = True) -> bool:
        if not is_tournament:
            pot_odds = to_call / (pot + to_call)
            return win_prob > pot_odds
        
        return self.should_risk_elimination(our_chips, all_stacks, pot, to_call, win_prob)


def get_m_ratio(our_chips: int, small_blind: int, big_blind: int, ante: int = 0) -> float:
    cost_per_round = small_blind + big_blind + ante
    if cost_per_round == 0:
        return float('inf')
    return our_chips / cost_per_round


def get_strategy_zone(m_ratio: float) -> str:
    if m_ratio > 20:
        return "GREEN"
    elif m_ratio > 10:
        return "YELLOW"
    elif m_ratio > 6:
        return "ORANGE"
    else:
        return "RED"
