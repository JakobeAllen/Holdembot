# Poker bot test server
import asyncio
import websockets
import json
import random
from hand_evaluator import HandEvaluator

class PokerTestServer:
    def __init__(self):
        self.clients = {}
        self.game_state = {
            'phase': 'preflop',
            'pot': 0,
            'community_cards': [],
            'current_bet': 0
        }

    def deal_cards(self, count=2, strong=False):
        """Deal 'count' cards. If strong=True, deal strong starting hand (e.g., AK, AA, KK)."""
        ranks = ['2', '3', '4', '5', '6', '7', '8', '9', 'T', 'J', 'Q', 'K', 'A']
        suits = ['h', 'd', 'c', 's']
        if strong:
            # Return AK suited or AA/KK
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
                # Extract player name from connection
                player_name = 'TestBot'
                self.clients[client_id] = {
                    'websocket': websocket,
                    'name': player_name,
                    'chips': 1000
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
        """Simulate poker hands with official rules"""
        # Official rules: 1000 starting chips
        player_chips = 1000
        opp1_chips = 1000
        opp2_chips = 1000
        
        for hand_num in range(1, 1001):
            print(f"\nHand #{hand_num}")
            print(f"\n🃏 Starting hand #{hand_num}")
            
            # Check if anyone is below 10 chips (official rule: auto-disconnect)
            if player_chips < 10:
                print(f"❌ {player_name} has {player_chips} chips (below 10) - disconnecting")
                break
            if opp1_chips < 10:
                print(f"❌ Opponent1 has {opp1_chips} chips (below 10) - removing from game")
                break
            if opp2_chips < 10:
                print(f"❌ Opponent2 has {opp2_chips} chips (below 10) - removing from game")
                break
            
            # Deal random cards to everyone (realistic competition)
            hole_cards = self.deal_cards(2, strong=False)
            opp1_cards = self.deal_cards(2)
            opp2_cards = self.deal_cards(2)
            
            # Official rules: Big blind = 10, Small blind = 5
            # Position 0 (dealer), Position 1 (small blind), Position 2 (big blind)
            small_blind = 5
            big_blind = 10
            
            # Deduct blinds
            opp1_chips -= small_blind  # Small blind
            opp2_chips -= big_blind    # Big blind
            pot = small_blind + big_blind
            
            print(f"💰 Blinds posted: SB={small_blind}, BB={big_blind}, Pot={pot}")

            # Send game state - preflop
            await websocket.send(json.dumps({
                'type': 'state',
                'hand': hand_num,
                'phase': 'PREFLOP',
                'pot': pot,
                'currentBet': big_blind,
                'cards': hole_cards,
                'communityCards': [],
                'currentPlayer': player_name,
                'players': [
                    {'id': player_name, 'chips': player_chips, 'bet': 0, 'folded': False, 'position': 0, 'cards': hole_cards},
                    {'id': 'Opponent1', 'chips': opp1_chips, 'bet': small_blind, 'folded': False, 'position': 1, 'cards': opp1_cards},
                    {'id': 'Opponent2', 'chips': opp2_chips, 'bet': big_blind, 'folded': False, 'position': 2, 'cards': opp2_cards}
                ]
            }))

            # Wait for bot action (official rule: 10 second timeout)
            try:
                action_msg = await asyncio.wait_for(websocket.recv(), timeout=10.0)
                action = json.loads(action_msg)
                print(f"🤖 Bot preflop action: {action}")
                bot_action = action.get('action', 'fold')
                bot_amount = action.get('amount', 0)
                
                # Update chips based on action
                if bot_action == 'fold':
                    print("Bot folded, opponents win pot")
                    # Split pot between remaining players
                    opp1_chips += pot // 2
                    opp2_chips += pot // 2
                    continue
                elif bot_action == 'call':
                    call_amount = big_blind
                    player_chips -= call_amount
                    pot += call_amount
                    print(f"Bot calls ${call_amount}, pot now ${pot}")
                elif bot_action == 'raise':
                    # Official rule: all bets must be integers
                    raise_amount = int(bot_amount)
                    player_chips -= raise_amount
                    pot += raise_amount
                    print(f"Bot raises to ${raise_amount}, pot now ${pot}")
            except asyncio.TimeoutError:
                # Official rule: timeout defaults to check/fold
                print("⏱️ Bot timeout - defaulting to fold (official rule)")
                opp1_chips += pot // 2
                opp2_chips += pot // 2
                continue

            # Track which players are still in the hand
            players_in_hand = {player_name: True, 'Opponent1': True, 'Opponent2': True}
            
            # Opponent personality types for varied play
            opponent_types = {
                'Opponent1': random.choice(['TAG', 'LAG', 'Fish', 'Rock']),  # Randomize each hand
                'Opponent2': random.choice(['TAG', 'LAG', 'Fish', 'Rock'])
            }
            
            # Smarter opponent decision logic with personality types
            def opponent_action(cards, phase, position, opponent_type, pot_odds=0.3):
                """
                TAG (Tight-Aggressive): plays few hands but aggressively
                LAG (Loose-Aggressive): plays many hands aggressively
                Fish (Weak): plays too many hands poorly
                Rock (Tight-Passive): only plays premium hands, calls too much
                """
                ranks = [c[0] for c in cards]
                
                # Evaluate hand strength
                premium = ranks.count('A') == 2 or ranks.count('K') == 2 or \
                          (ranks.count('Q') == 2) or \
                          ('A' in ranks and 'K' in ranks) or \
                          ('A' in ranks and 'Q' in ranks)
                
                strong = premium or ('K' in ranks and 'Q' in ranks) or \
                         ('A' in ranks and 'J' in ranks) or ranks.count('J') == 2
                
                medium = ('A' in ranks) or ('K' in ranks) or \
                         ranks.count('T') == 2 or ranks.count('9') == 2
                
                # Position awareness (late position = more aggressive)
                position_factor = 1.2 if position == 'late' else 1.0 if position == 'middle' else 0.8
                
                # Decision based on opponent type
                if opponent_type == 'TAG':
                    # Tight-Aggressive: only plays premium/strong hands, raises often
                    if premium:
                        return 'raise' if random.random() < 0.8 else 'call'
                    elif strong:
                        return random.choice(['raise', 'call', 'call'])
                    elif medium and position_factor > 1.0:
                        return 'call' if random.random() < 0.3 else 'fold'
                    else:
                        return 'fold'
                
                elif opponent_type == 'LAG':
                    # Loose-Aggressive: plays many hands, raises and bluffs frequently
                    if premium or strong:
                        return 'raise'
                    elif medium:
                        return random.choice(['raise', 'call', 'call'])
                    elif random.random() < 0.25 * position_factor:  # Bluff more in position
                        return 'raise'
                    else:
                        return random.choice(['call', 'fold', 'fold'])
                
                elif opponent_type == 'Fish':
                    # Weak player: calls too much, rarely raises, poor decisions
                    if premium:
                        return random.choice(['raise', 'call', 'call'])
                    elif strong or medium:
                        return 'call'
                    else:
                        return 'call' if random.random() < 0.4 else 'fold'
                
                else:  # Rock
                    # Tight-Passive: only plays premium hands, rarely raises
                    if premium:
                        return random.choice(['call', 'call', 'raise'])
                    elif strong and random.random() < 0.2:
                        return 'call'
                    else:
                        return 'fold'

            opp1_action = opponent_action(opp1_cards, 'PREFLOP', 'middle', opponent_types['Opponent1'])
            opp2_action = opponent_action(opp2_cards, 'PREFLOP', 'late', opponent_types['Opponent2'])
            if opp1_action == 'fold':
                players_in_hand['Opponent1'] = False
            if opp2_action == 'fold':
                players_in_hand['Opponent2'] = False
            print(f"Opponent1 ({opponent_types['Opponent1']}) preflop action: {opp1_action}")
            print(f"Opponent2 ({opponent_types['Opponent2']}) preflop action: {opp2_action}")
            
            # await asyncio.sleep(0.5)  # Removed for speed
            
            # Deal flop
            flop = self.deal_cards(3)
            await websocket.send(json.dumps({
                'type': 'state',
                'hand': hand_num,
                'phase': 'FLOP',
                'pot': pot,
                'currentBet': 0,
                'cards': hole_cards,
                'communityCards': flop,
                'currentPlayer': player_name,
                'players': [
                    {'id': player_name, 'chips': player_chips, 'bet': 0, 'folded': False, 'position': 0, 'cards': hole_cards},
                    {'id': 'Opponent1', 'chips': opp1_chips, 'bet': 0, 'folded': False, 'position': 1, 'cards': opp1_cards},
                    {'id': 'Opponent2', 'chips': opp2_chips, 'bet': 0, 'folded': False, 'position': 2, 'cards': opp2_cards}
                ]
            }))
            # Opponent actions on flop
            if players_in_hand['Opponent1']:
                opp1_action = opponent_action(opp1_cards, 'FLOP', 'middle', opponent_types['Opponent1'])
                if opp1_action == 'fold':
                    players_in_hand['Opponent1'] = False
                print(f"Opponent1 ({opponent_types['Opponent1']}) flop action: {opp1_action}")
            if players_in_hand['Opponent2']:
                opp2_action = opponent_action(opp2_cards, 'FLOP', 'late', opponent_types['Opponent2'])
                if opp2_action == 'fold':
                    players_in_hand['Opponent2'] = False
                print(f"Opponent2 ({opponent_types['Opponent2']}) flop action: {opp2_action}")
            
            try:
                action_msg = await asyncio.wait_for(websocket.recv(), timeout=10.0)
                action = json.loads(action_msg)
                print(f"🤖 Bot flop action: {action}")
            except asyncio.TimeoutError:
                print("⏱️ Bot took too long")
            
            # await asyncio.sleep(0.5)  # Removed for speed
            
            # Deal turn
            turn = self.deal_cards(1)
            await websocket.send(json.dumps({
                'type': 'state',
                'hand': hand_num,
                'phase': 'TURN',
                'pot': pot,
                'currentBet': 0,
                'cards': hole_cards,
                'communityCards': flop + turn,
                'currentPlayer': player_name,
                'players': [
                    {'id': player_name, 'chips': player_chips, 'bet': 0, 'folded': False, 'position': 0, 'cards': hole_cards},
                    {'id': 'Opponent1', 'chips': opp1_chips, 'bet': 0, 'folded': False, 'position': 1, 'cards': opp1_cards},
                    {'id': 'Opponent2', 'chips': opp2_chips, 'bet': 0, 'folded': False, 'position': 2, 'cards': opp2_cards}
                ]
            }))
            # Opponent actions on turn
            if players_in_hand['Opponent1']:
                opp1_action = opponent_action(opp1_cards, 'TURN', 'middle', opponent_types['Opponent1'])
                if opp1_action == 'fold':
                    players_in_hand['Opponent1'] = False
                print(f"Opponent1 ({opponent_types['Opponent1']}) turn action: {opp1_action}")
            if players_in_hand['Opponent2']:
                opp2_action = opponent_action(opp2_cards, 'TURN', 'late', opponent_types['Opponent2'])
                if opp2_action == 'fold':
                    players_in_hand['Opponent2'] = False
                print(f"Opponent2 ({opponent_types['Opponent2']}) turn action: {opp2_action}")
            
            try:
                action_msg = await asyncio.wait_for(websocket.recv(), timeout=10.0)
                action = json.loads(action_msg)
                print(f"🤖 Bot turn action: {action}")
            except asyncio.TimeoutError:
                print("⏱️ Bot took too long")
            
            # await asyncio.sleep(0.5)  # Removed for speed
            
            # Deal river
            river = self.deal_cards(1)
            await websocket.send(json.dumps({
                'type': 'state',
                'hand': hand_num,
                'phase': 'RIVER',
                'pot': pot,
                'currentBet': 0,
                'cards': hole_cards,
                'communityCards': flop + turn + river,
                'currentPlayer': player_name,
                'players': [
                    {'id': player_name, 'chips': player_chips, 'bet': 0, 'folded': False, 'position': 0, 'cards': hole_cards},
                    {'id': 'Opponent1', 'chips': opp1_chips, 'bet': 0, 'folded': False, 'position': 1, 'cards': opp1_cards},
                    {'id': 'Opponent2', 'chips': opp2_chips, 'bet': 0, 'folded': False, 'position': 2, 'cards': opp2_cards}
                ]
            }))
            # Opponent actions on river
            if players_in_hand['Opponent1']:
                opp1_action = opponent_action(opp1_cards, 'RIVER', 'middle', opponent_types['Opponent1'])
                if opp1_action == 'fold':
                    players_in_hand['Opponent1'] = False
                print(f"Opponent1 ({opponent_types['Opponent1']}) river action: {opp1_action}")
            if players_in_hand['Opponent2']:
                opp2_action = opponent_action(opp2_cards, 'RIVER', 'late', opponent_types['Opponent2'])
                if opp2_action == 'fold':
                    players_in_hand['Opponent2'] = False
                print(f"Opponent2 ({opponent_types['Opponent2']}) river action: {opp2_action}")
            
            try:
                action_msg = await asyncio.wait_for(websocket.recv(), timeout=10.0)
                action = json.loads(action_msg)
                print(f"🤖 Bot river action: {action}")
            except asyncio.TimeoutError:
                print("⏱️ Bot took too long")
            
            # await asyncio.sleep(0.5)  # Removed for speed
            
            # Showdown - Evaluate hands
            final_board = flop + turn + river
            print(f"🎴 Final board: {final_board}")
            
            # Determine winner based on hand evaluation
            evaluator = HandEvaluator()
            active_players = []
            
            if players_in_hand[player_name]:
                bot_strength = evaluator.evaluate_hand(hole_cards, final_board)
                active_players.append((player_name, hole_cards, bot_strength['strength']))
                print(f"🃏 {player_name} cards: {hole_cards} - Strength: {bot_strength['strength']:.3f} ({bot_strength['hand_type']})")
            
            if players_in_hand['Opponent1']:
                opp1_strength = evaluator.evaluate_hand(opp1_cards, final_board)
                active_players.append(('Opponent1', opp1_cards, opp1_strength['strength']))
                print(f"🃏 Opponent1 cards: {opp1_cards} - Strength: {opp1_strength['strength']:.3f} ({opp1_strength['hand_type']})")
            
            if players_in_hand['Opponent2']:
                opp2_strength = evaluator.evaluate_hand(opp2_cards, final_board)
                active_players.append(('Opponent2', opp2_cards, opp2_strength['strength']))
                print(f"🃏 Opponent2 cards: {opp2_cards} - Strength: {opp2_strength['strength']:.3f} ({opp2_strength['hand_type']})")
            
            # Find winner (highest strength)
            if active_players:
                winner_name, winner_cards, winner_strength = max(active_players, key=lambda x: x[2])
                winner_hand_info = evaluator.evaluate_hand(winner_cards, final_board)
                print(f"🏆 {winner_name} WINS ${pot}!")
                
                # Update chip counts - winner gets the pot
                if winner_name == player_name:
                    player_chips += pot
                elif winner_name == 'Opponent1':
                    opp1_chips += pot
                elif winner_name == 'Opponent2':
                    opp2_chips += pot
            else:
                # Everyone folded (shouldn't happen)
                winner_name = player_name
                winner_hand_info = {'hand_type': 'Default Win'}
                player_chips += pot
            
            await websocket.send(json.dumps({
                'type': 'showdown',
                'winner': winner_name,
                'pot': pot,
                'winning_hand': winner_hand_info.get('hand_type', 'Best Hand'),
                'board': final_board,
                'player_cards': hole_cards,
                'opponent_types': {
                    player_name: 'Bot',
                    'Opponent1': opponent_types['Opponent1'],
                    'Opponent2': opponent_types['Opponent2']
                }
            }))
            
            print(f"✅ Hand #{hand_num} complete")
            print(f"💰 Chip counts: {player_name}={player_chips}, Opp1={opp1_chips}, Opp2={opp2_chips}\n")
            # await asyncio.sleep(1)  # Removed for speed
        
        print(f"\n🎉 Test session complete for {player_name}")

async def main():
    server = PokerTestServer()
    
    print("=" * 50)
    print("🎰  Poker Test Server  🎰")
    print("=" * 50)
    print("\nServer starting on ws://localhost:8080")
    print("Waiting for bot connections...\n")
    
    async with websockets.serve(server.handle_client, "localhost", 8080):
        await asyncio.Future()  # Run forever

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\n👋 Server stopped")
