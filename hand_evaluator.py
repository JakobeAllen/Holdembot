from typing import List, Tuple, Dict
from collections import Counter
import itertools
import random

class HandEvaluator:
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
    
    CARD_VALUES = {
        '2': 2, '3': 3, '4': 4, '5': 5, '6': 6, '7': 7, '8': 8, '9': 9,
        'T': 10, 'J': 11, 'Q': 12, 'K': 13, 'A': 14
    }
    
    PREFLOP_STRENGTH = {
        'AA': 1.00, 'KK': 0.98, 'QQ': 0.96, 'JJ': 0.94, 'TT': 0.92,
        'AKs': 0.91, 'AQs': 0.89, 'AJs': 0.87, 'AKo': 0.86, 'ATs': 0.85,
        '99': 0.84, 'AQo': 0.83, 'KQs': 0.82, 'AJo': 0.81, '88': 0.80,
    }
    
    EARLY_POSITION_RANGE = {
        'AA', 'KK', 'QQ', 'JJ', 'TT', '99', '88', '77', '66', '55', '44', '33', '22',
        'AKs', 'AKo', 'AQs', 'AQo', 'AJs', 'AJo', 'ATs', 'ATo', 'A9s', 'A9o', 'A8s', 'A7s', 'A6s', 'A5s', 'A4s', 'A3s', 'A2s',
        'KQs', 'KQo', 'KJs', 'KJo', 'KTs', 'KTo', 'K9s', 'K9o',
        'QJs', 'QJo', 'QTs', 'QTo', 'Q9s',
        'JTs', 'JTo', 'J9s', 'J9o',
        'T9s', 'T9o', '98s', '87s', '76s', '65s'
    }
    
    MIDDLE_POSITION_RANGE = EARLY_POSITION_RANGE | {
        'A8o', 'A7o', 'A6o', 'A5o',
        'K8s', 'K7s', 'K8o',
        'Q8s', 'Q9o', 'Q8o',
        'J8s', 'J8o', 'J7s',
        'T8s', 'T8o', '97s', '86s', '75s', '64s', '54s', '43s'
    }
    
    LATE_POSITION_RANGE = MIDDLE_POSITION_RANGE | {
        'A4o', 'A3o', 'A2o',
        'K6s', 'K5s', 'K7o', 'K6o',
        'Q7s', 'Q7o', 'Q6s',
        'J7o', 'J6s',
        'T7s', '96s', '85s', '74s', '63s', '53s', '42s'
    }
    
    SMALL_BLIND_DEFENSE = MIDDLE_POSITION_RANGE
    BIG_BLIND_DEFENSE = LATE_POSITION_RANGE | {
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
        if phase == "PREFLOP":
            return self.evaluate_preflop(hole_cards)
        else:
            return self.evaluate_postflop(hole_cards, community_cards, phase, num_opponents)
    
    def get_hand_notation(self, hole_cards: List[str]) -> str:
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
        
        # Determine position range - MUCH looser when facing raises in tournaments
        if position == 0:
            if facing_raise:
                # Early position facing raise: Play wide range for aggression
                playable_range = {h for h in self.EARLY_POSITION_RANGE 
                                 if h in ['AA', 'KK', 'QQ', 'JJ', 'TT', '99', '88', '77', '66', '55',
                                          'AKs', 'AKo', 'AQs', 'AQo', 'AJs', 'AJo', 'ATs', 'A9s', 'A9o', 'A8s', 'A7s', 'A6s', 'A5s', 'A4s',
                                          'KQs', 'KQo', 'KJs', 'KJo', 'KTs', 'K9s', 'K9o',
                                          'QJs', 'QJo', 'QTs', 'Q9s', 'JTs', 'J9o', 'T9o']}
            else:
                playable_range = self.EARLY_POSITION_RANGE
                
        elif position == 1:
            if facing_raise:
                playable_range = self.EARLY_POSITION_RANGE | {'88', '77', '66', '55', '44', 'AJo', 'ATs', 'A9s', 'A9o', 'A8s', 'A7s', 'A6s', 'A5s',
                                                               'KJs', 'KJo', 'KTs', 'K9s', 'K8o', 'QJs', 'QTs', 'Q9s', 'JTs', 'J9s', 'J8o', 'T9s', '98s', '87s', '76s', '65s'}
            else:
                playable_range = self.MIDDLE_POSITION_RANGE
                
        else:
            if facing_raise:
                playable_range = self.MIDDLE_POSITION_RANGE | {'66', '55', '44', '33', '22', 'A9o', 'A8o', 'A7o', 'A6o', 'A5o', 'A9s', 'A8s', 'A7s', 'A6s', 'A5s', 'A4s', 'A3s', 'A2s',
                                                                'KJo', 'KTo', 'K9o', 'KTs', 'K9s', 'K8s', 'QTo', 'Q9o', 'QTs', 'Q9s', 'Q8s', 'JTs', 'J9s', 'J8s', 'T9s', 'T8s', '98s', '87s', '76s', '65s', '54s'}
            else:
                playable_range = self.LATE_POSITION_RANGE
        
        return hand_notation in playable_range
    
    def get_position_multiplier(self, position: int, num_players: int = 3) -> float:
        if num_players == 3:
            multipliers = {
                0: 0.82,
                1: 1.00,
                2: 1.22
            }
            return multipliers.get(position, 1.0)
        else:
            position_ratio = position / max(num_players - 1, 1)
            return 0.82 + (0.40 * position_ratio)
    
    def evaluate_preflop(self, hole_cards: List[str]) -> Dict:
        if len(hole_cards) != 2:
            return {"strength": 0.0, "hand_type": "unknown", "confidence": 0.0}
        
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
            hand_notation = f"{rank1}{rank2}"
        else:
            hand_notation = f"{rank1}{rank2}{suited}"
        
        base_strength = self.PREFLOP_STRENGTH.get(hand_notation, self.calculate_preflop_strength(val1, val2, suited == 's'))
        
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
        high_card = max(val1, val2)
        low_card = min(val1, val2)
        
        if high_card == 14:
            score = 10
        elif high_card == 13:
            score = 8
        elif high_card == 12:
            score = 7
        elif high_card == 11:
            score = 6
        else:
            score = max(high_card - 9, 0)
        
        if val1 == val2:
            score = max(score * 2, 10)
        
        if suited:
            score += 2
        
        gap = high_card - low_card - 1
        if gap == 1:
            score -= 1
        elif gap == 2:
            score -= 2
        elif gap == 3:
            score -= 4
        elif gap >= 4:
            score -= 5
        
        if gap == 0:
            score += 1
        
        return min(max(score / 20.0, 0.0), 1.0)
    
    def evaluate_postflop(self, hole_cards: List[str], community_cards: List[str], phase: str, num_opponents: int = 2) -> Dict:
        all_cards = hole_cards + community_cards
        
        if len(all_cards) < 5:
            return {"strength": 0.3, "hand_type": "incomplete", "confidence": 0.5}
        
        hole_tuples = [self.parse_card(c) for c in hole_cards]
        community_tuples = [self.parse_card(c) for c in community_cards]
        
        mc_equity = self.monte_carlo_equity(hole_tuples, community_tuples, num_opponents, simulations=500)
        
        best_hand = self.find_best_hand(all_cards)
        
        base_strength = self.get_hand_base_strength(best_hand)
        
        draw_strength = self.calculate_draw_potential(hole_cards, community_cards, phase)
        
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
        if len(cards) < 5:
            return {"type": "incomplete", "rank": 0, "high_cards": []}
        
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
        if len(cards) != 5:
            return {"type": "incomplete", "rank": 0}
        
        parsed = [self.parse_card(c) for c in cards]
        ranks = [self.CARD_VALUES[r] for r, s in parsed]
        suits = [s for r, s in parsed]
        
        rank_counts = Counter(ranks)
        suit_counts = Counter(suits)
        
        is_flush = max(suit_counts.values()) == 5
        is_straight = self.is_straight(ranks)
        
        if is_flush and is_straight and max(ranks) == 14 and min(ranks) == 10:
            return {"type": "royal_flush", "rank": 10, "high_cards": sorted(ranks, reverse=True)}
        
        if is_flush and is_straight:
            return {"type": "straight_flush", "rank": 9, "high_cards": sorted(ranks, reverse=True)}
        
        if 4 in rank_counts.values():
            return {"type": "four_of_kind", "rank": 8, "high_cards": sorted(ranks, reverse=True)}
        
        if 3 in rank_counts.values() and 2 in rank_counts.values():
            return {"type": "full_house", "rank": 7, "high_cards": sorted(ranks, reverse=True)}
        
        if is_flush:
            return {"type": "flush", "rank": 6, "high_cards": sorted(ranks, reverse=True)}
        
        if is_straight:
            return {"type": "straight", "rank": 5, "high_cards": sorted(ranks, reverse=True)}
        
        if 3 in rank_counts.values():
            return {"type": "three_of_kind", "rank": 4, "high_cards": sorted(ranks, reverse=True)}
        
        if list(rank_counts.values()).count(2) == 2:
            return {"type": "two_pair", "rank": 3, "high_cards": sorted(ranks, reverse=True)}
        
        if 2 in rank_counts.values():
            return {"type": "pair", "rank": 2, "high_cards": sorted(ranks, reverse=True)}
        
        return {"type": "high_card", "rank": 1, "high_cards": sorted(ranks, reverse=True)}
    
    def is_straight(self, ranks: List[int]) -> bool:
        sorted_ranks = sorted(set(ranks))
        
        if len(sorted_ranks) != 5:
            return False
        
        if sorted_ranks[-1] - sorted_ranks[0] == 4:
            return True
        
        if sorted_ranks == [2, 3, 4, 5, 14]:
            return True
        
        return False
    
    def calculate_draw_potential(self, hole_cards: List[str], community_cards: List[str], phase: str) -> float:
        if phase == "RIVER":
            return 0.0
        
        all_cards = hole_cards + community_cards
        parsed = [self.parse_card(c) for c in all_cards]
        ranks = [self.CARD_VALUES[r] for r, s in parsed]
        suits = [s for r, s in parsed]
        
        suit_counts = Counter(suits)
        rank_counts = Counter(ranks)
        
        draw_score = 0.0
        
        if max(suit_counts.values()) == 4:
            outs = 9
            if phase == "FLOP":
                draw_score += 0.35
            else:
                draw_score += 0.20
        
        # Straight draw
        if self.has_straight_draw(ranks):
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
        
        hole_ranks = [self.CARD_VALUES[self.parse_card(c)[0]] for c in hole_cards]
        community_ranks = [self.CARD_VALUES[self.parse_card(c)[0]] for c in community_cards]
        overcards = sum(1 for hr in hole_ranks if hr > max(community_ranks))
        
        if overcards > 0:
            draw_score += overcards * 0.1
        
        return min(draw_score, 1.0)
    
    def has_straight_draw(self, ranks: List[int]) -> bool:
        unique_ranks = sorted(set(ranks))
        
        for i in range(len(unique_ranks) - 3):
            if unique_ranks[i+3] - unique_ranks[i] == 3:
                return True
        
        if len(unique_ranks) >= 4:
            for combo in itertools.combinations(unique_ranks, 4):
                sorted_combo = sorted(combo)
                if sorted_combo[-1] - sorted_combo[0] <= 4:
                    return True
        
        return False
    
    def is_open_ended_straight_draw(self, ranks: List[int]) -> bool:
        unique_ranks = sorted(set(ranks))
        
        for i in range(len(unique_ranks) - 3):
            if unique_ranks[i+3] - unique_ranks[i] == 3:
                return True
        
        return False
    
    def get_hand_base_strength(self, hand: Dict) -> float:
        hand_rank = hand.get("rank", 1)
        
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
        if len(card) >= 2:
            return card[0], card[1]
        return 'X', 'x'
    
    def _sample_from_range(self, range_hands: List[str], available_cards: List[Tuple], used_cards: set) -> List[Tuple]:
        attempts = 0
        while attempts < 50:
            hand_notation = random.choice(range_hands)
            
            if len(hand_notation) == 2:
                rank = hand_notation[0]
                cards = [(rank, s) for s in 'hdcs' if (rank, s) not in used_cards]
                if len(cards) >= 2:
                    return random.sample(cards, 2)
            else:
                rank1, rank2 = hand_notation[0], hand_notation[1]
                suited = hand_notation[2] if len(hand_notation) == 3 else None
                
                if suited == 's':
                    for suit in 'hdcs':
                        if (rank1, suit) not in used_cards and (rank2, suit) not in used_cards:
                            return [(rank1, suit), (rank2, suit)]
                elif suited == 'o':
                    suits1 = [s for s in 'hdcs' if (rank1, s) not in used_cards]
                    suits2 = [s for s in 'hdcs' if (rank2, s) not in used_cards]
                    if suits1 and suits2:
                        s1 = random.choice(suits1)
                        s2 = random.choice([s for s in suits2 if s != s1])
                        if s2:
                            return [(rank1, s1), (rank2, s2)]
            attempts += 1
        
        if len(available_cards) >= 2:
            return random.sample(available_cards, 2)
        return None

    def monte_carlo_equity(self, hole_cards: List[Tuple], community_cards: List[Tuple], num_opponents: int = 2, simulations: int = 1000, opponent_range: str = 'random') -> float:
        if not hole_cards or len(hole_cards) != 2:
            return 0.0
        
        all_cards = {(r, s) for r in '23456789TJQKA' for s in 'hdcs'}
        used_cards = set(hole_cards) | set(community_cards)
        remaining_cards = list(all_cards - used_cards)
        
        # Build weighted opponent hand range
        if opponent_range == 'tight':
            range_hands = ['AA', 'KK', 'QQ', 'JJ', 'TT', '99', 'AKs', 'AKo', 'AQs', 'AQo']
        elif opponent_range == 'loose':
            range_hands = list(self.LATE_POSITION_RANGE)
        elif opponent_range == 'aggressive':
            range_hands = list(self.MIDDLE_POSITION_RANGE)
        else:
            range_hands = None
        
        wins = 0
        for _ in range(simulations):
            cards_needed = (5 - len(community_cards))
            if cards_needed > 0:
                sample = random.sample(remaining_cards, min(cards_needed, len(remaining_cards)))
                final_board = list(community_cards) + sample
            else:
                final_board = community_cards
            
            my_hand = list(hole_cards) + final_board
            my_rank = self.best_five_card_hand(my_hand)
            
            opponent_win = False
            for i in range(num_opponents):
                if range_hands:
                    opp_hole = self._sample_from_range(range_hands, remaining_cards, used_cards)
                else:
                    if len(remaining_cards) >= 2:
                        opp_hole = random.sample(remaining_cards, 2)
                    else:
                        continue
                
                if opp_hole:
                    opp_hand = opp_hole + final_board
                    opp_rank = self.best_five_card_hand(opp_hand)
                    if opp_rank > my_rank:
                        opponent_win = True
                        break
            
            if not opponent_win:
                wins += 1
        
        return wins / simulations if simulations > 0 else 0.0

    def best_five_card_hand(self, seven_cards: List[Tuple]) -> Tuple:
        best_rank = (0, 0, 0, 0, 0)
        for five_cards in itertools.combinations(seven_cards, 5):
            rank = self.evaluate_five_card_hand(list(five_cards))
            if rank > best_rank:
                best_rank = rank
        return best_rank

    def evaluate_five_card_hand(self, cards: List[Tuple]) -> Tuple:
        ranks = [self.CARD_VALUES.get(c[0], 0) for c in cards]
        suits = [c[1] for c in cards]
        
        is_flush = len(set(suits)) == 1
        
        sorted_ranks = sorted(ranks, reverse=True)
        is_straight = (sorted_ranks[0] - sorted_ranks[4] == 4 and len(set(ranks)) == 5) or sorted_ranks == [14, 5, 4, 3, 2]
        
        rank_counts = Counter(ranks)
        counts = sorted(rank_counts.values(), reverse=True)
        
        if is_straight and is_flush:
            return (9, sorted_ranks[0])
        elif counts == [4, 1]:
            return (8, rank_counts.most_common(1)[0][0])
        elif counts == [3, 2]:
            return (7, rank_counts.most_common(1)[0][0])
        elif is_flush:
            return (6, tuple(sorted_ranks))
        elif is_straight:
            return (5, sorted_ranks[0])
        elif counts == [3, 1, 1]:
            return (4, rank_counts.most_common(1)[0][0])
        elif counts == [2, 2, 1]:
            pairs = sorted([r for r, c in rank_counts.items() if c == 2], reverse=True)
            return (3, tuple(pairs))
        elif counts == [2, 1, 1, 1]:
            return (2, rank_counts.most_common(1)[0][0])
        else:
            return (1, tuple(sorted_ranks))
