"""
Tournament Test Server - Run 8 bots in real competition
Simulates the actual tournament format to test win rates
"""

import asyncio
import websockets
import json
import random
from typing import Dict, List
from datetime import datetime

# Import bot components
from decision_engine import DecisionEngine
from hand_evaluator import HandEvaluator
from opponent_tracker import OpponentTracker


class TournamentBot:
    """A bot that plays in the tournament"""
    def __init__(self, name: str, server_url: str):
        self.name = name
        self.server_url = server_url
        self.chips = 1000
        self.hand_cards = []
        self.game_state = {}
        
        # AI components
        self.decision_engine = DecisionEngine()
        self.hand_evaluator = HandEvaluator()
        self.opponent_tracker = OpponentTracker()
        
    async def connect_and_play(self):
        """Connect to server and play"""
        url = f"{self.server_url}/ws?apiKey=test&table=tournament&player={self.name}"
        try:
            async with websockets.connect(url) as ws:
                await ws.send(json.dumps({"type": "join", "player": self.name}))
                
                while True:
                    try:
                        msg = await asyncio.wait_for(ws.recv(), timeout=5.0)
                        await self.handle_message(ws, msg)
                    except asyncio.TimeoutError:
                        await ws.send(json.dumps({"type": "action", "action": "check"}))
                    except websockets.exceptions.ConnectionClosed:
                        break
        except Exception as e:
            pass  # Bot eliminated or disconnected
    
    async def handle_message(self, ws, raw_msg: str):
        """Process server messages"""
        try:
            msg = json.loads(raw_msg)
            msg_type = msg.get("type")
            
            if msg_type == "state":
                await self.handle_state(ws, msg)
        except:
            pass
    
    async def handle_state(self, ws, state: dict):
        """Handle game state and make decisions"""
        self.game_state = state
        
        if "cards" in state:
            self.hand_cards = state["cards"]
        
        players = state.get("players", [])
        our_player = next((p for p in players if p.get("id") == self.name), None)
        
        if not our_player or state.get("currentPlayer") != self.name:
            return
        
        # Update chips
        self.chips = our_player.get("chips", self.chips)
        
        # Make decision
        phase = state.get("phase", "PREFLOP")
        pot = state.get("pot", 0)
        current_bet = state.get("currentBet", 0)
        our_bet = our_player.get("bet", 0)
        to_call = current_bet - our_bet
        
        # Calculate position
        position = self.get_position(players, our_player)
        num_active = sum(1 for p in players if not p.get("folded", False))
        
        # Evaluate hand
        hand_strength = self.hand_evaluator.evaluate_hand_strength(
            self.hand_cards,
            state.get("communityCards", []),
            phase
        )
        
        # Get opponent profiles
        opponent_profiles = self.opponent_tracker.get_opponent_profiles(players)
        
        # Decide action
        decision = self.decision_engine.decide(
            hand_cards=self.hand_cards,
            community_cards=state.get("communityCards", []),
            hand_strength=hand_strength,
            phase=phase,
            pot=pot,
            to_call=to_call,
            our_chips=self.chips,
            position=position,
            num_players=num_active,
            opponent_profiles=opponent_profiles,
            current_bet=current_bet,
            all_chip_stacks=[p.get("chips", 0) for p in players],
            small_blind=5,
            big_blind=10
        )
        
        # Send action
        action = {"type": "action", "action": decision["action"]}
        if decision["action"] == "raise":
            amount = min(int(decision.get("amount", current_bet * 2)), self.chips)
            action["amount"] = amount
        
        await ws.send(json.dumps(action))
    
    def get_position(self, players: List[dict], our_player: dict) -> str:
        """Calculate position (early/middle/late)"""
        our_pos = our_player.get("position", 0)
        num_players = len([p for p in players if not p.get("folded", False)])
        
        if num_players >= 7:
            if our_pos <= 2:
                return "early"
            elif our_pos <= 5:
                return "middle"
            else:
                return "late"
        else:
            if our_pos < num_players // 3:
                return "early"
            elif our_pos < (2 * num_players) // 3:
                return "middle"
            else:
                return "late"


class TournamentServer:
    """Runs 8-player tournaments and tracks wins"""
    def __init__(self):
        self.games_played = 0
        self.wins = {}  # Bot name -> win count
        
    async def run_tournament(self):
        """Run one complete tournament (until 1 bot has all chips)"""
        print(f"\n{'='*60}")
        print(f"🏆 Starting Tournament #{self.games_played + 1}")
        print(f"{'='*60}")
        
        # Create 8 bots
        bot_names = ["JakobeBot"] + [f"Opponent{i}" for i in range(1, 8)]
        bots = [TournamentBot(name, "ws://localhost:8080") for name in bot_names]
        
        # Initialize win tracking
        for name in bot_names:
            if name not in self.wins:
                self.wins[name] = 0
        
        # Start test_server.py in background (it handles game logic)
        server_process = await asyncio.create_subprocess_exec(
            "python", "test_server.py",
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL
        )
        
        await asyncio.sleep(2)  # Let server start
        
        # Connect all bots
        tasks = [bot.connect_and_play() for bot in bots]
        
        try:
            # Wait for tournament to finish (one bot wins all chips)
            await asyncio.wait_for(asyncio.gather(*tasks, return_exceptions=True), timeout=300)
        except asyncio.TimeoutError:
            print("⏱️  Tournament timeout (5 min)")
        
        # Check who won (bot with most chips)
        winner = max(bots, key=lambda b: b.chips)
        self.wins[winner.name] = self.wins.get(winner.name, 0) + 1
        self.games_played += 1
        
        print(f"\n🏆 Tournament #{self.games_played} Winner: {winner.name}")
        print(f"   Final Chips: ${winner.chips}")
        
        # Stop server
        server_process.terminate()
        await server_process.wait()
        
        await asyncio.sleep(1)  # Cleanup
    
    async def run_multiple_tournaments(self, num_tournaments: int):
        """Run multiple tournaments and show stats"""
        print(f"\n🎰 Running {num_tournaments} Tournaments...")
        print(f"{'='*60}")
        
        for i in range(num_tournaments):
            await self.run_tournament()
            
            # Show current stats every 5 games
            if (i + 1) % 5 == 0:
                self.print_stats()
        
        print(f"\n{'='*60}")
        print(f"🎊 ALL TOURNAMENTS COMPLETE")
        print(f"{'='*60}")
        self.print_stats()
    
    def print_stats(self):
        """Print tournament win statistics"""
        print(f"\n📊 Tournament Statistics (After {self.games_played} games):")
        print(f"{'='*60}")
        
        # Sort by wins
        sorted_bots = sorted(self.wins.items(), key=lambda x: x[1], reverse=True)
        
        for name, wins in sorted_bots:
            win_rate = (wins / self.games_played * 100) if self.games_played > 0 else 0
            print(f"   {name:15s}: {wins:3d} wins ({win_rate:5.1f}%)")
        
        print(f"{'='*60}\n")


async def main():
    """Run tournament tests"""
    server = TournamentServer()
    
    # Run 20 tournaments to get statistically significant results
    await server.run_multiple_tournaments(20)


if __name__ == "__main__":
    print(f"""
╔══════════════════════════════════════════════════════════╗
║       🏆  TOURNAMENT TEST SERVER  🏆                     ║
║       Tests your bot in real 8-player tournaments       ║
╚══════════════════════════════════════════════════════════╝
""")
    asyncio.run(main())
