from typing import Dict, List
from collections import defaultdict

class OpponentTracker:
    def __init__(self):
        self.player_stats = defaultdict(lambda: {
            "hands_played": 0,
            "hands_won": 0,
            "total_bets": 0,
            "total_raises": 0,
            "total_calls": 0,
            "total_folds": 0,
            "aggressive_actions": 0,
            "passive_actions": 0,
            "showdown_hands": [],
            "preflop_raises": 0,
            "preflop_calls": 0,
            "preflop_folds": 0,
            "continuation_bets": 0,
            "continuation_bet_opportunities": 0,
            "bluff_attempts": 0,
            "value_bets": 0,
            "chips_won": 0,
            "chips_lost": 0,
            "current_chips": 0,
            "bet_sizes": [],
            "street_aggression": {"FLOP": 0, "TURN": 0, "RIVER": 0},
            "street_calls": {"FLOP": 0, "TURN": 0, "RIVER": 0},
            "street_folds": {"FLOP": 0, "TURN": 0, "RIVER": 0},
            "fold_to_aggression": 0,
            "showdown_strength": [],
            "river_bluffs": 0,
            "last_actions": [],
            "small_bets": [],
            "medium_bets": [],
            "large_bets": [],
            "overbet_count": 0
        })
        
        self.last_aggressor = None
        self.last_phase = None
        self.hand_history = defaultdict(list)
    
    def observe_state(self, state: Dict, players: List[Dict]):
        # Update opponent models
        phase = state.get("phase", "UNKNOWN")
        current_player = state.get("currentPlayer")
        
        if phase != self.last_phase:
            self.last_phase = phase
        
        for player in players:
            player_id = player.get("id")
            chips = player.get("chips", 0)
            self.player_stats[player_id]["current_chips"] = chips
        
        if current_player:
            self.last_aggressor = current_player
    
    def record_action(self, player_id: str, action: str, amount: int = 0, phase: str = "UNKNOWN", pot: int = 0):
        stats = self.player_stats[player_id]

        if amount > 0:
            stats["bet_sizes"].append(amount)
            
            if pot > 0:
                bet_ratio = amount / pot
                if bet_ratio < 0.4:
                    stats["small_bets"].append(amount)
                elif bet_ratio < 0.8:
                    stats["medium_bets"].append(amount)
                elif bet_ratio < 1.5:
                    stats["large_bets"].append(amount)
                else:
                    stats["overbet_count"] += 1

        if phase in ["FLOP", "TURN", "RIVER"]:
            if action in ["raise", "bet"]:
                stats["street_aggression"][phase] += 1
            elif action == "call":
                stats["street_calls"][phase] += 1
            elif action == "fold":
                stats["street_folds"][phase] += 1

        if action == "fold":
            stats["total_folds"] += 1
            stats["passive_actions"] += 1
            if phase == "PREFLOP":
                stats["preflop_folds"] += 1

        elif action == "call":
            stats["total_calls"] += 1
            stats["passive_actions"] += 1
            if phase == "PREFLOP":
                stats["preflop_calls"] += 1

        elif action == "check":
            stats["passive_actions"] += 1

        elif action == "raise" or action == "bet":
            stats["total_raises"] += 1
            stats["total_bets"] += amount
            stats["aggressive_actions"] += 1
            if phase == "PREFLOP":
                stats["preflop_raises"] += 1
    
    def record_hand_result(self, player_id: str, won: bool, chips_delta: int):
        stats = self.player_stats[player_id]
        stats["hands_played"] += 1

        if won:
            stats["hands_won"] += 1
            stats["chips_won"] += chips_delta
        else:
            stats["chips_lost"] += abs(chips_delta)
    
    def get_opponent_profiles(self, players: List[Dict]) -> List[Dict]:
        profiles = []
        
        for player in players:
            player_id = player.get("id")
            stats = self.player_stats[player_id]
            
            exploits = self.get_exploit_adjustments(player_id)
            
            profile = {
                "id": player_id,
                "player_type": self.classify_player(stats),
                "aggression_factor": self.calculate_aggression_factor(stats),
                "vpip": self.calculate_vpip(stats),
                "pfr": self.calculate_pfr(stats),
                "fold_to_cbet": self.calculate_fold_to_cbet(stats),
                "chips": player.get("chips", 0),
                "is_short_stack": player.get("chips", 0) < 500,
                "is_big_stack": player.get("chips", 0) > 2000,
                "exploits": exploits
            }
            
            profiles.append(profile)
        
        return profiles
    
    def classify_player(self, stats: Dict) -> str:
        hands = stats["hands_played"]
        
        if hands < 5:
            return "unknown"
        
        aggression = self.calculate_aggression_factor(stats)
        vpip = self.calculate_vpip(stats)
        
        is_tight = vpip < 0.18
        is_loose = vpip > 0.40

        is_aggressive = aggression > 2.0
        is_passive = aggression < 0.8

        if is_tight and is_aggressive:
            return "TAG"
        elif is_tight and is_passive:
            return "nit"
        elif is_loose and is_aggressive:
            return "maniac"
        elif is_loose and is_passive:
            return "fish"
        elif is_tight:
            return "rock"
        elif is_loose:
            return "LAG"
        else:
            return "unknown"
    
    def calculate_aggression_factor(self, stats: Dict) -> float:
        aggressive = stats["aggressive_actions"]
        passive = max(stats["total_calls"], 1)
        
        return aggressive / passive
    
    def calculate_vpip(self, stats: Dict) -> float:
        hands = stats["hands_played"]
        if hands == 0:
            return 0.0
        
        preflop_voluntary = stats["preflop_calls"] + stats["preflop_raises"]
        
        return min(preflop_voluntary / max(hands, 1), 1.0)
    
    def calculate_pfr(self, stats: Dict) -> float:
        hands = stats["hands_played"]
        if hands == 0:
            return 0.0
        
        return stats["preflop_raises"] / max(hands, 1)
    
    def calculate_fold_to_cbet(self, stats: Dict) -> float:
        total_folds = stats["total_folds"]
        total_actions = (stats["total_folds"] + stats["total_calls"] + 
                        stats["total_raises"])
        
        if total_actions == 0:
            return 0.5
        
        return total_folds / total_actions
    
    def get_exploit_adjustments(self, opponent_id: str) -> Dict:
        stats = self.player_stats[opponent_id]
        hands = stats["hands_played"]
        
        if hands < 3:
            return {"aggression_mult": 1.0, "bluff_mult": 1.0, "call_mult": 1.0}
        
        vpip = self.calculate_vpip(stats)
        aggression = self.calculate_aggression_factor(stats)
        
        aggression_mult = 1.0
        bluff_mult = 1.0
        call_mult = 1.0
        
        if vpip > 0.60:
            aggression_mult = 1.3 + (vpip - 0.60) * 2.0
            bluff_mult = 0.3
            call_mult = 1.2 + (vpip - 0.60) * 1.5
        elif vpip < 0.25:
            aggression_mult = 0.8
            bluff_mult = 1.5 + (0.25 - vpip) * 2.0
            call_mult = 0.7
        
        if aggression > 3.0:
            call_mult *= 1.2
            bluff_mult *= 0.7
        elif aggression < 0.5:
            aggression_mult *= 1.3
            bluff_mult *= 1.4
        
        return {
            "aggression_mult": min(aggression_mult, 2.0),
            "bluff_mult": min(bluff_mult, 2.5),
            "call_mult": min(call_mult, 1.8),
            "vpip": vpip,
            "aggression": aggression
        }
    
    def get_player_tendency(self, player_id: str) -> Dict:
        stats = self.player_stats[player_id]
        
        return {
            "player_type": self.classify_player(stats),
            "aggression_factor": self.calculate_aggression_factor(stats),
            "vpip": self.calculate_vpip(stats),
            "pfr": self.calculate_pfr(stats),
            "win_rate": self.calculate_win_rate(stats),
            "hands_played": stats["hands_played"],
            "confidence": min(stats["hands_played"] / 20.0, 1.0)
        }
    
    def calculate_win_rate(self, stats: Dict) -> float:
        hands = stats["hands_played"]
        if hands == 0:
            return 0.0
        
        return stats["hands_won"] / hands
    
    def suggest_adjustment(self, opponent_profile: Dict) -> Dict:
        player_type = opponent_profile.get("player_type", "unknown")
        
        adjustments = {
            "TAG": {
                "description": "Strong player - play tight, avoid bluffs",
                "fold_more": True,
                "bluff_less": True,
                "value_bet_thin": False,
                "respect_raises": True
            },
            "rock": {
                "description": "Tight passive - steal blinds, fold to aggression",
                "fold_more": False,
                "bluff_more": True,
                "value_bet_thin": True,
                "respect_raises": True
            },
            "LAG": {
                "description": "Loose aggressive - call down lighter, trap more",
                "fold_more": False,
                "bluff_less": True,
                "value_bet_thin": True,
                "respect_raises": False
            },
            "fish": {
                "description": "Loose passive - value bet heavily, avoid bluffs",
                "fold_more": False,
                "bluff_less": True,
                "value_bet_thin": True,
                "respect_raises": False
            },
            "unknown": {
                "description": "Not enough data - play GTO",
                "fold_more": False,
                "bluff_less": False,
                "value_bet_thin": False,
                "respect_raises": True
            }
        }
        
        return adjustments.get(player_type, adjustments["unknown"])
    
    def reset_hand_tracking(self):
        self.last_aggressor = None
    
    def get_table_dynamics(self, players: List[Dict]) -> Dict:
        profiles = self.get_opponent_profiles(players)
        
        active_players = [p for p in players if not p.get("folded", False)]
        num_active = len(active_players)
        
        player_types = [p["player_type"] for p in profiles]
        
        avg_aggression = sum(p["aggression_factor"] for p in profiles) / max(len(profiles), 1)
        
        return {
            "num_active_players": num_active,
            "average_aggression": avg_aggression,
            "table_style": "aggressive" if avg_aggression > 2.0 else "passive",
            "player_types": player_types,
            "recommendation": self.get_table_recommendation(avg_aggression, num_active)
        }
    
    def get_table_recommendation(self, avg_aggression: float, num_players: int) -> str:
        if avg_aggression > 2.5:
            return "Very aggressive table - tighten up, trap with strong hands, use tricky plays"
        elif avg_aggression > 1.5:
            return "Moderately aggressive - play solid TAG strategy, exploit weak opponents"
        else:
            return "Passive table - be aggressive, steal pots, apply pressure"

    def get_player_adjustments(self, opponent_id: str) -> Dict:
        stats = self.player_stats.get(opponent_id, {})
        vpip = stats.get("hands_played", 0)
        pfr = stats.get("preflop_raises", 0)
        aggression = stats.get("aggression_factor", 1.0)
        
        adjustments = {
            "fold_equity": 0.5,
            "bet_sizing_multiplier": 1.0,
            "bluff_frequency": 0.5,
            "hand_range_tightness": 1.0
        }
        
        player_type = self.get_player_type(opponent_id)
        if player_type == "TAG":
            adjustments["fold_equity"] = 0.7
            adjustments["hand_range_tightness"] = 0.8
        elif player_type == "LAG":
            adjustments["fold_equity"] = 0.4
            adjustments["bluff_frequency"] = 0.8
        elif player_type == "Fish":
            adjustments["fold_equity"] = 0.3
    
    def detect_bluff_likelihood(self, opponent_id: str, phase: str, bet_size: int, pot: int) -> float:
        stats = self.player_stats.get(opponent_id, {})
        
        if stats["hands_played"] < 10:
            return 0.5
        
        aggression = stats.get("aggression_factor", 1.0)
        fold_to_agg = stats.get("fold_to_aggression", 0)
        street_agg = stats.get("street_aggression", {}).get(phase, 0)
        street_total = street_agg + stats.get("street_calls", {}).get(phase, 0) + stats.get("street_folds", {}).get(phase, 0)
        
        bluff_score = 0.0
        
        if aggression > 2.5:
            bluff_score += 0.3
        
        if phase == "RIVER" and bet_size > pot * 0.8:
            bluff_score += 0.25
        
        if street_total > 0 and (street_agg / street_total) > 0.6:
            bluff_score += 0.2
        
        if fold_to_agg > 5:
            bluff_score += 0.15
        
        return min(bluff_score, 0.9)
    
    def get_opponent_range(self, opponent_id: str) -> str:
        stats = self.player_stats.get(opponent_id, {})
        player_type = self.classify_player(stats)
        
        if player_type in ["TAG", "rock", "nit"]:
            return 'tight'
        elif player_type in ["LAG", "maniac"]:
            return 'aggressive'
        elif player_type == "fish":
            return 'loose'
        else:
            return 'random'
    
    def analyze_bet_sizing(self, opponent_id: str, current_bet: int, pot: int) -> Dict:
        stats = self.player_stats.get(opponent_id, {})
        
        if not stats["bet_sizes"]:
            return {"strength_signal": "unknown", "likely_bluff": 0.5}
        
        bet_ratio = current_bet / max(pot, 1)
        overbet_frequency = stats["overbet_count"] / max(len(stats["bet_sizes"]), 1)
        
        result = {"strength_signal": "medium", "likely_bluff": 0.5}
        
        if bet_ratio > 1.2 and overbet_frequency > 0.3:
            result["strength_signal"] = "polarized"
            result["likely_bluff"] = 0.6
        elif bet_ratio < 0.4 and len(stats["small_bets"]) > 5:
            result["strength_signal"] = "weak_or_draw"
            result["likely_bluff"] = 0.4
        elif bet_ratio > 0.8:
            result["strength_signal"] = "strong"
            result["likely_bluff"] = 0.3
        
        return result
    
    def get_showdown_tendency(self, opponent_id: str) -> Dict:
        stats = self.player_stats.get(opponent_id, {})
        showdowns = stats.get("showdown_strength", [])
        
        if len(showdowns) < 5:
            return {"avg_strength": 0.5, "tendency": "unknown"}
        
        avg_strength = sum(showdowns) / len(showdowns)
        
        if avg_strength > 0.7:
            tendency = "tight_showdown"
        elif avg_strength < 0.4:
            tendency = "loose_showdown"
        else:
            tendency = "balanced"
        
        return {"avg_strength": avg_strength, "tendency": tendency, "sample_size": len(showdowns)}

