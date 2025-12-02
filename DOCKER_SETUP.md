# 🐳 Docker Competition Setup

## Competition Engine: dtaing11/Texas-HoldEm-Infrastructure

The competition uses a Go-based WebSocket server running in Docker.

---

## Quick Start (3 Options)

### Option 1: Connect to Running Competition Server
```powershell
# Build your bot Docker image
docker build -t my-poker-bot .

# Run your bot connecting to competition server
docker run --rm `
  -e API_KEY=dev `
  -e TABLE=table-1 `
  -e PLAYER=YourBotName `
  -e SERVER_URL=ws://competition-server:8080 `
  my-poker-bot
```

### Option 2: Test Locally with Competition Engine
```powershell
# Pull and run the official competition engine
docker pull dtaing11/poker-ws:latest
docker run --rm -p 8080:8080 -e API_KEY=dev dtaing11/poker-ws:latest

# In another terminal, run your bot
docker build -t my-poker-bot .
docker run --rm `
  -e API_KEY=dev `
  -e TABLE=table-1 `
  -e PLAYER=MyBot `
  -e SERVER_URL=ws://host.docker.internal:8080 `
  my-poker-bot
```

### Option 3: Docker Compose (Engine + Your Bot)
```powershell
# Start both engine and bot
docker-compose up

# Add opponent bot for testing
docker-compose --profile testing up
```

---

## WebSocket Protocol (dtaing11 Engine)

### Connection
```
ws://localhost:8080/ws?apiKey=dev&table=table-1&player=YourBot
```

### Client → Server Messages

**Join Table:**
```json
{"type": "join"}
```

**Actions:**
```json
{"type": "action", "action": "call"}
{"type": "action", "action": "fold"}
{"type": "action", "action": "check"}
{"type": "action", "action": "raise", "amount": 120}
```

### Server → Client Messages

**Game State:**
```json
{
  "type": "state",
  "hand": 2,
  "phase": "TURN",
  "pot": 540,
  "state": {
    "table": {
      "id": "table-1",
      "players": [...],
      "phase": "PREFLOP",
      "cardOpen": []
    },
    "board": [],
    "toActIdx": 2
  }
}
```

**Error:**
```json
{
  "type": "error",
  "message": "Not your turn"
}
```

---

## Game Flow

1. **WAITING** - Players connect and join
2. **PREFLOP** - Blinds posted, 2 cards dealt, betting
3. **FLOP** - 3 community cards, betting
4. **TURN** - 4th community card, betting
5. **RIVER** - 5th community card, betting
6. **SHOWDOWN** - Best hand wins, new hand begins

---

## Competition Rules (Nov 25, 2025)

✅ **Starting Chips:** 1000
✅ **Blinds:** Small Blind = $5, Big Blind = $10
✅ **Betting:** Whole dollar integers only
✅ **Time Limit:** 10 seconds per action (auto check/fold)
✅ **Elimination:** Auto-disconnect at < 10 chips
✅ **Winner:** Last bot standing

---

## Testing Your Bot

### Test 1: Local Python (No Docker)
```powershell
# Terminal 1: Competition engine
docker run --rm -p 8080:8080 -e API_KEY=dev dtaing11/poker-ws:latest

# Terminal 2: Your bot (Python)
python competition_adapter.py dev table-1 MyBot ws://localhost:8080
```

### Test 2: Docker Bot vs Docker Engine
```powershell
# Build your bot
docker build -t my-poker-bot .

# Run engine
docker run --rm -p 8080:8080 --name poker-engine -e API_KEY=dev dtaing11/poker-ws:latest

# Run your bot (in another terminal)
docker run --rm `
  -e API_KEY=dev `
  -e TABLE=table-1 `
  -e PLAYER=MyBot `
  -e SERVER_URL=ws://host.docker.internal:8080 `
  my-poker-bot
```

### Test 3: Multi-Bot with Docker Compose
```powershell
# Start engine + 2 bots
docker-compose --profile testing up
```

---

## Dockerfile Explained

```dockerfile
FROM python:3.9-slim           # Lightweight Python image
WORKDIR /app                    # Working directory
COPY requirements.txt .         # Copy dependencies
RUN pip install -r requirements.txt
COPY *.py *.json ./            # Copy all bot files
RUN mkdir -p logs              # Create logs directory
ENV API_KEY=dev                # Default env vars
ENV TABLE=table-1
ENV PLAYER=MyBot
ENV SERVER_URL=ws://host.docker.internal:8080
CMD python competition_adapter.py ${API_KEY} ${TABLE} ${PLAYER} ${SERVER_URL}
```

---

## Troubleshooting

### "Connection refused"
```powershell
# Check if engine is running
docker ps

# Check if port 8080 is open
Test-NetConnection localhost -Port 8080
```

### "Not your turn"
- Engine enforces turn order
- Wait for your `toActIdx` in state message
- Bot automatically handles this

### "Invalid action"
- Actions must be lowercase: "call", "fold", "check", "raise"
- Raise must include `"amount"` field
- Amount must be whole dollar integer

### "Timeout"
- 10-second limit per action
- Bot has auto-timeout handling (check/fold)
- Check `bot_decisions.log` for slow decisions

### Bot crashes in Docker
```powershell
# Check logs
docker logs <container_id>

# Run with interactive terminal
docker run -it my-poker-bot
```

---

## Competition Day Checklist

### Before Competition:
- [ ] Test bot with `docker build -t my-poker-bot .`
- [ ] Test connection to competition engine
- [ ] Verify logs show ICM/SPR/M-ratio values
- [ ] Check bot makes decisions within 10 seconds
- [ ] Test with multiple opponents (docker-compose)

### Submission:
- [ ] Dockerfile builds successfully
- [ ] Bot connects to competition WebSocket
- [ ] Bot sends actions in correct format
- [ ] Bot handles all phases (PREFLOP/FLOP/TURN/RIVER/SHOWDOWN)
- [ ] Bot complies with all tournament rules

### During Competition:
- [ ] Monitor logs: `docker logs -f <container_id>`
- [ ] Watch for "ICM fold" decisions (tournament awareness)
- [ ] Check M-ratio zones (push/fold when M < 6)
- [ ] Verify SPR-based commitment decisions

---

## Performance Monitoring

### Check Bot Decisions:
```powershell
# View live logs
docker logs -f <container_id>

# View decision log
docker exec <container_id> tail -f /app/bot_decisions.log
```

### Key Metrics to Watch:
- **M-Ratio:** Should decrease as blinds eat stack
- **Strategy Zone:** Should change from GREEN → YELLOW → ORANGE → RED
- **SPR:** Should vary based on pot size
- **ICM-Risk:** Should be < 1.0 when you're big stack

### Example Good Decision:
```
Phase: PREFLOP, Strength: 0.85, M-Ratio: 4.2, Zone: RED, SPR: 0.8, ICM-Risk: 0.92
Action: raise (all-in) $42
Reason: RED zone push/fold with AK
```

---

## Build & Deploy Commands

### Build Image:
```powershell
docker build -t my-poker-bot .
```

### Run Locally:
```powershell
docker run --rm `
  -e API_KEY=dev `
  -e TABLE=table-1 `
  -e PLAYER=MyBot `
  -e SERVER_URL=ws://localhost:8080 `
  my-poker-bot
```

### Push to Registry (if needed):
```powershell
docker tag my-poker-bot yourusername/poker-bot:latest
docker push yourusername/poker-bot:latest
```

---

## Summary

### ✅ You're Competition-Ready!

1. **Protocol:** Compatible with dtaing11/Texas-HoldEm-Infrastructure
2. **Docker:** Dockerfile and docker-compose ready
3. **Rules:** 100% compliant with tournament rules
4. **Strategy:** ICM, SPR, M-ratio fully integrated
5. **Testing:** Can test locally before competition

### To Compete:
```powershell
# Build your bot
docker build -t my-poker-bot .

# Connect to competition server (they'll provide URL)
docker run --rm `
  -e API_KEY=<their_key> `
  -e TABLE=<their_table> `
  -e PLAYER=YourBotName `
  -e SERVER_URL=ws://<competition_server>:8080 `
  my-poker-bot
```

Good luck! 🍀🏆
