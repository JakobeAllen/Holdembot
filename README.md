# 🃏 Texas Hold'em Tournament Bot

An AI poker bot that competes in Texas Hold'em tournaments using advanced strategy, opponent tracking, and tournament theory.

## Features

- **Smart Decision Making**: Uses Monte Carlo simulation (500 iterations) to calculate hand strength
- **Position-Aware**: Adjusts strategy based on table position (early/middle/late)
- **Opponent Tracking**: Identifies playing styles (TAG, LAG, Fish, Rock) and adapts strategy
- **Tournament Theory**: Implements ICM, M-ratio zones, and SPR calculations
- **Exploitative Play**: Adjusts aggression and bluffing frequency based on opponent tendencies

## Quick Start

### Installation

```bash
pip install -r requirements.txt
```

### Local Testing

1. **Start test server** (Terminal 1):
```bash
python test_server.py
```

2. **Start bot** (Terminal 2):
```bash
python bot.py dev table-1 TestBot ws://localhost:8080
```

3. **View results**: Press `Ctrl+C` after 50+ hands to see statistics

### Competition Mode

Connect to a live tournament server:
```bash
python competition_bot.py YourBotName
```

## Project Structure

```
├── bot.py                  # Main bot (local testing)
├── competition_bot.py      # Competition server adapter
├── decision_engine.py      # Core decision logic
├── hand_evaluator.py       # Hand strength calculation
├── opponent_tracker.py     # Opponent behavior analysis
├── icm_calculator.py       # Tournament equity calculations
├── spr_calculator.py       # Stack-to-pot ratio logic
├── test_server.py          # Local test server with AI opponents
└── requirements.txt        # Python dependencies
```

## Strategy Overview

The bot uses a multi-layered approach:

**Hand Evaluation**: Monte Carlo simulation for win probability  
**Position Strategy**: Plays tighter early position, looser late position  
**Tournament Zones**: Adjusts aggression based on M-ratio (stack/blinds)  
**Opponent Exploitation**: Bluffs more vs tight players, values more vs loose players

## Testing Tools

**Basic Testing**:
```bash
python test_server.py          # Multi-player simulation
python tournament_tester.py    # Full tournament test
```

**Advanced Testing**:
```bash
.\test_scenario.ps1            # Test vs specific opponent types
.\test_stacks.ps1              # Test different stack sizes
python test_selfplay.py        # 8-bot self-play analysis
```

## Configuration

Edit `config.json` for custom settings (optional - defaults work well).

## Docker Deployment

```bash
docker build -t poker-bot .
docker run --rm poker-bot
```

## Troubleshooting

**Connection Issues**: Ensure server is running first  
**Port Conflicts**: Kill process on port 8080  
**Errors**: Check `bot_debug.log` for detailed diagnostics

## License

MIT License - See LICENSE file for details