# Official Tournament Rules - Texas Hold'em Bot Competition
**Date**: November 25, 2025  
**Battle Day**: TBD

## 🎯 Game Configuration

### Starting Conditions
- **Starting Chips**: 1000 per player
- **Deck**: One standard 52-card deck
- **Players**: 3+ bots per table

### Blinds Structure
- **Small Blind**: $5
- **Big Blind**: $10
- **Ante**: None (replaced by blinds)
- **Blind Progression**: TBD (may increase in later rounds)

### Position Assignment
- Position 0: Dealer (no blind)
- Position 1: Small Blind ($5)
- Position 2: Big Blind ($10)

## 💰 Betting Rules

### Bet Amounts
- **All bets must be whole dollar integers** (no cents)
- Minimum raise: Equal to the big blind ($10)
- Maximum raise: All-in (all remaining chips)

### Side Pots
- Implemented for fair all-in scenarios
- When a player goes all-in for less than current bet:
  - Side pot created for players with more chips
  - Main pot capped at all-in amount
  - Multiple side pots possible with multiple all-ins

### All-In Scenarios
- Player can always call all-in regardless of current bet
- Excess chips returned if over-betting
- Side pots calculated automatically

## ⏱️ Time Limits

### Action Timeout
- **10 seconds** per action
- If no response within 10 seconds:
  - **Default action**: Check (if possible) or Fold
  - Bot is **NOT** kicked out for single timeout
  - Multiple timeouts may affect performance stats

### Connection Issues
- Lost connection = **immediate removal** from game
- No state recovery for disconnected bots
- Bot must reconnect for future rounds

## 🚫 Elimination Rules

### Automatic Disconnection
- Bot **automatically disconnects** when chips < $10
- Cannot continue playing with insufficient chips
- Considered eliminated from tournament

### Game Continuation
- Game continues until only one bot has chips
- "Last bot standing" wins the tournament
- Multiple rounds may be played

## 📊 Logging Requirements

### Required Logs
All bots must log (for team analysis):
1. **Every action** (fold, call, raise, check, all-in)
2. **Hole cards** received each hand
3. **Community cards** revealed
4. **Decision rationale** (hand strength, equity estimates)
5. **Pot size** and chip counts at each decision
6. **Opponent actions** observed
7. **Showdown results** (winner, winning hand)

### Log Sharing
- Logs shared between rounds
- Teams can analyze and improve between tournament rounds
- Final tournament logs published for all teams

## 🤖 Bot Behavior

### Required Behavior
- Respond within 10 seconds
- Send valid action messages
- Maintain connection throughout game
- Log all decisions for analysis

### Prohibited Behavior
- **Intentional delays** to stretch game time
- **Exploiting timeouts** as strategy
- **Collusion** between team bots (if multiple bots per team)
- **Connection manipulation**

## 📡 Technical Details

### Communication Protocol
- **WebSocket** connection (ws://)
- **JSON** message format
- Connection string: `ws://[server]:[port]/ws?apiKey=[key]&table=[table]&player=[name]`

### Message Types
1. **join**: Initial connection
2. **state**: Game state update (your turn to act)
3. **action**: Your action response
4. **showdown**: Hand result
5. **error**: Server error message

### Testing
- Local testing server provided
- Test on localhost before GCP deployment
- README on GitHub explains connection setup

## 🏆 Tournament Format

### Qualification Rounds
- All bots play multiple rounds
- Best performers advance to finals
- Logs analyzed between rounds

### Final Tournament
- Top bots compete
- Single elimination or best-of-series (TBD)
- Winner determined by last bot standing

### Scoring Criteria
- **Primary**: Last bot standing (survival)
- **Secondary**: Total chip count (for tiebreakers)
- **Tertiary**: Hand win rate, aggression metrics

## ⚖️ Fair Play

### Allowed Strategies
- Any legal poker strategy
- Machine learning / AI models
- Statistical analysis
- Opponent modeling
- GTO or exploitative play

### Collaboration
- Teams can help each other with:
  - Side pot implementation
  - Blind structure implementation
  - Bug fixes in game engine
- Sharing strategies between teams is discouraged but not forbidden

## 📝 Updates and Changes

### Rule Changes
- Rules finalized as of Nov 25, 2025
- Any changes will be announced to all teams
- All teams get equal notice of rule updates

### Engine Updates
- Dina maintains the game engine
- Bug fixes shared immediately
- Feature additions announced in advance

---

**Questions?** Contact tournament organizers or check GitHub README for latest updates.
