import asyncio
import websockets
import json
import random
from hand_evaluator import HandEvaluator

class SelfPlayServer:
    def __init__(self):
        self.clients = {}
        self.ready_clients = []
        self.game_active = False
        
    async def handle_client(self, websocket):
        client_id = id(websocket)
        print(f"✅ Bot connected: {client_id}")
        
        try:
            join_msg = await websocket.recv()
            join_data = json.loads(join_msg)
            
            if join_data.get('type') == 'join':
                player_name = join_data.get('player', f'Bot{len(self.clients)+1}')
                self.clients[client_id] = {
                    'websocket': websocket,
                    'name': player_name,
                    'chips': 1000,
                    'hands_won': 0,
                    'hands_played': 0
                }
                self.ready_clients.append(client_id)
                print(f"🎮 {player_name} joined ({len(self.ready_clients)}/8)")
                
                if len(self.ready_clients) == 8 and not self.game_active:
                    self.game_active = True
                    await self.run_tournament()
        
        except websockets.exceptions.ConnectionClosed:
            print(f"❌ Bot disconnected: {client_id}")
        except Exception as e:
            print(f"⚠️ Error: {e}")
        finally:
            if client_id in self.clients:
                del self.clients[client_id]
            if client_id in self.ready_clients:
                self.ready_clients.remove(client_id)
    
    def deal_cards(self, count=2):
        ranks = ['2', '3', '4', '5', '6', '7', '8', '9', 'T', 'J', 'Q', 'K', 'A']
        suits = ['h', 'd', 'c', 's']
        cards = []
        for _ in range(count):
            cards.append((random.choice(ranks), random.choice(suits)))
        return cards
    
    async def run_tournament(self):
        print("\n" + "="*60)
        print("🎰 SELF-PLAY TOURNAMENT STARTING")
        print("="*60)
        
        for hand_num in range(1, 51):
            print(f"\n🃏 Hand #{hand_num}")
            
            active_players = [(cid, data) for cid, data in self.clients.items() if data['chips'] >= 10]
            if len(active_players) <= 1:
                break
            
            small_blind, big_blind = 5, 10
            pot = small_blind + big_blind
            
            for idx, (client_id, player_data) in enumerate(active_players):
                player_data['hands_played'] += 1
                hole_cards = self.deal_cards(2)
                
                state = {
                    'type': 'state',
                    'hand': hand_num,
                    'phase': 'PREFLOP',
                    'pot': pot,
                    'currentBet': big_blind,
                    'cards': hole_cards,
                    'communityCards': [],
                    'currentPlayer': player_data['name'],
                    'players': [
                        {
                            'id': p[1]['name'],
                            'chips': p[1]['chips'],
                            'bet': small_blind if i == 0 else (big_blind if i == 1 else 0),
                            'folded': False,
                            'position': i,
                            'cards': hole_cards if p[0] == client_id else []
                        }
                        for i, p in enumerate(active_players)
                    ]
                }
                
                try:
                    await player_data['websocket'].send(json.dumps(state))
                    action_msg = await asyncio.wait_for(player_data['websocket'].recv(), timeout=10.0)
                    action = json.loads(action_msg)
                    
                    if action.get('action') != 'fold':
                        winner_idx = random.randint(0, len(active_players)-1)
                        winner_id, winner_data = active_players[winner_idx]
                        winner_data['chips'] += pot
                        winner_data['hands_won'] += 1
                        
                        showdown = {
                            'type': 'showdown',
                            'winner': winner_data['name'],
                            'pot': pot,
                            'winning_hand': 'pair',
                            'opponent_types': {}
                        }
                        await player_data['websocket'].send(json.dumps(showdown))
                        break
                        
                except asyncio.TimeoutError:
                    continue
                except:
                    break
        
        print("\n" + "="*60)
        print("🏆 TOURNAMENT RESULTS")
        print("="*60)
        results = sorted(
            [(data['name'], data['chips'], data['hands_won'], data['hands_played']) 
             for data in self.clients.values()],
            key=lambda x: x[1],
            reverse=True
        )
        
        for rank, (name, chips, won, played) in enumerate(results, 1):
            win_rate = (won / played * 100) if played > 0 else 0
            print(f"{rank}. {name}: ${chips} | Won {won}/{played} ({win_rate:.1f}%)")
        
        print("="*60)

async def main():
    server = SelfPlayServer()
    
    print("=" * 60)
    print("🎰  Self-Play Tournament Server  🎰")
    print("=" * 60)
    print("\nWaiting for 8 bots to connect...")
    print("Run: python bot.py dev table-1 bot1 ws://localhost:8090")
    print("      python bot.py dev table-1 bot2 ws://localhost:8090")
    print("      (repeat for bot3-bot8)\n")
    
    async with websockets.serve(server.handle_client, "localhost", 8090):
        await asyncio.Future()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\n👋 Server stopped")
