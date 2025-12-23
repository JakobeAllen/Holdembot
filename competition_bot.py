import json
import sys
import threading
import time
from websocket import WebSocketApp
import ssl
from dotenv import load_dotenv
import os
from typing import Optional, Tuple, Any, Dict

from decision_engine import DecisionEngine
from hand_evaluator import HandEvaluator
from opponent_tracker import OpponentTracker

load_dotenv()
BASEURL = os.getenv("BASEURL")
API_KEY = os.getenv("APIKEY")
TABLE_ID = os.getenv("TABLEID")

if not BASEURL:
    raise RuntimeError("BASEURL not set")
if not API_KEY:
    raise RuntimeError("APIKEY not set")
if not TABLE_ID:
    raise RuntimeError("TABLEID not set")

WS_URL_TEMPLATE = BASEURL + "/ws?apiKey={apiKey}&table={table}&player={player}"


class SmartBot:
    def __init__(self):
        self.decision_engine = DecisionEngine()
        self.hand_evaluator = HandEvaluator()
        self.opponent_tracker = OpponentTracker()
        self.hand_count = 0

    def decide_action(self, game_view: Dict[str, Any]) -> Tuple[str, int]:
        state = game_view["state"]
        table = game_view["table"]
        my_seat = game_view["my_seat"]
        
        players = table.get("players") or []
        self_player = players[my_seat] if my_seat < len(players) else None
        
        if not self_player:
            return "FOLD", 0
        
        phase = state.get("phase", "WAITING")
        pot = state.get("pot", 0)
        current_bet = state.get("currentBet", 0)
        board = state.get("board") or []
        
        cards = self_player.get("cards") or []
        if len(cards) < 2:
            return "FOLD", 0
        
        our_cards = [f"{c['rank']}{c['suit'][0]}" for c in cards]
        community_cards = [f"{c['rank']}{c['suit'][0]}" for c in board]
        
        converted_players = []
        for i, p in enumerate(players):
            if p is None:
                continue
            converted_players.append({
                "id": p.get("id", f"Player{i}"),
                "chips": p.get("chips", 0),
                "bet": p.get("bet", 0),
                "folded": p.get("folded", False),
                "position": i,
                "cards": [(c["rank"], c["suit"][0]) for c in (p.get("cards") or [])] if i == my_seat else []
            })
        
        our_player = None
        for p in converted_players:
            if p["position"] == my_seat:
                our_player = p
                break
        
        if not our_player:
            return "FOLD", 0
        
        # Calculate hand strength
        hand_strength = self.hand_evaluator.evaluate_hand(our_cards, community_cards)
        
        # Determine position (relative to button)
        num_active = len([p for p in converted_players if not p["folded"]])
        dealer_pos = table.get("dealerIndex", 0)
        
        if num_active <= 2:
            position = "heads-up"
        else:
            # Calculate seats to act after us
            seats_after = 0
            for i in range(len(players)):
                if players[i] and not players[i].get("folded", False):
                    relative_pos = (i - dealer_pos) % len(players)
                    my_relative_pos = (my_seat - dealer_pos) % len(players)
                    if relative_pos > my_relative_pos:
                        seats_after += 1
            
            # Position based on how many act after us
            if seats_after >= num_active * 0.6:
                position = "early"
            elif seats_after >= num_active * 0.3:
                position = "middle"
            else:
                position = "late"
        
        # Get opponent profiles
        state_dict = {"phase": phase, "pot": pot, "currentPlayer": game_view.get("currentPlayer")}
        self.opponent_tracker.observe_state(state_dict, converted_players)
        all_profiles = self.opponent_tracker.get_opponent_profiles(converted_players)
        opponent_profiles = [p for p in all_profiles if p["id"] != our_player["id"]]
        
        # Calculate to_call
        our_bet = self_player.get("bet", 0)
        to_call = max(0, current_bet - our_bet)
        
        all_chip_stacks = [p["chips"] for p in converted_players]
        
        decision = self.decision_engine.decide(
            hand_cards=our_cards,
            community_cards=community_cards,
            hand_strength=hand_strength,
            phase=phase,
            pot=pot,
            to_call=to_call,
            our_chips=our_player["chips"],
            position=position,
            num_players=num_active,
            opponent_profiles=opponent_profiles,
            current_bet=current_bet,
            all_chip_stacks=all_chip_stacks,
            small_blind=5,
            big_blind=10
        )
        
        action = decision.get("action", "fold").upper()
        amount = decision.get("amount", 0)
        
        if action == "CHECK":
            action = "CALL"
            amount = 0
        elif action == "BET":
            action = "RAISE"
        
        if action not in ("CALL", "FOLD", "RAISE"):
            action = "FOLD"
            amount = 0
        
        if action != "RAISE":
            amount = 0
        else:
            # Convert to integer and validate raise amount
            amount = int(amount)
            min_raise = max(10, current_bet * 2)  # At least big blind or 2x current bet
            if amount < min_raise:
                amount = min_raise
            if amount > our_player["chips"]:
                amount = our_player["chips"]
        
        return action, amount


class PlayerClient:
    def __init__(self, player_id: str, bot: Optional[SmartBot] = None):
        self.player_id = player_id
        self.bot = bot
        self.ws: Optional[WebSocketApp] = None
        self.my_seat: Optional[int] = None
        self.lock = threading.Lock()

    def on_open(self, ws):
        print(f"[{self.player_id}] Connected to competition server")
        ws.send(json.dumps({"type": "join"}))

    def on_error(self, ws, error):
        print(f"[{self.player_id}] Error:", error)

    def on_close(self, ws, status_code, msg):
        print(f"[{self.player_id}] Connection closed:", status_code, msg)

    def on_message(self, ws, message: str):
        try:
            data = json.loads(message)
        except json.JSONDecodeError:
            return

        if data.get("type") != "state":
            print(f"[{self.player_id}] Message:", data)
            return

        state = data["state"]
        table = state["table"]
        to_act_idx = state["toActIdx"]
        phase = state["phase"]

        players = table.get("players") or []
        my_seat = None
        for i, p in enumerate(players):
            if p and p.get("id") == self.player_id:
                my_seat = i
                break
        
        # Show game status
        if phase not in ("WAITING",):
            pot = state.get("pot", 0)
            print(f"\n--- Hand #{state.get('handNumber', '?')} | {phase} | Pot: ${pot} ---")
            for i, p in enumerate(players):
                if p:
                    mark = " [YOU]" if i == my_seat else ""
                    status = " (folded)" if p.get("folded") else ""
                    print(f"  {p['id']}: ${p['chips']}{status}{mark}")
            print()

        with self.lock:
            self.my_seat = my_seat
        
        # Track opponent actions for all visible plays
        if self.bot and phase not in ("WAITING",):
            converted_players = []
            for i, p in enumerate(players):
                if p:
                    converted_players.append({
                        "id": p.get("id", f"Player{i}"),
                        "chips": p.get("chips", 0),
                        "bet": p.get("bet", 0),
                        "folded": p.get("folded", False),
                    })
            self.bot.opponent_tracker.observe_state(state, converted_players)

        if (self.bot and my_seat is not None and 
            to_act_idx == my_seat and 
            phase not in ("WAITING", "SHOWDOWN")):
            
            game_view = {
                "state": state,
                "table": table,
                "self_player": players[my_seat],
                "my_seat": my_seat,
            }

            try:
                action, amount = self.bot.decide_action(game_view)
                print(f"[{self.player_id}] Action: {action} {amount}")
                self.send_action(action, amount)
                
                # Track our own action
                pot = state.get("pot", 0)
                self.bot.opponent_tracker.record_action(
                    self.player_id, action.lower(), amount, phase, pot
                )
            except Exception as e:
                print(f"[{self.player_id}] Bot error:", e)
                import traceback
                traceback.print_exc()
                self.send_action("FOLD", 0)

    def send_action(self, action: str, amount: int = 0):
        if not self.ws or not self.ws.sock or not self.ws.sock.connected:
            return
        
        msg = {"type": "act", "action": action, "amount": amount}
        try:
            self.ws.send(json.dumps(msg))
        except Exception as e:
            print(f"[{self.player_id}] Send failed:", e)

    def run_ws(self):
        url = WS_URL_TEMPLATE.format(
            apiKey=API_KEY,
            table=TABLE_ID,
            player=self.player_id
        )
        print(f"[{self.player_id}] Connecting to {url}")

        self.ws = WebSocketApp(
            url,
            on_open=self.on_open,
            on_close=self.on_close,
            on_error=self.on_error,
            on_message=self.on_message,
        )

        sslopt = {"cert_reqs": ssl.CERT_NONE}
        self.ws.run_forever(sslopt=sslopt)


def main():
    if len(sys.argv) < 2:
        print("Usage: python competition_bot.py <playerName>")
        sys.exit(1)

    player_id = sys.argv[1]
    bot = SmartBot()
    client = PlayerClient(player_id, bot=bot)

    t_ws = threading.Thread(target=client.run_ws)
    t_ws.start()

    print(f"[{player_id}] Running bot. Press Ctrl+C to exit.")
    try:
        while True:
            time.sleep(1.0)
    except KeyboardInterrupt:
        print(f"[{player_id}] Exiting...")
        if client.ws:
            client.ws.close()


if __name__ == "__main__":
    main()
