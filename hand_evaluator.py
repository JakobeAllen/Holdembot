from typing import List, Tuple, Dict
from collections import Counter
import itertools
import random

class HandEvaluator:
    # Poker hand evaluator
    
    # Hand rankings (higher is better)
    HAND_RANKS = {
        "royal_flush": 10,
        "straight_flush": 9,
        "four_of_kind": 8,
        "full_house": 7,
        "flush": 6,
        "straight": 5,
        "three_of_kind": 4,
        "two_pair": 3,
        "pair": 2,
        "high_card": 1
    }
    
    # Card values
    CARD_VALUES = {
        '2': 2, '3': 3, '4': 4, '5': 5, '6': 6, '7': 7, '8': 8, '9': 9,
        'T': 10, 'J': 11, 'Q': 12, 'K': 13, 'A': 14
    }
    
    # Preflop hand strength chart (Chen formula adapted)
    PREFLOP_STRENGTH = {
        'AA': 1.00, 'KK': 0.98, 'QQ': 0.96, 'JJ': 0.94, 'TT': 0.92,
        'AKs': 0.91, 'AQs': 0.89, 'AJs': 0.87, 'AKo': 0.86, 'ATs': 0.85,
        '99': 0.84, 'AQo': 0.83, 'KQs': 0.82, 'AJo': 0.81, '88': 0.80,
    }
    
    # Position-based opening ranges (GTO approximation for 3-player games)
    # Early Position (First to act) - Top 15% hands
    EARLY_POSITION_RANGE = {
        'AA', 'KK', 'QQ', 'JJ', 'TT', '99',  # Premium/Strong pairs
        'AKs', 'AKo', 'AQs', 'AQo', 'AJs',    # Strong aces
        'KQs'                                  # Strong broadway suited
    }
    
    # Middle Position (Second to act) - Top 25% hands
    MIDDLE_POSITION_RANGE = EARLY_POSITION_RANGE | {
        '88', '77',                           # Medium pairs
        'AJo', 'ATs', 'A9s',                  # Medium aces
        'KJs', 'KQo', 'KTs',                  # Strong kings
        'QJs', 'QTs',                         # Strong queens
        'JTs'                                  # Strong jack
    }
    
    # Late Position (Button/Last to act) - Top 40% hands
    LATE_POSITION_RANGE = MIDDLE_POSITION_RANGE | {
        '66', '55', '44', '33', '22',         # Small pairs (set mining)
        'A8s', 'A7s', 'A6s', 'A5s', 'A4s', 'A3s', 'A2s',  # Suited aces
        'ATo', 'A9o',                         # Weak aces offsuit
        'K9s', 'Q9s', 'J9s', 'T9s',          # Medium suited connectors
        'QJo', 'JTo',                         # Medium broadway offsuit
        '98s', '87s', '76s', '65s'           # Suited connectors
    }
    
    # Blind defense ranges (when facing a raise)
    SMALL_BLIND_DEFENSE = MIDDLE_POSITION_RANGE  # Defend ~25%
    BIG_BLIND_DEFENSE = LATE_POSITION_RANGE | {  # Defend wider ~45%
        'A8o', 'A7o', 'A6o', 'A5o',           # Any ace
        'K8s', 'Q8s', 'J8s', 'T8s',          # Suited connectors
        'KJo', 'K9o', 'Q9o',                  # Face cards
        '97s', '86s', '75s', '54s'           # More connectors
    }
    
    def __init__(self):
        pass
    
    def evaluate_hand(self, hole_cards: List, board: List) -> Dict:
        """
        Evaluate a hand given hole cards and board cards.
        Used by test server for showdown evaluation.
        Returns hand strength and type for comparison.
        """
        # Normalize card format if needed (tuples to strings)
        normalized_hole = []
        for card in hole_cards:
            if isinstance(card, tuple):
                normalized_hole.append(f"{card[0]}{card[1]}")
            else:
                normalized_hole.append(card)
        
        normalized_board = []
        for card in board:
            if isinstance(card, tuple):
                normalized_board.append(f"{card[0]}{card[1]}")
            else:
                normalized_board.append(card)
        
        # Evaluate the full 7-card hand
        if len(normalized_board) == 5:
            return self.evaluate_postflop(normalized_hole, normalized_board, "RIVER", 2)
        elif len(normalized_board) == 4:
            return self.evaluate_postflop(normalized_hole, normalized_board, "TURN", 2)
        elif len(normalized_board) == 3:
            return self.evaluate_postflop(normalized_hole, normalized_board, "FLOP", 2)
        else:
            return self.evaluate_preflop(normalized_hole)
    
    def evaluate_hand_strength(self, hole_cards: List[str], community_cards: List[str], phase: str, num_opponents: int = 2) -> Dict:
        # Get hand strength with Monte Carlo simulation for postflop
        
        if phase == "PREFLOP":
            return self.evaluate_preflop(hole_cards)
        else:
            return self.evaluate_postflop(hole_cards, community_cards, phase, num_opponents)
    
    def get_hand_notation(self, hole_cards: List[str]) -> str:
        """Get standard poker hand notation (e.g., 'AKs', 'QJo', '99')"""
        if len(hole_cards) != 2:
            return "unknown"
        
        card1, card2 = hole_cards
        rank1, suit1 = self.parse_card(card1)
        rank2, suit2 = self.parse_card(card2)
        
        val1 = self.CARD_VALUES[rank1]
        val2 = self.CARD_VALUES[rank2]
        
        # Higher card first
        if val1 < val2:
            rank1, rank2 = rank2, rank1
        
        # Determine suited/offsuit
        suited = 's' if suit1 == suit2 else 'o'
        
        # Check for pair
        if rank1 == rank2:
            return f"{rank1}{rank2}"
        else:
            return f"{rank1}{rank2}{suited}"
    
    def is_playable_hand(self, hole_cards: List[str], position: int, num_players: int = 3, facing_raise: bool = False) -> bool:
        """
        Determine if hand is playable from given position.
        
        Args:
            hole_cards: Player's hole cards
            position: 0=early (first to act), 1=middle, 2=late (button)
            num_players: Total players (default 3)
            facing_raise: True if facing a raise, False if first in
        
        Returns:
            True if hand is in opening/calling range for position
        """
        hand_notation = self.get_hand_notation(hole_cards)
        
        if hand_notation == "unknown":
            return False
        
        # Determine position range
        if position == 0:  # Early position (first to act)
            if facing_raise:
                # Tighter range when facing raise (top 10%)
                playable_range = {h for h in self.EARLY_POSITION_RANGE 
                                 if h in ['AA', 'KK', 'QQ', 'JJ', 'AKs', 'AKo', 'AQs']}
            else:
                playable_range = self.EARLY_POSITION_RANGE
                
        elif position == 1:  # Middle position
            if facing_raise:
                # Defend with top 20%
                playable_range = self.EARLY_POSITION_RANGE | {'88', '77', 'AJo', 'ATs', 'KQs'}
            else:
                playable_range = self.MIDDLE_POSITION_RANGE
                
        else:  # Late position (button)
            if facing_raise:
                # Defend with top 30%
                playable_range = self.MIDDLE_POSITION_RANGE | {'66', '55', 'A9s', 'KJs', 'QJs'}
            else:
                playable_range = self.LATE_POSITION_RANGE
        
        return hand_notation in playable_range
    
    def get_position_multiplier(self, position: int, num_players: int = 3) -> float:
        """
        Get strength multiplier based on position.
        Late position = more valuable, early position = less valuable
        
        Args:
            position: 0=early, 1=middle, 2=late
            num_players: Total players
        
        Returns:
            Multiplier for hand strength (0.85 to 1.15)
        """
        if num_players == 3:
            multipliers = {
                0: 0.85,  # Early position (first to act) - weakest
                1: 1.00,  # Middle position - neutral
                2: 1.15   # Late position (button) - strongest
            }
            return multipliers.get(position, 1.0)
        else:
            # For other player counts, interpolate
            position_ratio = position / max(num_players - 1, 1)
            return 0.85 + (0.30 * position_ratio)
    
    def evaluate_preflop(self, hole_cards: List[str]) -> Dict:
        # Preflop strength
        if len(hole_cards) != 2:
            return {"strength": 0.0, "hand_type": "unknown", "confidence": 0.0}
        
        card1, card2 = hole_cards
        rank1, suit1 = self.parse_card(card1)
        rank2, suit2 = self.parse_card(card2)
        
        # Normalize to standard notation
        val1 = self.CARD_VALUES[rank1]
        val2 = self.CARD_VALUES[rank2]
        
        # Higher card first
        if val1 < val2:
            rank1, rank2 = rank2, rank1
        
        # Determine suited/offsuit
        suited = 's' if suit1 == suit2 else 'o'
        
        # Check for pair
        if rank1 == rank2:
            hand_notation = f"{rank1}{rank2}"
        else:
            hand_notation = f"{rank1}{rank2}{suited}"
        
        # Look up preflop strength
        base_strength = self.PREFLOP_STRENGTH.get(hand_notation, self.calculate_preflop_strength(val1, val2, suited == 's'))
        
        # Classify hand type
        if val1 == val2:
            if val1 >= 13:
                hand_type = "premium_pair"
            elif val1 >= 10:
                hand_type = "strong_pair"
            else:
                hand_type = "pocket_pair"
        elif suited == 's' and val1 == 14:
            hand_type = "suited_ace"
        elif val1 >= 12 and val2 >= 10:
            hand_type = "broadway"
        elif suited == 's' and abs(val1 - val2) <= 4:
            hand_type = "suited_connector"
        else:
            hand_type = "weak"
        
        return {
            "strength": base_strength,
            "hand_type": hand_type,
            "confidence": 0.85,
            "notation": hand_notation
        }
    
    def calculate_preflop_strength(self, val1: int, val2: int, suited: bool) -> float:
        """Calculate preflop strength using modified Chen formula"""
        high_card = max(val1, val2)
        low_card = min(val1, val2)
        
        # Base score from high card
        if high_card == 14:  # Ace
            score = 10
        elif high_card == 13:  # King
            score = 8
        elif high_card == 12:  # Queen
            score = 7
        elif high_card == 11:  # Jack
            score = 6
        else:
            score = max(high_card - 9, 0)
        
        # Pair bonus
        if val1 == val2:
            score = max(score * 2, 10)
        
        # Suited bonus
        if suited:
            score += 2
        
        # Gap penalty
        gap = high_card - low_card - 1
        if gap == 1:
            score -= 1
        elif gap == 2:
            score -= 2
        elif gap == 3:
            score -= 4
        elif gap >= 4:
            score -= 5
        
        # Straight bonus
        if gap == 0:  # Connector
            score += 1
        
        # Normalize to 0-1 range
        return min(max(score / 20.0, 0.0), 1.0)
    
    def evaluate_postflop(self, hole_cards: List[str], community_cards: List[str], phase: str, num_opponents: int = 2) -> Dict:
        """Evaluate hand strength after the flop with Monte Carlo simulation"""
        all_cards = hole_cards + community_cards
        
        if len(all_cards) < 5:
            # Can't make a full hand yet
            return {"strength": 0.3, "hand_type": "incomplete", "confidence": 0.5}
        
        # Convert to tuples for Monte Carlo
        hole_tuples = [self.parse_card(c) for c in hole_cards]
        community_tuples = [self.parse_card(c) for c in community_cards]
        
        # Use Monte Carlo simulation for more accurate equity
        mc_equity = self.monte_carlo_equity(hole_tuples, community_tuples, num_opponents, simulations=500)
        
        # Find best 5-card combination
        best_hand = self.find_best_hand(all_cards)
        
        # Calculate hand strength based on made hand
        base_strength = self.get_hand_base_strength(best_hand)
        
        # Calculate draw potential
        draw_strength = self.calculate_draw_potential(hole_cards, community_cards, phase)
        
        # Combine Monte Carlo equity with hand evaluation
        total_strength = (mc_equity * 0.6) + (base_strength * 0.3) + (draw_strength * 0.1)
        
        return {
            "strength": min(total_strength, 1.0),
            "hand_type": best_hand["type"],
            "hand_rank": best_hand["rank"],
            "draw_potential": draw_strength,
            "monte_carlo_equity": mc_equity,
            "confidence": 0.9
        }
    
    def find_best_hand(self, cards: List[str]) -> Dict:
        """Find the best 5-card poker hand from available cards"""
        if len(cards) < 5:
            return {"type": "incomplete", "rank": 0, "high_cards": []}
        
        # Check all 5-card combinations
        best_hand = {"type": "high_card", "rank": 1, "high_cards": []}
        best_value = 0
        
        for combo in itertools.combinations(cards, 5):
            hand = self.classify_hand(list(combo))
            hand_value = self.HAND_RANKS.get(hand["type"], 0)
            
            if hand_value > best_value:
                best_value = hand_value
                best_hand = hand
        
        return best_hand
    
    def classify_hand(self, cards: List[str]) -> Dict:
        """Classify a 5-card hand"""
        if len(cards) != 5:
            return {"type": "incomplete", "rank": 0}
        
        parsed = [self.parse_card(c) for c in cards]
        ranks = [self.CARD_VALUES[r] for r, s in parsed]
        suits = [s for r, s in parsed]
        
        rank_counts = Counter(ranks)
        suit_counts = Counter(suits)
        
        is_flush = max(suit_counts.values()) == 5
        is_straight = self.is_straight(ranks)
        
        # Royal Flush
        if is_flush and is_straight and max(ranks) == 14 and min(ranks) == 10:
            return {"type": "royal_flush", "rank": 10, "high_cards": sorted(ranks, reverse=True)}
        
        # Straight Flush
        if is_flush and is_straight:
            return {"type": "straight_flush", "rank": 9, "high_cards": sorted(ranks, reverse=True)}
        
        # Four of a Kind
        if 4 in rank_counts.values():
            return {"type": "four_of_kind", "rank": 8, "high_cards": sorted(ranks, reverse=True)}
        
        # Full House
        if 3 in rank_counts.values() and 2 in rank_counts.values():
            return {"type": "full_house", "rank": 7, "high_cards": sorted(ranks, reverse=True)}
        
        # Flush
        if is_flush:
            return {"type": "flush", "rank": 6, "high_cards": sorted(ranks, reverse=True)}
        
        # Straight
        if is_straight:
            return {"type": "straight", "rank": 5, "high_cards": sorted(ranks, reverse=True)}
        
        # Three of a Kind
        if 3 in rank_counts.values():
            return {"type": "three_of_kind", "rank": 4, "high_cards": sorted(ranks, reverse=True)}
        
        # Two Pair
        if list(rank_counts.values()).count(2) == 2:
            return {"type": "two_pair", "rank": 3, "high_cards": sorted(ranks, reverse=True)}
        
        # Pair
        if 2 in rank_counts.values():
            return {"type": "pair", "rank": 2, "high_cards": sorted(ranks, reverse=True)}
        
        # High Card
        return {"type": "high_card", "rank": 1, "high_cards": sorted(ranks, reverse=True)}
    
    def is_straight(self, ranks: List[int]) -> bool:
        """Check if ranks form a straight"""
        sorted_ranks = sorted(set(ranks))
        
        if len(sorted_ranks) != 5:
            return False
        
        # Normal straight
        if sorted_ranks[-1] - sorted_ranks[0] == 4:
            return True
        
        # Ace-low straight (A-2-3-4-5)
        if sorted_ranks == [2, 3, 4, 5, 14]:
            return True
        
        return False
    
    def calculate_draw_potential(self, hole_cards: List[str], community_cards: List[str], phase: str) -> float:
        """Calculate potential for improving hand on future streets"""
        if phase == "RIVER":
            return 0.0  # No more cards coming
        
        all_cards = hole_cards + community_cards
        parsed = [self.parse_card(c) for c in all_cards]
        ranks = [self.CARD_VALUES[r] for r, s in parsed]
        suits = [s for r, s in parsed]
        
        suit_counts = Counter(suits)
        rank_counts = Counter(ranks)
        
        draw_score = 0.0
        
        # Flush draw
        if max(suit_counts.values()) == 4:
            # 9 outs for flush
            outs = 9
            if phase == "FLOP":
                draw_score += 0.35  # ~35% to hit by river
            else:  # TURN
                draw_score += 0.20  # ~20% to hit on river
        
        # Straight draw
        if self.has_straight_draw(ranks):
            # Open-ended = 8 outs, gutshot = 4 outs
            is_open_ended = self.is_open_ended_straight_draw(ranks)
            if is_open_ended:
                if phase == "FLOP":
                    draw_score += 0.32
                else:
                    draw_score += 0.17
            else:
                if phase == "FLOP":
                    draw_score += 0.17
                else:
                    draw_score += 0.09
        
        # Overcards
        hole_ranks = [self.CARD_VALUES[self.parse_card(c)[0]] for c in hole_cards]
        community_ranks = [self.CARD_VALUES[self.parse_card(c)[0]] for c in community_cards]
        overcards = sum(1 for hr in hole_ranks if hr > max(community_ranks))
        
        if overcards > 0:
            draw_score += overcards * 0.1
        
        return min(draw_score, 1.0)
    
    def has_straight_draw(self, ranks: List[int]) -> bool:
        """Check if there's a straight draw"""
        unique_ranks = sorted(set(ranks))
        
        # Check for 4 in a row
        for i in range(len(unique_ranks) - 3):
            if unique_ranks[i+3] - unique_ranks[i] == 3:
                return True
        
        # Check for gaps that could be filled
        if len(unique_ranks) >= 4:
            for combo in itertools.combinations(unique_ranks, 4):
                sorted_combo = sorted(combo)
                if sorted_combo[-1] - sorted_combo[0] <= 4:
                    return True
        
        return False
    
    def is_open_ended_straight_draw(self, ranks: List[int]) -> bool:
        """Check if it's an open-ended straight draw"""
        unique_ranks = sorted(set(ranks))
        
        # Look for 4 consecutive cards
        for i in range(len(unique_ranks) - 3):
            if unique_ranks[i+3] - unique_ranks[i] == 3:
                return True
        
        return False
    
    def get_hand_base_strength(self, hand: Dict) -> float:
        """Convert hand rank to strength value"""
        hand_rank = hand.get("rank", 1)
        
        # Map rank to strength (0.0 to 1.0)
        strength_map = {
            10: 1.00,  # Royal Flush
            9: 0.95,   # Straight Flush
            8: 0.90,   # Four of a Kind
            7: 0.85,   # Full House
            6: 0.75,   # Flush
            5: 0.65,   # Straight
            4: 0.55,   # Three of a Kind
            3: 0.45,   # Two Pair
            2: 0.35,   # Pair
            1: 0.20,   # High Card
        }
        
        return strength_map.get(hand_rank, 0.2)
    
    def parse_card(self, card: str) -> Tuple[str, str]:
        """Parse card string into rank and suit (e.g., 'As' -> ('A', 's'))"""
        if len(card) >= 2:
            return card[0], card[1]
        return 'X', 'x'  # Invalid card

    def monte_carlo_equity(self, hole_cards: List[Tuple], community_cards: List[Tuple], num_opponents: int = 2, simulations: int = 1000) -> float:
        """Calculate win probability using Monte Carlo simulation"""
        if not hole_cards or len(hole_cards) != 2:
            return 0.0
        
        all_cards = {(r, s) for r in '23456789TJQKA' for s in 'hdcs'}
        used_cards = set(hole_cards) | set(community_cards)
        remaining_cards = list(all_cards - used_cards)
        
        wins = 0
        for _ in range(simulations):
            # Deal random cards for remaining streets
            cards_needed = (5 - len(community_cards))
            if cards_needed > 0:
                sample = random.sample(remaining_cards, min(cards_needed, len(remaining_cards)))
                final_board = list(community_cards) + sample
            else:
                final_board = community_cards
            
            # Deal opponent hands
            my_hand = list(hole_cards) + final_board
            my_rank = self.best_five_card_hand(my_hand)
            
            # Check against opponents
            opponent_cards = random.sample(remaining_cards, min(2 * num_opponents, len(remaining_cards)))
            opponent_win = False
            
            for i in range(num_opponents):
                if i * 2 + 1 < len(opponent_cards):
                    opp_hand = [opponent_cards[i*2], opponent_cards[i*2+1]] + final_board
                    opp_rank = self.best_five_card_hand(opp_hand)
                    if opp_rank > my_rank:
                        opponent_win = True
                        break
            
            if not opponent_win:
                wins += 1
        
        return wins / simulations if simulations > 0 else 0.0

    def best_five_card_hand(self, seven_cards: List[Tuple]) -> Tuple:
        """Find the best 5-card hand from 7 cards"""
        best_rank = (0, 0, 0, 0, 0)
        for five_cards in itertools.combinations(seven_cards, 5):
            rank = self.evaluate_five_card_hand(list(five_cards))
            if rank > best_rank:
                best_rank = rank
        return best_rank

    def evaluate_five_card_hand(self, cards: List[Tuple]) -> Tuple:
        """Return hand ranking tuple for comparison"""
        ranks = [self.CARD_VALUES.get(c[0], 0) for c in cards]
        suits = [c[1] for c in cards]
        
        # Check for flush
        is_flush = len(set(suits)) == 1
        
        # Check for straight
        sorted_ranks = sorted(ranks, reverse=True)
        is_straight = (sorted_ranks[0] - sorted_ranks[4] == 4 and len(set(ranks)) == 5) or sorted_ranks == [14, 5, 4, 3, 2]
        
        # Count ranks
        rank_counts = Counter(ranks)
        counts = sorted(rank_counts.values(), reverse=True)
        
        # Determine hand type
        if is_straight and is_flush:
            return (9, sorted_ranks[0])  # Straight flush
        elif counts == [4, 1]:
            return (8, rank_counts.most_common(1)[0][0])  # Four of a kind
        elif counts == [3, 2]:
            return (7, rank_counts.most_common(1)[0][0])  # Full house
        elif is_flush:
            return (6, tuple(sorted_ranks))  # Flush
        elif is_straight:
            return (5, sorted_ranks[0])  # Straight
        elif counts == [3, 1, 1]:
            return (4, rank_counts.most_common(1)[0][0])  # Three of a kind
        elif counts == [2, 2, 1]:
            pairs = sorted([r for r, c in rank_counts.items() if c == 2], reverse=True)
            return (3, tuple(pairs))  # Two pair
        elif counts == [2, 1, 1, 1]:
            return (2, rank_counts.most_common(1)[0][0])  # Pair
        else:
            return (1, tuple(sorted_ranks))  # High card
