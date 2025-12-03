import asyncio
import websockets
import json
import random
from hand_evaluator import HandEvaluator

class PokerTestServer:
    def __init__(self, force_opponent_type=None, starting_chips=1000):
        self.clients = {}
        self.game_state = {
            'phase': 'preflop',
            'pot': 0,
            'community_cards': [],
            'current_bet': 0
        }
        self.force_opponent_type = force_opponent_type
        self.starting_chips = starting_chips

    def deal_cards(self, count=2, strong=False):
        ranks = ['2', '3', '4', '5', '6', '7', '8', '9', 'T', 'J', 'Q', 'K', 'A']
        suits = ['h', 'd', 'c', 's']
        if strong:
            strong_hands = [ ['A', 'K'], ['A', 'A'], ['K', 'K'] ]
            hand = random.choice(strong_hands)
            cards = [ (hand[0], random.choice(suits)), (hand[1], random.choice(suits)) ]
        else:
            cards = []
            for _ in range(count):
                rank = random.choice(ranks)
                suit = random.choice(suits)
                cards.append( (rank, suit) )
        return cards
    
    async def handle_client(self, websocket):
        client_id = id(websocket)
        print(f"New client: {client_id}")
        print(f"✅ New client connected: {client_id}")

        try:
            # Wait for join message
            join_msg = await websocket.recv()
            join_data = json.loads(join_msg)

            if join_data.get('type') == 'join':
                player_name = join_data.get('player', 'TestBot')
                print(f"[DEBUG] Received join message: {join_data}")
                print(f"[DEBUG] Extracted player_name: {player_name}")
                self.clients[client_id] = {
                    'websocket': websocket,
                    'name': player_name,
                    'chips': self.starting_chips
                }

                print(f"🎮 Player joined: {player_name}")

                # Start game simulation
                await self.simulate_game(websocket, client_id, player_name)

        except websockets.exceptions.ConnectionClosed:
            print(f"❌ Client disconnected: {client_id}")
        except Exception as e:
            print(f"⚠️ Error handling client: {e}")
        finally:
            if client_id in self.clients:
                del self.clients[client_id]
    
    async def simulate_game(self, websocket, client_id, player_name):
        player_chips = self.starting_chips
        opponent_chips = [self.starting_chips] * 7
        
        for hand_num in range(1, 1001):
            print(f"\nHand #{hand_num}")
            print(f"\n🃏 Starting hand #{hand_num}")
            
            if player_chips < 10:
                print(f"❌ {player_name} has {player_chips} chips (below 10) - disconnecting")
                break
            
            active_opponents = [i for i, chips in enumerate(opponent_chips) if chips >= 10]
            if len(active_opponents) == 0:
                print(f"🏆 {player_name} WINS THE TOURNAMENT!")
                break
            
            hole_cards = self.deal_cards(2, strong=False)
            opponent_cards = [self.deal_cards(2) for _ in range(7)]
            
            small_blind = 5
            big_blind = 10
            
            # Cap blind deductions to prevent negative chips
            sb_amount = min(small_blind, max(0, opponent_chips[0]))
            bb_amount = min(big_blind, max(0, opponent_chips[1]))
            opponent_chips[0] -= sb_amount
            opponent_chips[1] -= bb_amount
            pot = sb_amount + bb_amount
            
            print(f"💰 Blinds posted: SB={small_blind}, BB={big_blind}, Pot={pot}")

            players_list = [{'id': player_name, 'chips': player_chips, 'bet': 0, 'folded': False, 'position': 0, 'cards': hole_cards}]
            for i in range(7):
                players_list.append({
                    'id': f'Opponent{i+1}',
                    'chips': opponent_chips[i],
                    'bet': small_blind if i == 0 else (big_blind if i == 1 else 0),
                    'folded': False,
                    'position': i+1,
                    'cards': opponent_cards[i]
                })

            await websocket.send(json.dumps({
                'type': 'state',
                'hand': hand_num,
                'phase': 'PREFLOP',
                'pot': pot,
                'currentBet': big_blind,
                'cards': hole_cards,
                'communityCards': [],
                'currentPlayer': player_name,
                'players': players_list
            }))

            try:
                action_msg = await asyncio.wait_for(websocket.recv(), timeout=10.0)
                action = json.loads(action_msg)
                print(f"🤖 Bot preflop action: {action}")
                bot_action = action.get('action', 'fold')
                bot_amount = action.get('amount', 0)
                
                if bot_action == 'fold':
                    print("Bot folded, opponents win pot")
                    share = pot // len(active_opponents)
                    for i in active_opponents:
                        opponent_chips[i] += share
                    continue
                elif bot_action == 'call':
                    call_amount = big_blind
                    player_chips -= call_amount
                    pot += call_amount
                    print(f"Bot calls ${call_amount}, pot now ${pot}")
                elif bot_action == 'raise':
                    raise_amount = int(bot_amount)
                    player_chips -= raise_amount
                    pot += raise_amount
                    print(f"Bot raises to ${raise_amount}, pot now ${pot}")
            except asyncio.TimeoutError:
                print("⏱️ Bot timeout - defaulting to fold")
                share = pot // len(active_opponents)
                for i in active_opponents:
                    opponent_chips[i] += share
                continue

            players_in_hand = {player_name: True}
            for i in range(7):
                players_in_hand[f'Opponent{i+1}'] = True
            
            opponent_types = {}
            for i in range(7):
                if self.force_opponent_type:
                    opponent_types[f'Opponent{i+1}'] = self.force_opponent_type
                else:
                    opponent_types[f'Opponent{i+1}'] = random.choice(['TAG', 'LAG', 'Fish', 'Rock'])
            
            # Smarter opponent decision logic with personality types
            def opponent_action(cards, phase, position, opponent_type, pot_odds=0.3):
                """
                TAG (Tight-Aggressive): plays few hands but aggressively
                LAG (Loose-Aggressive): plays many hands aggressively
                Fish (Weak): plays too many hands poorly
                Rock (Tight-Passive): only plays premium hands, calls too much
                """
                ranks = [c[0] for c in cards]
                
                premium = ranks.count('A') == 2 or ranks.count('K') == 2 or \
                          (ranks.count('Q') == 2) or \
                          ('A' in ranks and 'K' in ranks) or \
                          ('A' in ranks and 'Q' in ranks)
                
                strong = premium or ('K' in ranks and 'Q' in ranks) or \
                         ('A' in ranks and 'J' in ranks) or ranks.count('J') == 2
                
                medium = ('A' in ranks) or ('K' in ranks) or \
                         ranks.count('T') == 2 or ranks.count('9') == 2
                
                position_factor = 1.2 if position == 'late' else 1.0 if position == 'middle' else 0.8
                
                if opponent_type == 'TAG':
                    if premium:
                        return 'raise' if random.random() < 0.8 else 'call'
                    elif strong:
                        return random.choice(['raise', 'call', 'call'])
                    elif medium and position_factor > 1.0:
                        return 'call' if random.random() < 0.3 else 'fold'
                    else:
                        return 'fold'
                
                elif opponent_type == 'LAG':
                    if premium or strong:
                        return 'raise'
                    elif medium:
                        return random.choice(['raise', 'call', 'call'])
                    elif random.random() < 0.25 * position_factor:
                        return 'raise'
                    else:
                        return random.choice(['call', 'fold', 'fold'])
                
                elif opponent_type == 'Fish':
                    if premium:
                        return random.choice(['raise', 'call', 'call'])
                    elif strong or medium:
                        return 'call'
                    else:
                        return 'call' if random.random() < 0.4 else 'fold'
                
                else:
                    if premium:
                        return random.choice(['call', 'call', 'raise'])
                    elif strong and random.random() < 0.2:
                        return 'call'
                    else:
                        return 'fold'

            for i in range(7):
                pos = 'early' if i < 3 else ('middle' if i < 5 else 'late')
                opp_action = opponent_action(opponent_cards[i], 'PREFLOP', pos, opponent_types[f'Opponent{i+1}'])
                if opp_action == 'fold':
                    players_in_hand[f'Opponent{i+1}'] = False
                print(f"Opponent{i+1} ({opponent_types[f'Opponent{i+1}']}) preflop: {opp_action}")
            
            flop = self.deal_cards(3)
            
            players_list = [{'id': player_name, 'chips': player_chips, 'bet': 0, 'folded': False, 'position': 0, 'cards': hole_cards}]
            for i in range(7):
                players_list.append({
                    'id': f'Opponent{i+1}',
                    'chips': opponent_chips[i],
                    'bet': 0,
                    'folded': not players_in_hand[f'Opponent{i+1}'],
                    'position': i+1,
                    'cards': opponent_cards[i]
                })
            
            await websocket.send(json.dumps({
                'type': 'state',
                'hand': hand_num,
                'phase': 'FLOP',
                'pot': pot,
                'currentBet': 0,
                'cards': hole_cards,
                'communityCards': flop,
                'currentPlayer': player_name,
                'players': players_list
            }))
            
            for i in range(7):
                if players_in_hand[f'Opponent{i+1}']:
                    pos = 'early' if i < 3 else ('middle' if i < 5 else 'late')
                    opp_action = opponent_action(opponent_cards[i], 'FLOP', pos, opponent_types[f'Opponent{i+1}'])
                    if opp_action == 'fold':
                        players_in_hand[f'Opponent{i+1}'] = False
                    print(f"Opponent{i+1} ({opponent_types[f'Opponent{i+1}']}) flop: {opp_action}")
            
            try:
                action_msg = await asyncio.wait_for(websocket.recv(), timeout=10.0)
                action = json.loads(action_msg)
                print(f"🤖 Bot flop action: {action}")
            except asyncio.TimeoutError:
                print("⏱️ Bot took too long")
            
            turn = self.deal_cards(1)
            
            players_list = [{'id': player_name, 'chips': player_chips, 'bet': 0, 'folded': False, 'position': 0, 'cards': hole_cards}]
            for i in range(7):
                players_list.append({
                    'id': f'Opponent{i+1}',
                    'chips': opponent_chips[i],
                    'bet': 0,
                    'folded': not players_in_hand[f'Opponent{i+1}'],
                    'position': i+1,
                    'cards': opponent_cards[i]
                })
            
            await websocket.send(json.dumps({
                'type': 'state',
                'hand': hand_num,
                'phase': 'TURN',
                'pot': pot,
                'currentBet': 0,
                'cards': hole_cards,
                'communityCards': flop + turn,
                'currentPlayer': player_name,
                'players': players_list
            }))
            
            for i in range(7):
                if players_in_hand[f'Opponent{i+1}']:
                    pos = 'early' if i < 3 else ('middle' if i < 5 else 'late')
                    opp_action = opponent_action(opponent_cards[i], 'TURN', pos, opponent_types[f'Opponent{i+1}'])
                    if opp_action == 'fold':
                        players_in_hand[f'Opponent{i+1}'] = False
                    print(f"Opponent{i+1} ({opponent_types[f'Opponent{i+1}']}) turn: {opp_action}")
            
            try:
                action_msg = await asyncio.wait_for(websocket.recv(), timeout=10.0)
                action = json.loads(action_msg)
                print(f"🤖 Bot turn action: {action}")
            except asyncio.TimeoutError:
                print("⏱️ Bot took too long")
            
            river = self.deal_cards(1)
            
            players_list = [{'id': player_name, 'chips': player_chips, 'bet': 0, 'folded': False, 'position': 0, 'cards': hole_cards}]
            for i in range(7):
                players_list.append({
                    'id': f'Opponent{i+1}',
                    'chips': opponent_chips[i],
                    'bet': 0,
                    'folded': not players_in_hand[f'Opponent{i+1}'],
                    'position': i+1,
                    'cards': opponent_cards[i]
                })
            
            await websocket.send(json.dumps({
                'type': 'state',
                'hand': hand_num,
                'phase': 'RIVER',
                'pot': pot,
                'currentBet': 0,
                'cards': hole_cards,
                'communityCards': flop + turn + river,
                'currentPlayer': player_name,
                'players': players_list
            }))
            
            for i in range(7):
                if players_in_hand[f'Opponent{i+1}']:
                    pos = 'early' if i < 3 else ('middle' if i < 5 else 'late')
                    opp_action = opponent_action(opponent_cards[i], 'RIVER', pos, opponent_types[f'Opponent{i+1}'])
                    if opp_action == 'fold':
                        players_in_hand[f'Opponent{i+1}'] = False
                    print(f"Opponent{i+1} ({opponent_types[f'Opponent{i+1}']}) river: {opp_action}")
            
            try:
                action_msg = await asyncio.wait_for(websocket.recv(), timeout=10.0)
                action = json.loads(action_msg)
                print(f"🤖 Bot river action: {action}")
            except asyncio.TimeoutError:
                print("⏱️ Bot took too long")
            
            final_board = flop + turn + river
            print(f"🎴 Final board: {final_board}")
            
            evaluator = HandEvaluator()
            active_players = []
            
            if players_in_hand[player_name]:
                bot_strength = evaluator.evaluate_hand(hole_cards, final_board)
                active_players.append((player_name, hole_cards, bot_strength['strength']))
                print(f"🃏 {player_name} cards: {hole_cards} - Strength: {bot_strength['strength']:.3f} ({bot_strength['hand_type']})")
            
            for i in range(7):
                if players_in_hand[f'Opponent{i+1}']:
                    opp_strength = evaluator.evaluate_hand(opponent_cards[i], final_board)
                    active_players.append((f'Opponent{i+1}', opponent_cards[i], opp_strength['strength']))
                    print(f"🃏 Opponent{i+1} cards: {opponent_cards[i]} - Strength: {opp_strength['strength']:.3f} ({opp_strength['hand_type']})")
            
            if active_players:
                winner_name, winner_cards, winner_strength = max(active_players, key=lambda x: x[2])
                winner_hand_info = evaluator.evaluate_hand(winner_cards, final_board)
                print(f"🏆 {winner_name} WINS ${pot}!")
                
                if winner_name == player_name:
                    player_chips += pot
                else:
                    for i in range(7):
                        if winner_name == f'Opponent{i+1}':
                            opponent_chips[i] += pot
                            break
            else:
                winner_name = player_name
                winner_hand_info = {'hand_type': 'Default Win'}
                player_chips += pot
            
            opponent_types_dict = {player_name: 'Bot'}
            for i in range(7):
                opponent_types_dict[f'Opponent{i+1}'] = opponent_types[f'Opponent{i+1}']
            
            await websocket.send(json.dumps({
                'type': 'showdown',
                'winner': winner_name,
                'pot': pot,
                'winning_hand': winner_hand_info.get('hand_type', 'Best Hand'),
                'board': final_board,
                'player_cards': hole_cards,
                'opponent_types': opponent_types_dict
            }))
            
            print(f"✅ Hand #{hand_num} complete")
            chip_status = f"{player_name}={player_chips}"
            for i in range(7):
                chip_status += f", Opp{i+1}={opponent_chips[i]}"
            print(f"💰 Chip counts: {chip_status}\n")
            # await asyncio.sleep(1)  # Removed for speed
        
        print(f"\n🎉 Test session complete for {player_name}")

async def main():
    import sys
    force_type = None
    starting_chips = 1000
    
    if len(sys.argv) > 1:
        if sys.argv[1] in ['TAG', 'LAG', 'Fish', 'Rock']:
            force_type = sys.argv[1]
            print(f"🎯 Forcing all opponents to: {force_type}")
    
    if len(sys.argv) > 2:
        try:
            starting_chips = int(sys.argv[2])
            print(f"💰 Starting chips: {starting_chips}")
        except:
            pass
    
    server = PokerTestServer(force_opponent_type=force_type, starting_chips=starting_chips)
    
    print("=" * 50)
    print("🎰  Poker Test Server  🎰")
    print("=" * 50)
    print(f"\nServer starting on ws://localhost:8080")
    if force_type:
        print(f"All opponents forced to: {force_type}")
    if starting_chips != 1000:
        print(f"Starting chips: {starting_chips}")
    print("Waiting for bot connections...\n")
    
    async with websockets.serve(server.handle_client, "localhost", 8080):
        await asyncio.Future()  # Run forever

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\n👋 Server stopped")
