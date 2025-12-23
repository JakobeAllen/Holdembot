"""
Real Tournament Tester - Runs 8 actual bots competing
Shows which bot wins the most tournaments
"""

import asyncio
import json
import random
from typing import List, Dict

from decision_engine import DecisionEngine
from hand_evaluator import HandEvaluator
from opponent_tracker import OpponentTracker


class TournamentPlayer:
    """One bot competing in tournament"""
    
    def __init__(self, name: str):
        self.name = name
        self.chips = 1000  # Starting chips
        self.cards = []
        self.bet = 0
        self.folded = False
        self.position = 0
        
        # AI brain
        self.decision_engine = DecisionEngine()
        self.hand_evaluator = HandEvaluator()
        self.opponent_tracker = OpponentTracker()
    
    def reset_for_hand(self):
        """Prepare for new hand"""
        self.cards = []
        self.bet = 0
        self.folded = False


class TournamentGame:
    """Runs one complete tournament until 1 winner"""
    
    def __init__(self, player_names: List[str]):
        # Create all players
        self.players = [TournamentPlayer(name) for name in player_names]
        self.deck = []
        self.community_cards = []
        self.pot = 0
        self.current_bet = 0
        self.dealer_position = 0
        self.hand_number = 0
    
    def create_deck(self):
        """Make new shuffled deck"""
        ranks = ['2','3','4','5','6','7','8','9','T','J','Q','K','A']
        suits = ['h','d','c','s']
        self.deck = [[r, s] for r in ranks for s in suits]
        random.shuffle(self.deck)
    
    def deal_cards(self, count: int) -> List:
        """Draw cards from deck"""
        cards = []
        for _ in range(count):
            if self.deck:
                cards.append(self.deck.pop())
        return cards
    
    def get_active_players(self) -> List[TournamentPlayer]:
        """Players still in hand"""
        return [p for p in self.players if not p.folded and p.chips > 0]
    
    def play_tournament(self) -> str:
        """Play until one winner - returns winner name"""
        
        while True:
            # Check if only 1 player has chips
            players_with_chips = [p for p in self.players if p.chips > 0]
            if len(players_with_chips) == 1:
                return players_with_chips[0].name
            
            # Play one hand
            self.play_hand()
            self.hand_number += 1
            
            # Move dealer button
            self.dealer_position = (self.dealer_position + 1) % len(self.players)
    
    def play_hand(self):
        """Play one complete hand"""
        
        # Reset for new hand
        self.create_deck()
        self.community_cards = []
        self.pot = 0
        self.current_bet = 0
        
        for player in self.players:
            player.reset_for_hand()
        
        # Post blinds
        self.post_blinds()
        
        # Deal hole cards
        for player in self.players:
            if player.chips > 0:
                player.cards = self.deal_cards(2)
        
        # Betting rounds
        self.betting_round("PREFLOP")
        if len(self.get_active_players()) <= 1:
            self.award_pot()
            return
        
        # Flop (3 cards)
        self.community_cards = self.deal_cards(3)
        self.betting_round("FLOP")
        if len(self.get_active_players()) <= 1:
            self.award_pot()
            return
        
        # Turn (1 card)
        self.community_cards.append(self.deal_cards(1)[0])
        self.betting_round("TURN")
        if len(self.get_active_players()) <= 1:
            self.award_pot()
            return
        
        # River (1 card)
        self.community_cards.append(self.deal_cards(1)[0])
        self.betting_round("RIVER")
        
        # Showdown
        self.award_pot()
    
    def post_blinds(self):
        """Take small and big blind"""
        active_players = [p for p in self.players if p.chips > 0]
        if len(active_players) < 2:
            return
        
        # Small blind (5)
        sb_pos = (self.dealer_position + 1) % len(self.players)
        sb_player = self.players[sb_pos]
        sb_amount = min(5, sb_player.chips)
        sb_player.chips -= sb_amount
        sb_player.bet = sb_amount
        self.pot += sb_amount
        
        # Big blind (10)
        bb_pos = (self.dealer_position + 2) % len(self.players)
        bb_player = self.players[bb_pos]
        bb_amount = min(10, bb_player.chips)
        bb_player.chips -= bb_amount
        bb_player.bet = bb_amount
        self.pot += bb_amount
        self.current_bet = 10
    
    def betting_round(self, phase: str):
        """One round of betting"""
        
        active_players = self.get_active_players()
        if len(active_players) <= 1:
            return
        
        # Start after big blind on preflop, at dealer on other streets
        if phase == "PREFLOP":
            start_pos = (self.dealer_position + 3) % len(self.players)
        else:
            start_pos = (self.dealer_position + 1) % len(self.players)
            self.current_bet = 0
            for p in self.players:
                p.bet = 0
        
        # Everyone gets to act
        actions_this_round = 0
        max_actions = len(active_players) * 2  # Prevent infinite loops
        current_pos = start_pos
        
        while actions_this_round < max_actions:
            player = self.players[current_pos]
            
            # Skip if folded or no chips
            if not player.folded and player.chips > 0:
                # Get AI decision
                action = self.get_player_action(player, phase)
                
                # Execute action
                if action["action"] == "fold":
                    player.folded = True
                
                elif action["action"] == "call":
                    call_amount = min(self.current_bet - player.bet, player.chips)
                    player.chips -= call_amount
                    player.bet += call_amount
                    self.pot += call_amount
                
                elif action["action"] == "raise":
                    raise_amount = min(action.get("amount", self.current_bet * 2), player.chips)
                    raise_amount = max(raise_amount, self.current_bet - player.bet)
                    player.chips -= raise_amount
                    player.bet += raise_amount
                    self.pot += raise_amount
                    self.current_bet = player.bet
                
                elif action["action"] == "check":
                    pass  # No chips change
            
            # Check if betting is done
            active_players = self.get_active_players()
            if len(active_players) <= 1:
                break
            
            # Check if all players matched current bet
            all_matched = all(p.bet == self.current_bet or p.chips == 0 
                            for p in active_players)
            if all_matched and actions_this_round >= len(active_players):
                break
            
            actions_this_round += 1
            current_pos = (current_pos + 1) % len(self.players)
    
    def get_player_action(self, player: TournamentPlayer, phase: str) -> Dict:
        """Use AI to decide what to do"""
        
        # Calculate position
        position = self.calculate_position(player)
        
        # Evaluate hand strength
        hand_strength = player.hand_evaluator.evaluate_hand_strength(
            player.cards,
            self.community_cards,
            phase
        )
        
        # Build opponent profiles
        opponent_profiles = []
        for p in self.players:
            if p.name != player.name:
                opponent_profiles.append({
                    'id': p.name,
                    'chips': p.chips,
                    'bet': p.bet,
                    'folded': p.folded,
                    'player_type': 'unknown',
                    'exploits': {'aggression_mult': 1.0, 'bluff_mult': 1.0, 'call_mult': 1.0}
                })
        
        # How much to call
        to_call = self.current_bet - player.bet
        
        # Get decision from AI
        decision = player.decision_engine.decide(
            hand_cards=player.cards,
            community_cards=self.community_cards,
            hand_strength=hand_strength,
            phase=phase,
            pot=self.pot,
            to_call=to_call,
            our_chips=player.chips,
            position=position,
            num_players=len(self.get_active_players()),
            opponent_profiles=opponent_profiles,
            current_bet=self.current_bet,
            all_chip_stacks=[p.chips for p in self.players],
            small_blind=5,
            big_blind=10
        )
        
        return decision
    
    def calculate_position(self, player: TournamentPlayer) -> str:
        """Figure out if early/middle/late position"""
        player_pos = self.players.index(player)
        num_active = len([p for p in self.players if p.chips > 0])
        
        if num_active >= 7:
            if player_pos <= 2:
                return "early"
            elif player_pos <= 5:
                return "middle"
            else:
                return "late"
        else:
            if player_pos < num_active // 3:
                return "early"
            elif player_pos < (2 * num_active) // 3:
                return "middle"
            else:
                return "late"
    
    def award_pot(self):
        """Give pot to winner"""
        active_players = self.get_active_players()
        
        if len(active_players) == 0:
            return  # Everyone folded somehow
        
        if len(active_players) == 1:
            # Only one player left
            winner = active_players[0]
            winner.chips += self.pot
            return
        
        # Showdown - evaluate all hands
        best_rank = -1
        winners = []
        
        for player in active_players:
            hand_strength = player.hand_evaluator.evaluate_hand_strength(
                player.cards,
                self.community_cards,
                "RIVER"
            )
            rank = hand_strength.get('hand_rank', 0)
            
            if rank > best_rank:
                best_rank = rank
                winners = [player]
            elif rank == best_rank:
                winners.append(player)
        
        # Split pot among winners
        if winners:
            pot_share = self.pot // len(winners)
            for winner in winners:
                winner.chips += pot_share


async def run_multiple_tournaments(num_tournaments: int):
    """Run many tournaments and track wins"""
    
    print(f"\n{'='*60}")
    print(f"🏆 Running {num_tournaments} Tournaments")
    print(f"{'='*60}\n")
    
    # Track wins
    wins = {}
    player_names = ["JakobeBot"] + [f"Opponent{i}" for i in range(1, 8)]
    
    for name in player_names:
        wins[name] = 0
    
    # Run tournaments
    for i in range(num_tournaments):
        print(f"Tournament {i+1}/{num_tournaments}...", end=" ")
        
        game = TournamentGame(player_names)
        winner = game.play_tournament()
        wins[winner] += 1
        
        print(f"Winner: {winner}")
        
        # Show stats every 5 games
        if (i + 1) % 5 == 0:
            print(f"\n📊 Stats after {i+1} tournaments:")
            sorted_wins = sorted(wins.items(), key=lambda x: x[1], reverse=True)
            for name, count in sorted_wins:
                win_rate = (count / (i+1)) * 100
                print(f"   {name:15s}: {count:2d} wins ({win_rate:5.1f}%)")
            print()
    
    # Final results
    print(f"\n{'='*60}")
    print(f"🎊 FINAL RESULTS ({num_tournaments} tournaments)")
    print(f"{'='*60}")
    
    sorted_wins = sorted(wins.items(), key=lambda x: x[1], reverse=True)
    for name, count in sorted_wins:
        win_rate = (count / num_tournaments) * 100
        print(f"   {name:15s}: {count:3d} wins ({win_rate:5.1f}%)")
    
    print(f"\n{'='*60}")
    
    # Analysis
    jakobe_wins = wins["JakobeBot"]
    jakobe_rate = (jakobe_wins / num_tournaments) * 100
    
    print(f"\n🎯 JakobeBot Analysis:")
    print(f"   Win Rate: {jakobe_rate:.1f}%")
    
    if jakobe_rate >= 30:
        print(f"   ✅ ELITE TIER - Excellent chance in competition!")
    elif jakobe_rate >= 20:
        print(f"   ✅ STRONG - Good chance in competition!")
    elif jakobe_rate >= 12.5:
        print(f"   ⚠️  AVERAGE - Equal to random (12.5%)")
    else:
        print(f"   ❌ NEEDS WORK - Below average performance")
    
    print(f"{'='*60}\n")


if __name__ == "__main__":
    print("""
╔══════════════════════════════════════════════════════════╗
║       🏆  REAL TOURNAMENT TESTER  🏆                     ║
║       8 bots compete with full AI decision making       ║
╚══════════════════════════════════════════════════════════╝
""")
    
    # Run 50 tournaments for good statistics
    asyncio.run(run_multiple_tournaments(50))
