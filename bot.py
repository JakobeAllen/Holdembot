import asyncio
import json
import websockets
import sys
import logging
from typing import Optional, Dict, List
from hand_evaluator import HandEvaluator
from decision_engine import DecisionEngine
from opponent_tracker import OpponentTracker

# Setup logging
logging.basicConfig(filename='bot_debug.log', level=logging.DEBUG, format='%(asctime)s - %(levelname)s - %(message)s')

class PokerBot:
    # Poker bot main class
    
    def __init__(self, api_key: str, table: str, player: str, server_url: str = "ws://localhost:8080"):
        self.api_key = api_key
        self.table = table
        self.player = player
        self.server_url = server_url
        
        # Game state
        self.game_state: Optional[Dict] = None
        self.hand_cards: List[str] = []
        self.community_cards: List[str] = []
        
        # Strategy components
        self.hand_evaluator = HandEvaluator()
        self.decision_engine = DecisionEngine()
        self.decision_engine.hand_evaluator = self.hand_evaluator  # Link for position-based ranges
        self.opponent_tracker = OpponentTracker()
        
        # Stats tracking
        self.hands_played = 0
        self.hands_won = 0
        self.starting_chips = 1000  # Official rule: 1000 starting chips
        self.current_chips = 1000
        self.games_won = 0
        self.games_played = 0
        self.max_chips = 1000
        self.min_chips = 1000
        self.should_disconnect = False  # Flag for auto-disconnect at <10 chips
        
        # Advanced stats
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
        
    def get_ws_url(self) -> str:
        # Build WebSocket URL
        return f"{self.server_url}/ws?apiKey={self.api_key}&table={self.table}&player={self.player}"
    
    async def connect_and_play(self):
        # Main bot loop with resilience
        url = self.get_ws_url()
        print(f"🤖 Connecting to {url}")
        print(f"🎯 Player: {self.player} | Table: {self.table}")
        
        max_retries = 3
        retry_count = 0
        
        while retry_count < max_retries:
            try:
                async with websockets.connect(url) as ws:
                    retry_count = 0  # Reset retry count on successful connection
                    # Join the table
                    await self.send_message(ws, {"type": "join"})
                    print(f"✅ Joined table as {self.player}")
                    
                    # Main game loop
                    while True:
                        try:
                            # Official rule: 10 second timeout
                            msg = await asyncio.wait_for(ws.recv(), timeout=10.0)
                            await self.handle_message(ws, msg)
                            
                            # Check if we should disconnect (< 10 chips)
                            if self.should_disconnect:
                                print("💀 Chips below 10 - disconnecting per official rules")
                                break
                        except asyncio.TimeoutError:
                            logging.warning("10-second timeout - defaulting to check/fold per official rules")
                            # Official rule: timeout defaults to check or fold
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
                wait_time = min(2 ** retry_count, 30)  # Exponential backoff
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
        # Send message to server
        await ws.send(json.dumps(message))
    
    async def handle_message(self, ws, raw_msg: str):
        # Handle server message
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
                # Log other message types for debugging
                print(f"📨 Received: {msg_type}")
                
        except json.JSONDecodeError:
            print(f"⚠️  Invalid JSON: {raw_msg}")
    
    async def handle_state_update(self, ws, state: dict):
        # Handle game state and act
        import traceback
        self.game_state = state
        try:
            # Extract game info
            phase = state.get("phase", "UNKNOWN")
            pot = state.get("pot", 0)
            hand_num = state.get("hand", 0)
            print(f"[DEBUG] handle_state_update: phase={phase}, pot={pot}, hand_num={hand_num}")

            # Update our cards if provided
            if "cards" in state:
                self.hand_cards = state["cards"]
            if "communityCards" in state:
                self.community_cards = state["communityCards"]

            # Find our player data
            players = state.get("players", [])
            print(f"[DEBUG] handle_state_update: players={players}")
            our_player = self.find_our_player(players)
            print(f"[DEBUG] handle_state_update: our_player={our_player}")

            if not our_player:
                print("[DEBUG] No our_player found, skipping turn.")
                return
            
            # Track chip changes
            new_chips = our_player.get("chips", self.current_chips)
            if new_chips != self.current_chips:
                chip_change = new_chips - self.current_chips
                self.current_chips = new_chips
                self.max_chips = max(self.max_chips, new_chips)
                self.min_chips = min(self.min_chips, new_chips)
                
                # Official rule: disconnect when below 10 chips
                if self.current_chips < 10:
                    self.should_disconnect = True
                    logging.info(f"Chips below 10 ({self.current_chips}) - will disconnect")

            # Check if it's our turn
            current_player = state.get("currentPlayer")
            print(f"[DEBUG] handle_state_update: current_player={current_player}")
            if current_player != self.player:
                # Not our turn, but update opponent tracking
                self.opponent_tracker.observe_state(state, players)
                print("[DEBUG] Not our turn, returning.")
                return

            # IT'S OUR TURN - Make a decision!
            print(f"\n{'='*60}")
            print(f"🎴 Hand #{hand_num} | Phase: {phase} | Pot: ${pot}")
            print(f"🃏 Our cards: {self.hand_cards}")
            print(f"🎯 Community: {self.community_cards}")

            # Make the best decision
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
        # Find our player
        for player in players:
            if player.get("id") == self.player:
                # Defensive: ignore extra fields like 'cards' for opponents
                # Only use our own 'cards' field for decision making
                return {
                    **player,
                    "cards": player.get("cards", self.hand_cards)
                }
        return None
    
    async def make_decision(self, state: dict, our_player: dict, all_players: List[dict]) -> Optional[dict]:
        # Decide action
        
        # Extract key information
        phase = state.get("phase", "UNKNOWN")
        pot = state.get("pot", 0)
        current_bet = state.get("currentBet", 0)
        our_chips = our_player.get("chips", 0)
        our_bet = our_player.get("bet", 0)
        to_call = current_bet - our_bet
        
        import traceback
        try:
            print(f"[DEBUG] make_decision: our_player={our_player}")
            # Position analysis
            position = self.get_position(all_players, our_player)
            num_active_players = sum(1 for p in all_players if not p.get("folded", False))

            # Hand strength evaluation
            hand_strength = self.hand_evaluator.evaluate_hand_strength(
                our_player.get("cards", self.hand_cards),
                self.community_cards,
                phase
            )
            print(f"[DEBUG] make_decision: hand_strength={hand_strength}")

            # Get opponent tendencies
            # Remove 'cards' field for opponents to avoid confusion
            clean_players = [
                {k: v for k, v in p.items() if k != "cards" or p.get("id") == self.player}
                for p in all_players
            ]
            print(f"[DEBUG] make_decision: clean_players={clean_players}")
            opponent_profiles = self.opponent_tracker.get_opponent_profiles(clean_players)
            print(f"[DEBUG] make_decision: opponent_profiles={opponent_profiles}")

            # Gather all chip stacks for ICM calculation
            all_chip_stacks = [p.get("chips", 0) for p in all_players if p.get("id") != ""]
            print(f"[DEBUG] make_decision: all_chip_stacks={all_chip_stacks}")
            
            # Use decision engine to determine optimal action with ICM, SPR, M-ratio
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
                small_blind=5,  # Official rule
                big_blind=10    # Official rule
            )
            print(f"[DEBUG] make_decision: decision={decision}")

            # Format action for server
            action_type = decision["action"]

            # Track action stats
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
                # Ensure we don't raise more than we have
                amount = min(amount, our_chips)
                # Official rule: all bets must be whole dollar integers
                amount = int(round(amount))
                self.total_raises += 1
                self.total_bets += amount
                
                # Track if this is a bluff (weak hand strength)
                if hand_strength.get("strength", 0.5) < 0.4:
                    self.bluffs_attempted += 1
                    self.current_hand_was_bluff = True
                
                # Log decision for analysis
                logging.info(f"RAISE: ${amount} | Hand: {our_player.get('cards')} | Phase: {phase} | Strength: {hand_strength.get('strength', 0):.2f}")
                return {"type": "action", "action": "raise", "amount": amount}
            elif action_type == "all-in":
                self.total_raises += 1
                self.total_bets += our_chips
                logging.info(f"ALL-IN: ${our_chips} | Hand: {our_player.get('cards')} | Phase: {phase}")
                return {"type": "action", "action": "raise", "amount": int(our_chips)}

            # Default to check/call
            if to_call == 0:
                return {"type": "action", "action": "check"}
            else:
                return {"type": "action", "action": "call"}
        except Exception as e:
            print(f"[ERROR] Exception in make_decision: {e}")
            traceback.print_exc()
            return None
    
    def get_position(self, players: List[dict], our_player: dict) -> str:
        # Get table position
        # Position 0 = Dealer (BEST position = late)
        # Position 1 = Small Blind (early position)
        # Position 2 = Big Blind (early position)
        active_players = [p for p in players if not p.get("folded", False)]
        num_players = len(active_players)
        
        if num_players <= 2:
            return "heads-up"
        
        # Try to determine position based on player order
        try:
            our_pos = our_player.get('position', -1)
            
            # Position 0 = Dealer = LATE position (best)
            if our_pos == 0:
                return "late"
            # Position 1 = Small Blind = EARLY position
            elif our_pos == 1:
                return "early"
            # Position 2 = Big Blind = MIDDLE position (acts last preflop)
            elif our_pos == 2:
                return "middle"
            else:
                # Fallback to old logic if position not available
                our_index = next(i for i, p in enumerate(active_players) if p.get("id") == self.player)
                if our_index == 0:
                    return "late"  # Changed from "early"
                elif our_index < num_players // 2:
                    return "middle"
                else:
                    return "late"
        except:
            return "unknown"
    
    def handle_showdown(self, msg: dict):
        # Showdown results
        winner = msg.get('winner', 'Unknown')
        pot = msg.get('pot', 0)
        winning_hand = msg.get('winning_hand', '')
        opponent_types = msg.get('opponent_types', {})
        
        print(f"\n{'='*60}")
        print(f"🎰 SHOWDOWN RESULTS")
        print(f"{'='*60}")
        
        # Track showdowns
        self.showdowns_reached += 1
        
        if winner == self.player:
            self.hands_won += 1
            self.showdowns_won += 1
            self.current_chips += pot
            self.largest_pot_won = max(self.largest_pot_won, pot)
            
            # Track successful bluff
            if self.current_hand_was_bluff:
                self.bluffs_successful += 1
            
            # Track opponent type wins
            for opp_name, opp_type in opponent_types.items():
                if opp_name != self.player:
                    self.opponent_type_wins[opp_type] = self.opponent_type_wins.get(opp_type, 0) + 1
            
            print(f"🏆 YOU WIN ${pot}!")
            print(f"✨ Winning hand: {winning_hand}")
            print(f"🎉 Congratulations!")
        else:
            self.largest_pot_lost = max(self.largest_pot_lost, pot)
            print(f"😞 {winner} wins ${pot}")
            print(f"💔 Better luck next time!")
        
        # Track opponent types faced
        for opp_name, opp_type in opponent_types.items():
            if opp_name != self.player:
                self.opponent_type_hands[opp_type] = self.opponent_type_hands.get(opp_type, 0) + 1
        
        # Reset bluff flag
        self.current_hand_was_bluff = False
        
        # Update max/min chips
        self.max_chips = max(self.max_chips, self.current_chips)
        self.min_chips = min(self.min_chips, self.current_chips)
        
        # Calculate stats
        chip_change = self.current_chips - self.starting_chips
        chip_change_pct = (chip_change / self.starting_chips) * 100
        
        # Calculate aggression factor
        passive_actions = self.total_calls + self.total_folds if (self.total_calls + self.total_folds) > 0 else 1
        aggression_factor = (self.total_bets + self.total_raises) / passive_actions
        
        # Display comprehensive stats every 50 hands
        if (self.hands_played + 1) % 50 == 0:
            print(f"\n📊 Session Stats (Hand {self.hands_played + 1}):")
            print(f"   Hands Won: {self.hands_won}/{self.hands_played + 1} ({(self.hands_won/(self.hands_played + 1)*100):.1f}%)")
            print(f"   Showdowns: {self.showdowns_won}/{self.showdowns_reached} ({(self.showdowns_won/max(1,self.showdowns_reached)*100):.1f}%)")
            print(f"   Bluffs: {self.bluffs_successful}/{self.bluffs_attempted} ({(self.bluffs_successful/max(1,self.bluffs_attempted)*100):.1f}%)")
            print(f"   Aggression: {aggression_factor:.2f}")
            print(f"\n💰 Chip Status:")
            print(f"   Current: ${self.current_chips} ({chip_change:+d}, {chip_change_pct:+.1f}%)")
            print(f"   Peak: ${self.max_chips} | Low: ${self.min_chips}")
            print(f"   Largest Win: ${self.largest_pot_won} | Loss: ${self.largest_pot_lost}")
            print(f"{'='*60}\n")
        
        self.hands_played += 1
        
        # Check if game is over (chip milestones)
        if self.current_chips >= self.starting_chips * 2:
            self.games_won += 1
            print(f"🎊 GAME WON! You've doubled your chips!")
        elif self.current_chips <= 0:
            print(f"💀 GAME LOST! You're out of chips.")
    
    def print_final_stats(self):
        """Print comprehensive final stats"""
        print(f"\n{'='*60}")
        print(f"📊 FINAL SESSION STATISTICS")
        print(f"{'='*60}")
        
        # Basic stats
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
        
        # Action stats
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
        
        # Bluffing stats
        print(f"\n🃏 Deception:")
        print(f"   Bluffs Attempted: {self.bluffs_attempted}")
        print(f"   Bluffs Successful: {self.bluffs_successful} ({(self.bluffs_successful/max(1,self.bluffs_attempted)*100):.1f}%)")
        
        # Opponent type performance
        print(f"\n🎭 Performance vs Opponent Types:")
        for opp_type in ['TAG', 'LAG', 'Fish', 'Rock']:
            hands = self.opponent_type_hands.get(opp_type, 0)
            wins = self.opponent_type_wins.get(opp_type, 0)
            if hands > 0:
                win_rate = (wins / hands) * 100
                print(f"   vs {opp_type:4s}: {wins}/{hands} wins ({win_rate:.1f}%)")
        
        print(f"\n{'='*60}\n")


async def main():
    # Bot entry point
    
    # Configuration (can be overridden by command line args)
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
        # Don't print here, let the outer handler do it
        raise
    except Exception as e:
        print(f"❌ Fatal error: {e}")
        raise
    finally:
        # Always print stats when exiting
        if bot.hands_played > 0:
            bot.print_final_stats()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\n👋 Bot stopped by user (Ctrl+C)")
        # Stats already printed in finally block
