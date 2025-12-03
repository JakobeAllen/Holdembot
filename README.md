# 🃏 Texas Hold'em Poker Bot

A smart poker bot that plays Texas Hold'em tournaments. It makes decisions based on hand strength, position, opponent behavior, and tournament strategy.

## What This Bot Does

The bot automatically plays poker by:
- Reading cards and game state from the server
- Calculating hand strength and win probability using Monte Carlo simulation (500 iterations)
- Adjusting strategy based on position at the table (early, middle, late)
- Tracking opponent playing styles (Tight-Aggressive, Loose-Aggressive, Fish, Rock)
- Making decisions to fold, call, or raise
- Managing chip stack for tournament survival

### Strategy & Theory

The bot uses these poker concepts to make smart decisions:

**ICM (Independent Chip Model)**: Calculates your tournament life value, not just chip value. Plays safer when survival matters more than chip accumulation.

**SPR (Stack-to-Pot Ratio)**: Decides how committed you are to a hand. Low SPR means you're pot-committed, high SPR means you can fold strong hands.

**M-Ratio (Harrington's M)**: Measures how many rounds you can survive with blinds. Changes strategy based on:
- Green zone (M > 20): Play patient
- Yellow zone (M 10-20): Play standard
- Orange zone (M 6-10): Play aggressive  
- Red zone (M < 6): Push or fold only

**Position-Based Ranges**: Opens different hands based on your position. Plays tighter when acting first, looser when acting last (button).

**Exploitative Adjustments**: Adapts to opponent types:
- Against tight players: Steals more, bluffs more
- Against loose players: Value bets bigger, bluffs less

## Competition Rules

The bot follows these tournament rules:
- **Starting chips**: 1000 per player
- **Blinds**: Small blind $5, Big blind $10
- **Betting**: Whole dollar amounts only (no cents)
- **Time limit**: 10 seconds per action (or you fold automatically)
- **Elimination**: You're out when chips go below 10
- **Winner**: Last bot with chips wins

## Setup

### Requirements
- Python 3.7 or higher
- Windows (PowerShell)

### Install
```powershell
pip install -r requirements.txt
```

## How to Run Locally (Testing)

Use this to test your bot against fake opponents on your computer.

### What the Test Server Does

The test server simulates a 3-player poker game with:
- **2 AI opponents** that change personality each hand
- **4 opponent types**:
  - **TAG (Tight-Aggressive)**: Plays few hands but bets big when they do
  - **LAG (Loose-Aggressive)**: Plays many hands and bluffs often
  - **Fish (Weak)**: Calls too much, plays bad hands
  - **Rock (Tight-Passive)**: Only plays premium hands, rarely raises
- **Random hand dealing**: Everyone gets random cards (realistic competition)
- **Full hand progression**: Plays preflop, flop, turn, and river
- **Accurate hand evaluation**: Determines winner at showdown

This gives you realistic practice against different playing styles.

### Running the Test

**Step 1:** Open a terminal and start the test server
```powershell
python test_server.py
```

**Step 2:** Open another terminal and start the bot
```powershell
python bot.py dev table-1 TestBot ws://localhost:8080
```

**Step 3:** Let it run for 50+ hands (2-3 minutes), then press **Ctrl+C** to see results

The bot will show you:
- How many hands you won
- Total profit/loss
- Win rate percentage
- Performance against each opponent type

**Note**: The test server runs forever until you stop it. Let it run for at least 50 hands (2-3 minutes) to see meaningful results. Press **Ctrl+C** anytime to stop and see your stats.

## How to Run in Competition (Docker)

Use this to connect your bot to the real competition server.

### Option 1: Using Docker

**Step 1:** Build your bot image
```powershell
docker build -t my-poker-bot .
```

**Step 2:** Run your bot (replace with real server details)
```powershell
docker run --rm `
  -e API_KEY=your_api_key `
  -e TABLE=table-1 `
  -e PLAYER=YourBotName `
  -e SERVER_URL=ws://competition-server-url:8080 `
  my-poker-bot
```

### Option 2: Using Python Directly

If you don't have Docker, run this instead:
```powershell
python bot.py your_api_key table-1 YourBotName ws://competition-server-url:8080
```

## Advanced Testing

### Scenario Testing (vs Specific Opponent Types)

Test how your bot performs against specific opponent styles:

```powershell
# Test vs all Rock opponents (30 hands)
.\test_scenario.ps1
```

This runs 4 scenarios:
- vs Rock (tight-passive)
- vs LAG (loose-aggressive)
- vs Fish (weak-passive)
- vs TAG (tight-aggressive)

### Stack Size Testing (M-Ratio Zones)

Test how your bot handles different stack sizes:

```powershell
# Test with short and deep stacks (30 hands each)
.\test_stacks.ps1
```

This tests:
- 500 chips (M=33.3, GREEN zone)
- 2000 chips (M=133.3, GREEN+ zone)

### Range Analysis

See which hands your bot is folding too often:

```powershell
# Run bot for 100+ hands
python bot.py dev table-1 TestBot ws://localhost:8080

# Bot will print range analysis showing:
# - Fold % by position (early/middle/late)
# - Top 10 hands folded most often
```

Example output:
```
📊 RANGE ANALYSIS (After 120 hands)
Early Position: 85% fold (tight)
Middle Position: 72% fold (standard)
Late Position: 58% fold (aggressive)

Top Folds:
1. AJs (late) - 67% folded
2. KTs (late) - 71% folded
3. QJs (middle) - 64% folded
```

### Self-Play Testing

Test for exploitable patterns by running 8 bot copies:

```powershell
# Terminal 1: Start self-play server
python test_selfplay.py

# Terminal 2-9: Start 8 bots
python bot.py dev table-1 bot1 ws://localhost:8090
python bot.py dev table-1 bot2 ws://localhost:8090
python bot.py dev table-1 bot3 ws://localhost:8090
python bot.py dev table-1 bot4 ws://localhost:8090
python bot.py dev table-1 bot5 ws://localhost:8090
python bot.py dev table-1 bot6 ws://localhost:8090
python bot.py dev table-1 bot7 ws://localhost:8090
python bot.py dev table-1 bot8 ws://localhost:8090
```

After 50 hands, server shows which bot copy won most. If one dominates, you have exploitable patterns.

## Bot Performance

Based on testing, this bot achieves:
- **Win Rate**: 72% against mixed opponents (TAG/LAG/Fish/Rock)
- **ROI**: -2.5% (improving from -10%)
- **Estimated Win Probability**: 19-31% in 8-player tournament
- **Aggression Factor**: 1.2 (balanced)
- **Best Against**: Tight opponents (Rock, TAG)
- **Weakness**: Struggles against loose-aggressive players

The bot uses exploitative adjustments, c-betting, and position-based ranges to maximize value.

## Files You Need

- **bot.py** - Main bot that connects and plays
- **decision_engine.py** - Brain that makes decisions
- **hand_evaluator.py** - Calculates how strong your hand is
- **opponent_tracker.py** - Watches how opponents play
- **icm_calculator.py** - Tournament survival math
- **spr_calculator.py** - Stack-to-pot calculations
- **test_server.py** - Fake server for testing
- **requirements.txt** - Python packages needed

## Troubleshooting

**Can't connect?**
- Make sure the server is running first
- Check your API key and server URL

**Port 8080 already in use?**
```powershell
Get-NetTCPConnection -LocalPort 8080 | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force }
```

**Bot crashes?**
- Check `bot_debug.log` for error messages