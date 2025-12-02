# 🃏 Texas Hold'em Poker Bot

An AI poker bot for Texas Hold'em tournaments. It uses advanced decision-making, hand evaluation, and opponent modeling.

## Features
- Hand strength and equity calculation
- GTO + exploitative strategy
- Opponent profiling (TAG, LAG, Fish, Rock, etc.)
- Position and pot odds awareness
- Dynamic aggression and bluffing
- Comprehensive game logging for analysis

## Official Tournament Rules (Nov 25, 2025)
- **Starting Chips**: 1000 per player
- **Blinds**: Small Blind = 5, Big Blind = 10
- **Betting**: Whole dollar integers only (no cents)
- **Time Limit**: 10 seconds per action (timeout defaults to check/fold)
- **Elimination**: Auto-disconnect when chips fall below 10
- **Game End**: Last bot standing wins
- **Deck**: Standard 52-card deck
- **Side Pots**: Implemented for fair all-in scenarios

## Quick Start

### Requirements
- Python 3.7+
- websockets library

### Install
```powershell
pip install -r requirements.txt
```

### Run Test Server & Bot
```powershell
# Terminal 1: Start test server
python test_server.py

# Terminal 2: Start bot
python bot.py dev table-1 TestBot ws://localhost:8080
```

## Usage
- The bot will play hands against simulated opponents.
- Press **Ctrl+C** to stop and see comprehensive performance stats.
- Let it run for **50+ hands** (2-3 minutes) for meaningful metrics.

**See `QUICK_TEST.md` for a 5-minute testing guide with performance interpretation.**

## Competition Mode (Docker)

### Connect to dtaing11/Texas-HoldEm-Infrastructure Engine

#### Build your bot:
```powershell
docker build -t my-poker-bot .
```

#### Run competition engine locally (for testing):
```powershell
docker run --rm -p 8080:8080 -e API_KEY=dev dtaing11/poker-ws:latest
```

#### Run your bot:
```powershell
docker run --rm `
  -e API_KEY=dev `
  -e TABLE=table-1 `
  -e PLAYER=MyBot `
  -e SERVER_URL=ws://host.docker.internal:8080 `
  my-poker-bot
```

#### Or use Docker Compose (engine + bot):
```powershell
docker-compose up
```

### Python Mode (No Docker)
```powershell
python competition_adapter.py dev table-1 MyBot ws://localhost:8080
```

See `DOCKER_SETUP.md` for complete competition setup guide.

## Troubleshooting
- If you see connection errors, make sure the server is running first.
- To free up port 8080:
```powershell
Get-NetTCPConnection -LocalPort 8080 | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force }
```

## Files
- **bot.py**: Main bot logic with official rule compliance
- **decision_engine.py**: Decision making (GTO + exploitative + ICM/SPR/M-ratio)
- **hand_evaluator.py**: Hand strength and equity calculation
- **opponent_tracker.py**: Opponent modeling and profiling
- **icm_calculator.py**: Tournament equity calculation (ICM)
- **spr_calculator.py**: Stack-to-pot ratio analysis
- **performance_analyzer.py**: Comprehensive performance tracking & recommendations
- **test_server.py**: Local test server with official rules
- **game_log_config.py**: Comprehensive logging setup
- **TOURNAMENT_RULES.md**: Complete official tournament rules
- **IMPROVEMENT_GUIDE.md**: Bot improvement roadmap with data collection strategies
- **requirements.txt**: Python dependencies

## Logs
All games are automatically logged to:
- `logs/game_log_[timestamp].txt` - Human-readable game narrative
- `logs/decisions_[timestamp].log` - Structured decision data
- `bot_debug.log` - Debug information
- `bot_decisions.log` - Action logging for analysis

## Tournament Compliance
✅ 1000 starting chips  
✅ Small blind ($5) and big blind ($10)  
✅ Whole dollar integer betting only  
✅ 10-second action timeout with check/fold default  
✅ Auto-disconnect at <10 chips  
✅ Comprehensive game logging  
✅ Side pot ready (test server simplified)  

## Advanced Features
✅ **ICM (Independent Chip Model)**: Tournament equity calculation for survival decisions  
✅ **SPR (Stack-to-Pot Ratio)**: Commitment analysis for all-in situations  
✅ **M-Ratio Strategy**: Harrington's M for blind pressure (GREEN/YELLOW/ORANGE/RED zones)  
✅ **Monte Carlo Simulation**: 500-iteration equity calculation for accurate hand strength  
✅ **Performance Analytics**: Comprehensive tracking with actionable improvement recommendations  

**Estimated Edge**: +20-33% win rate vs basic bots  

See `TOURNAMENT_RULES.md` for complete official rules.  
See `IMPROVEMENT_GUIDE.md` for performance measurement and bot improvements.
