import asyncio
import json
import websockets
import sys
import logging
from typing import Optional, Dict, List
from datetime import datetime
from hand_evaluator import HandEvaluator
from decision_engine import DecisionEngine
from opponent_tracker import OpponentTracker

logging.basicConfig(filename='bot_debug.log', level=logging.DEBUG, format='%(asctime)s - %(levelname)s - %(message)s')

class PokerBot:
    def __init__(self, api_key: str, table: str, player: str, server_url: str = "ws://localhost:8080"):
        self.api_key = api_key
        self.table = table
        self.player = player
        self.server_url = server_url
        
        self.game_state: Optional[Dict] = None
        self.hand_cards: List[str] = []
        self.community_cards: List[str] = []
        
        self.hand_evaluator = HandEvaluator()
        self.decision_engine = DecisionEngine()
        self.decision_engine.hand_evaluator = self.hand_evaluator
        self.opponent_tracker = OpponentTracker()
        
        self.hands_played = 0
        self.hands_won = 0
        self.starting_chips = 1000
        self.current_chips = 1000
        self.games_won = 0
        self.games_played = 0
        self.max_chips = 1000
        self.min_chips = 1000
        self.should_disconnect = False
        
        self.showdowns_reached = 0
        self.showdowns_won = 0
        self.bluffs_attempted = 0
        self.bluffs_successful = 0
        self.folds_preflop = 0
        self.folds_postflop = 0
        self.total_bets = 0
        self.total_raises = 0
        self.total_calls = 0
        self.total_checks = 0
        self.total_folds = 0
        self.largest_pot_won = 0
        self.largest_pot_lost = 0
        self.opponent_type_wins = {'TAG': 0, 'LAG': 0, 'Fish': 0, 'Rock': 0}
        self.opponent_type_hands = {'TAG': 0, 'LAG': 0, 'Fish': 0, 'Rock': 0}
        self.current_hand_was_bluff = False
        self.last_counted_hand = -1
        self.last_logged_hand = -1
        
        self.hand_history_file = open('hand_history.txt', 'a')
        self.current_hand_log = []
        
        self.range_stats = {
            'early': {'total': 0, 'folded': 0, 'by_hand': {}},
            'middle': {'total': 0, 'folded': 0, 'by_hand': {}},
            'late': {'total': 0, 'folded': 0, 'by_hand': {}}
        }
        
    def get_ws_url(self) -> str:
        return f"{self.server_url}/ws?apiKey={self.api_key}&table={self.table}&player={self.player}"
    
    async def connect_and_play(self):
        # Reset stats at session start
        self.hands_played = 0
        self.hands_won = 0
        self.showdowns_reached = 0
        self.showdowns_won = 0
        self.total_bets = 0
        self.total_raises = 0
        self.total_calls = 0
        self.total_checks = 0
        self.total_folds = 0
        self.folds_preflop = 0
        self.folds_postflop = 0
        self.bluffs_attempted = 0
        self.bluffs_successful = 0
        self.last_counted_hand = -1  # Track which hand number we last counted
        
        url = self.get_ws_url()
        print(f"🤖 Connecting to {url}")
        print(f"🎯 Player: {self.player} | Table: {self.table}")
        
        max_retries = 3
        retry_count = 0
        
        while retry_count < max_retries:
            try:
                async with websockets.connect(url) as ws:
                    retry_count = 0
                    self.should_disconnect = False  # Reset disconnect flag on each connection
                    await self.send_message(ws, {"type": "join", "player": self.player})
                    print(f"✅ Joined table as {self.player}")
                    
                    while True:
                        try:
                            msg = await asyncio.wait_for(ws.recv(), timeout=10.0)
                            await self.handle_message(ws, msg)
                            
                            if self.should_disconnect:
                                print("💀 Chips below 10 - disconnecting per official rules")
                                break
                        except asyncio.TimeoutError:
                            logging.warning("10-second timeout - defaulting to check/fold per official rules")
                            try:
                                await self.send_message(ws, {"type": "action", "action": "check"})
                            except:
                                break
                        except KeyboardInterrupt:
                            print("\n\n👋 Bot stopped by user (Ctrl+C)")
                            raise
                        except websockets.exceptions.ConnectionClosed:
                            print("❌ Connection closed by server")
                            break
                        except Exception as e:
                            logging.error(f"Error handling message: {e}")
                            break
                            
            except websockets.exceptions.WebSocketException as e:
                retry_count += 1
                wait_time = min(2 ** retry_count, 30)
                print(f"⚠️ Connection error: {e}. Retrying in {wait_time}s (Attempt {retry_count}/{max_retries})")
                logging.error(f"WebSocket error: {e}")
                if retry_count < max_retries:
                    await asyncio.sleep(wait_time)
                else:
                    print("❌ Max retries reached, giving up")
                    raise
            except Exception as e:
                print(f"❌ Unexpected error: {e}")
                logging.error(f"Unexpected error: {e}")
                raise
    
    async def send_message(self, ws, message: dict):
        await ws.send(json.dumps(message))
    
    async def handle_message(self, ws, raw_msg: str):
        try:
            msg = json.loads(raw_msg)
            msg_type = msg.get("type")
            
            if msg_type == "state":
                await self.handle_state_update(ws, msg)
            elif msg_type == "showdown":
                self.handle_showdown(msg)
            elif msg_type == "error":
                print(f"⚠️  Server error: {msg.get('message')}")
            else:
                print(f"📨 Received: {msg_type}")
                
        except json.JSONDecodeError:
            print(f"⚠️  Invalid JSON: {raw_msg}")
    
    async def handle_state_update(self, ws, state: dict):
        import traceback
        self.game_state = state
        try:
            phase = state.get("phase", "UNKNOWN")
            pot = state.get("pot", 0)
            hand_num = state.get("hand", 0)
            print(f"[DEBUG] handle_state_update: phase={phase}, pot={pot}, hand_num={hand_num}")

            if "cards" in state:
                self.hand_cards = state["cards"]
            if "communityCards" in state:
                self.community_cards = state["communityCards"]

            players = state.get("players", [])
            print(f"[DEBUG] handle_state_update: players={players}")
            our_player = self.find_our_player(players)
            print(f"[DEBUG] handle_state_update: our_player={our_player}")

            if not our_player:
                print("[DEBUG] No our_player found, skipping turn.")
                return
            
            new_chips = our_player.get("chips", self.current_chips)
            if new_chips != self.current_chips:
                chip_change = new_chips - self.current_chips
                self.current_chips = new_chips
                self.max_chips = max(self.max_chips, new_chips)
                self.min_chips = min(self.min_chips, new_chips)
                
                if self.current_chips < 10:
                    self.should_disconnect = True
                    logging.info(f"Chips below 10 ({self.current_chips}) - will disconnect")

            for player in players:
                player_id = player.get("id")
                if player_id != self.player and not player.get("folded"):
                    bet = player.get("bet", 0)
                    if bet > 0 and phase == "PREFLOP":
                        if bet > 10:
                            self.opponent_tracker.record_action(player_id, "raise", bet, phase, pot)
                        else:
                            self.opponent_tracker.record_action(player_id, "call", bet, phase, pot)
                elif player_id != self.player and player.get("folded"):
                    self.opponent_tracker.record_action(player_id, "fold", 0, phase, pot)
            
            self.opponent_tracker.observe_state(state, players)
            
            current_player = state.get("currentPlayer")
            print(f"[DEBUG] handle_state_update: current_player={current_player}")
            if current_player != self.player:
                print("[DEBUG] Not our turn, returning.")
                return
            print(f"\n{'='*60}")
            print(f"🎴 Hand #{hand_num} | Phase: {phase} | Pot: ${pot}")
            print(f"🃏 Our cards: {self.hand_cards}")
            print(f"🎯 Community: {self.community_cards}")

            action = await self.make_decision(state, our_player, players)
            print(f"[DEBUG] make_decision returned: {action}")

            if action:
                await self.send_message(ws, action)
                print(f"🎲 Action: {action}")
                print(f"{'='*60}\n")
        except Exception as e:
            print(f"[ERROR] Exception in handle_state_update: {e}")
            traceback.print_exc()
    
    def find_our_player(self, players: List[dict]) -> Optional[dict]:
        for player in players:
            if player.get("id") == self.player:
                return {
                    **player,
                    "cards": player.get("cards", self.hand_cards)
                }
        return None
    
    async def make_decision(self, state: dict, our_player: dict, all_players: List[dict]) -> Optional[dict]:
        phase = state.get("phase", "UNKNOWN")
        pot = state.get("pot", 0)
        current_bet = state.get("currentBet", 0)
        our_chips = our_player.get("chips", 0)
        our_bet = our_player.get("bet", 0)
        to_call = current_bet - our_bet
        
        import traceback
        try:
            print(f"[DEBUG] make_decision: our_player={our_player}")
            position = self.get_position(all_players, our_player)
            num_active_players = sum(1 for p in all_players if not p.get("folded", False))

            hand_strength = self.hand_evaluator.evaluate_hand_strength(
                our_player.get("cards", self.hand_cards),
                self.community_cards,
                phase
            )
            print(f"[DEBUG] make_decision: hand_strength={hand_strength}")

            clean_players = [
                {k: v for k, v in p.items() if k != "cards" or p.get("id") == self.player}
                for p in all_players
            ]
            print(f"[DEBUG] make_decision: clean_players={clean_players}")
            opponent_profiles = self.opponent_tracker.get_opponent_profiles(clean_players)
            print(f"[DEBUG] make_decision: opponent_profiles={opponent_profiles}")
            
            for profile in opponent_profiles:
                opponent_id = profile.get('id', '')
                if opponent_id and opponent_id != self.player:
                    opponent_range = self.opponent_tracker.get_opponent_range(opponent_id)
                    profile['range'] = opponent_range

            all_chip_stacks = [p.get("chips", 0) for p in all_players if p.get("id") != ""]
            print(f"[DEBUG] make_decision: all_chip_stacks={all_chip_stacks}")
            
            decision = self.decision_engine.decide(
                hand_cards=our_player.get("cards", self.hand_cards),
                community_cards=self.community_cards,
                hand_strength=hand_strength,
                phase=phase,
                pot=pot,
                to_call=to_call,
                our_chips=our_chips,
                position=position,
                num_players=num_active_players,
                opponent_profiles=opponent_profiles,
                current_bet=current_bet,
                all_chip_stacks=all_chip_stacks,
                small_blind=5,
                big_blind=10
            )
            print(f"[DEBUG] make_decision: decision={decision}")

            action_type = decision["action"]
            
            log_entry = f"{datetime.now().strftime('%H:%M:%S')} | Hand {self.hands_played} | {phase} | Cards: {our_player.get('cards', [])} | Strength: {hand_strength.get('strength', 0):.2f} | Pos: {position} | Action: {action_type}"
            if action_type == "raise":
                log_entry += f" ${decision.get('amount', 0)}"
            log_entry += f" | Reason: {decision.get('reason', 'N/A')}"
            self.current_hand_log.append(log_entry)

            if phase == "PREFLOP":
                cards = our_player.get('cards', [])
                if len(cards) == 2:
                    hand_notation = hand_strength.get('notation', 'unknown')
                    pos_key = position if position in ['early', 'middle', 'late'] else 'early'
                    self.range_stats[pos_key]['total'] += 1
                    if hand_notation not in self.range_stats[pos_key]['by_hand']:
                        self.range_stats[pos_key]['by_hand'][hand_notation] = {'total': 0, 'folded': 0}
                    self.range_stats[pos_key]['by_hand'][hand_notation]['total'] += 1
                    if action_type == "fold":
                        self.range_stats[pos_key]['folded'] += 1
                        self.range_stats[pos_key]['by_hand'][hand_notation]['folded'] += 1
            
            if action_type == "fold":
                self.total_folds += 1
                if phase == "PREFLOP":
                    self.folds_preflop += 1
                else:
                    self.folds_postflop += 1
                logging.info(f"FOLD | Hand: {our_player.get('cards')} | Phase: {phase} | Strength: {hand_strength.get('strength', 0):.2f}")
                return {"type": "action", "action": "fold"}
            elif action_type == "call":
                self.total_calls += 1
                logging.info(f"CALL: ${to_call} | Hand: {our_player.get('cards')} | Phase: {phase} | Strength: {hand_strength.get('strength', 0):.2f}")
                return {"type": "action", "action": "call"}
            elif action_type == "check":
                self.total_checks += 1
                logging.info(f"CHECK | Hand: {our_player.get('cards')} | Phase: {phase} | Strength: {hand_strength.get('strength', 0):.2f}")
                return {"type": "action", "action": "check"}
            elif action_type == "raise":
                amount = decision.get("amount", current_bet * 2)
                amount = min(amount, our_chips)
                amount = int(round(amount))
                self.total_raises += 1
                self.total_bets += amount
                
                if hand_strength.get("strength", 0.5) < 0.4:
                    self.bluffs_attempted += 1
                    self.current_hand_was_bluff = True
                
                logging.info(f"RAISE: ${amount} | Hand: {our_player.get('cards')} | Phase: {phase} | Strength: {hand_strength.get('strength', 0):.2f}")
                return {"type": "action", "action": "raise", "amount": amount}
            elif action_type == "all-in":
                self.total_raises += 1
                self.total_bets += our_chips
                logging.info(f"ALL-IN: ${our_chips} | Hand: {our_player.get('cards')} | Phase: {phase}")
                return {"type": "action", "action": "raise", "amount": int(our_chips)}

            if to_call == 0:
                return {"type": "action", "action": "check"}
            else:
                return {"type": "action", "action": "call"}
        except Exception as e:
            print(f"[ERROR] Exception in make_decision: {e}")
            traceback.print_exc()
            return None
    
    def get_position(self, players: List[dict], our_player: dict) -> str:
        """
        Determine our position relative to button for 8-player games.
        Position 0 = first to act preflop (worst position, tightest range)
        Position 7 = last to act preflop (best position, widest range)
        
        Early: positions 0-2 (UTG, UTG+1, UTG+2)
        Middle: positions 3-5 (MP1, MP2, HJ)
        Late: positions 6-7 (CO, BTN)
        """
        active_players = [p for p in players if not p.get("folded", False)]
        num_players = len(active_players)
        
        if num_players <= 2:
            return "heads-up"
        
        try:
            our_pos = our_player.get('position', -1)
            
            # For 8-player games, divide into thirds
            if num_players >= 7:
                # Position 0-2: Early (UTG to UTG+2)
                if our_pos <= 2:
                    return "early"
                # Position 3-5: Middle (MP1, MP2, Hijack)
                elif our_pos <= 5:
                    return "middle"
                # Position 6-7: Late (Cutoff, Button)
                else:
                    return "late"
            # For 3-6 player games, use relative positioning
            else:
                if our_pos < num_players // 3:
                    return "early"
                elif our_pos < (2 * num_players) // 3:
                    return "middle"
                else:
                    return "late"
        except:
            return "unknown"
    
    def handle_showdown(self, msg: dict):
        winner = msg.get('winner', 'Unknown')
        pot = msg.get('pot', 0)
        winning_hand = msg.get('winning_hand', '')
        opponent_types = msg.get('opponent_types', {})
        
        # Get current hand number to avoid counting duplicates
        hand_num = self.game_state.get('hand', 0)
        
        # Only count this showdown if we haven't counted this hand yet
        if hand_num != self.last_counted_hand:
            self.last_counted_hand = hand_num
            self.hands_played += 1  # Increment hands_played ONCE per showdown
            self.showdowns_reached += 1
            
            if winner == self.player:
                self.hands_won += 1
                self.showdowns_won += 1
                self.largest_pot_won = max(self.largest_pot_won, pot)
                
                if self.current_hand_was_bluff:
                    self.bluffs_successful += 1
                
                for opp_name, opp_type in opponent_types.items():
                    if opp_name != self.player:
                        self.opponent_type_wins[opp_type] = self.opponent_type_wins.get(opp_type, 0) + 1
            else:
                self.largest_pot_lost = max(self.largest_pot_lost, pot)
            
            for opp_name, opp_type in opponent_types.items():
                if opp_name != self.player:
                    self.opponent_type_hands[opp_type] = self.opponent_type_hands.get(opp_type, 0) + 1
        
        # Record opponent results (do this every message for tracking)
        for player in self.game_state.get("players", []):
            player_id = player.get("id")
            if player_id == self.player:
                continue
            won = player_id == winner
            chip_delta = pot if won else 0
            self.opponent_tracker.record_hand_result(player_id, won, chip_delta)
        
        # Write hand log (only once per hand)
        if self.current_hand_log and hand_num != getattr(self, 'last_logged_hand', -1):
            self.last_logged_hand = hand_num
            self.hand_history_file.write(f"\n=== Hand {self.hands_played} ===\n")
            for entry in self.current_hand_log:
                self.hand_history_file.write(entry + "\n")
            self.hand_history_file.write(f"Result: {winner} wins ${pot} with {winning_hand}\n")
            self.hand_history_file.flush()
            self.current_hand_log = []
        
        # Display showdown results (every message is fine for user feedback)
        print(f"\n{'='*60}")
        print(f"🎰 SHOWDOWN RESULTS")
        print(f"{'='*60}")
        
        if winner == self.player:
            print(f"🏆 YOU WIN ${pot}!")
            print(f"✨ Winning hand: {winning_hand}")
            print(f"🎉 Congratulations!")
        else:
            print(f"😞 {winner} wins ${pot}")
            print(f"💔 Better luck next time!")
        
        self.current_hand_was_bluff = False
        
        self.max_chips = max(self.max_chips, self.current_chips)
        self.min_chips = min(self.min_chips, self.current_chips)
        
        chip_change = self.current_chips - self.starting_chips
        chip_change_pct = (chip_change / self.starting_chips) * 100
        
        passive_actions = self.total_calls + self.total_folds if (self.total_calls + self.total_folds) > 0 else 1
        aggression_factor = (self.total_bets + self.total_raises) / passive_actions
        
        if self.hands_played % 20 == 0:
            print(f"\n📊 Session Stats (Hand {self.hands_played}):")
            print(f"   Hands Won: {self.hands_won}/{self.hands_played} ({(self.hands_won/max(1,self.hands_played)*100):.1f}%)")
            print(f"   Showdowns: {self.showdowns_won}/{self.showdowns_reached} ({(self.showdowns_won/max(1,self.showdowns_reached)*100):.1f}%)")
            print(f"   Bluffs: {self.bluffs_successful}/{self.bluffs_attempted} ({(self.bluffs_successful/max(1,self.bluffs_attempted)*100):.1f}%)")
            print(f"   Aggression: {aggression_factor:.2f}")
            print(f"\n💰 Chip Status:")
            print(f"   Current: ${self.current_chips} ({chip_change:+d}, {chip_change_pct:+.1f}%)")
            print(f"   Peak: ${self.max_chips} | Low: ${self.min_chips}")
            print(f"   Largest Win: ${self.largest_pot_won} | Loss: ${self.largest_pot_lost}")
            self.print_opponent_stats()
            print(f"{'='*60}\n")
        
        if self.current_chips >= self.starting_chips * 2:
            self.games_won += 1
            print(f"🎊 GAME WON! You've doubled your chips!")
        elif self.current_chips <= 0:
            print(f"💀 GAME LOST! You're out of chips.")
    
    def print_final_stats(self):
        print(f"\n{'='*60}")
        print(f"📊 FINAL SESSION STATISTICS")
        print(f"{'='*60}")
        
        print(f"\n🎴 Hand Statistics:")
        print(f"   Total Hands Played: {self.hands_played}")
        print(f"   Hands Won: {self.hands_won} ({(self.hands_won/max(1,self.hands_played)*100):.1f}%)")
        print(f"   Showdowns Reached: {self.showdowns_reached}")
        print(f"   Showdowns Won: {self.showdowns_won} ({(self.showdowns_won/max(1,self.showdowns_reached)*100):.1f}%)")
        
        # Chip stats
        chip_change = self.current_chips - self.starting_chips
        chip_change_pct = (chip_change / self.starting_chips) * 100
        avg_chips_per_hand = chip_change / max(1, self.hands_played)
        
        print(f"\n💰 Chip Performance:")
        print(f"   Starting Chips: ${self.starting_chips}")
        print(f"   Final Chips: ${self.current_chips}")
        print(f"   Net Change: ${chip_change:+d} ({chip_change_pct:+.1f}%)")
        print(f"   Peak Chips: ${self.max_chips}")
        print(f"   Lowest Chips: ${self.min_chips}")
        print(f"   Avg Per Hand: ${avg_chips_per_hand:+.2f}")
        print(f"   Largest Pot Won: ${self.largest_pot_won}")
        print(f"   Largest Pot Lost: ${self.largest_pot_lost}")
        
        total_actions = self.total_bets + self.total_raises + self.total_calls + self.total_checks + self.total_folds
        passive_actions = self.total_calls + self.total_folds if (self.total_calls + self.total_folds) > 0 else 1
        aggression_factor = (self.total_bets + self.total_raises) / passive_actions
        
        print(f"\n🎯 Playing Style:")
        print(f"   Total Actions: {total_actions}")
        print(f"   Bets/Raises: {self.total_bets + self.total_raises} ({((self.total_bets+self.total_raises)/max(1,total_actions)*100):.1f}%)")
        print(f"   Calls: {self.total_calls} ({(self.total_calls/max(1,total_actions)*100):.1f}%)")
        print(f"   Checks: {self.total_checks} ({(self.total_checks/max(1,total_actions)*100):.1f}%)")
        print(f"   Folds: {self.total_folds} ({(self.total_folds/max(1,total_actions)*100):.1f}%)")
        print(f"   - Preflop Folds: {self.folds_preflop}")
        print(f"   - Postflop Folds: {self.folds_postflop}")
        print(f"   Aggression Factor: {aggression_factor:.2f}")
        
        print(f"\n🃏 Deception:")
        print(f"   Bluffs Attempted: {self.bluffs_attempted}")
        print(f"   Bluffs Successful: {self.bluffs_successful} ({(self.bluffs_successful/max(1,self.bluffs_attempted)*100):.1f}%)")
        
        print(f"\n🎭 Performance vs Opponent Types:")
        for opp_type in ['TAG', 'LAG', 'Fish', 'Rock']:
            hands = self.opponent_type_hands.get(opp_type, 0)
            wins = self.opponent_type_wins.get(opp_type, 0)
            if hands > 0:
                win_rate = (wins / hands) * 100
                print(f"   vs {opp_type:4s}: {wins}/{hands} wins ({win_rate:.1f}%)")
        
        print(f"\n{'='*60}\n")
    
    def print_opponent_stats(self):
        print(f"\n🎯 Opponent Profiles:")
        stats = self.opponent_tracker.stats
        for opp_id, opp_stats in stats.items():
            if opp_id == self.player:
                continue
            vpip = opp_stats.get('vpip', 0.0)
            pfr = opp_stats.get('pfr', 0.0)
            hands = opp_stats.get('hands_played', 0)
            player_type = 'UNKNOWN'
            if hands > 5:
                if vpip > 0.35:
                    player_type = 'FISH' if pfr < 0.15 else 'LAG'
                elif vpip < 0.20:
                    player_type = 'NIT'
                else:
                    player_type = 'TAG'
            print(f"   {opp_id}: VPIP={vpip:.2f} PFR={pfr:.2f} Type={player_type} (n={hands})")
    
    def print_range_analysis(self):
        print(f"\n📊 Range Analysis:")
        for pos in ['early', 'middle', 'late']:
            stats = self.range_stats[pos]
            total = stats['total']
            if total == 0:
                continue
            folded = stats['folded']
            fold_pct = (folded / total * 100) if total > 0 else 0
            print(f"   {pos.upper()}: folded {fold_pct:.1f}% ({folded}/{total})")
            
            if total >= 20:
                top_folds = sorted(
                    [(hand, data['folded'], data['total']) for hand, data in stats['by_hand'].items() if data['total'] >= 3],
                    key=lambda x: x[1]/x[2] if x[2] > 0 else 0,
                    reverse=True
                )[:5]
                if top_folds:
                    print(f"      Top folds: {', '.join([f'{h}({f}/{t})' for h, f, t in top_folds])}")


async def main():
    API_KEY = sys.argv[1] if len(sys.argv) > 1 else "dev"
    TABLE = sys.argv[2] if len(sys.argv) > 2 else "table-1"
    PLAYER = sys.argv[3] if len(sys.argv) > 3 else "bot1"
    SERVER_URL = sys.argv[4] if len(sys.argv) > 4 else "ws://localhost:8080"
    
    print(f"""
╔══════════════════════════════════════════════════════════╗
║           🃏  TEXAS HOLD'EM POKER BOT  🃏               ║
║                  Advanced AI Player                      ║
╚══════════════════════════════════════════════════════════╝
    """)
    
    bot = PokerBot(API_KEY, TABLE, PLAYER, SERVER_URL)
    
    try:
        await bot.connect_and_play()
    except KeyboardInterrupt:
        raise
    except Exception as e:
        print(f"❌ Fatal error: {e}")
        raise
    finally:
        if bot.hands_played > 0:
            bot.print_final_stats()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\n👋 Bot stopped by user (Ctrl+C)")
