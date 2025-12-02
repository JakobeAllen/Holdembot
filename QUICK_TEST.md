# 🧪 Quick Test Guide

## Test Your Bot's Performance in 5 Minutes

### Step 1: Start Test Server
Open **Terminal 1** (PowerShell):
```powershell
cd C:\holdembot
python test_server.py
```
Keep this running. You should see: "Waiting for bot connections..."

---

### Step 2: Run Your Bot  
Open **Terminal 2** (PowerShell):
```powershell
cd C:\holdembot
python bot.py dev table-1 TestBot ws://localhost:8080
```

---

### Step 3: Watch It Play
The bot will play hands automatically. You'll see:
- 🎴 Hand numbers (Hand #1, #2, #3...)
- 🃏 Your cards
- 🎯 Community cards
- 🎲 Actions (fold, call, raise, check)
- 🏆 Showdown results

**Let it run for at least 50 hands** (2-3 minutes) to get meaningful data.

---

### Step 4: Stop and View Stats
Press **Ctrl+C** in Terminal 2 to stop the bot.

You'll automatically see a **comprehensive stats report**:

```
============================================================
📊 FINAL SESSION STATISTICS
============================================================

🎴 Hand Statistics:
   Total Hands Played: 50
   Hands Won: 18 (36.0%)
   Showdowns Reached: 12
   Showdowns Won: 8 (66.7%)

💰 Chip Performance:
   Starting Chips: $1000
   Final Chips: $1180
   Net Change: +$180 (+18.0%)
   Peak Chips: $1250
   Lowest Chips: $950
   Avg Per Hand: +$3.60
   Largest Pot Won: $85
   Largest Pot Lost: $55

🎯 Playing Style:
   Total Actions: 150
   Bets/Raises: 25 (16.7%)
   Calls: 20 (13.3%)
   Checks: 45 (30.0%)
   Folds: 60 (40.0%)
   Aggression Factor: 1.12

🎭 Performance vs Opponent Types:
   vs TAG : 5/14 wins (35.7%)
   vs LAG : 7/18 wins (38.9%)
   vs Fish: 4/10 wins (40.0%)
   vs Rock: 2/8 wins (25.0%)
```

---

## 📊 What the Numbers Mean

### **Win Rate** (Hands Won / Hands Played)
- **<30%** = Too tight or too loose - adjust opening hands
- **30-35%** = Decent, room for improvement
- **35-45%** = Good, competitive
- **>45%** = Excellent, dominant play

### **ROI** (Return on Investment)
- **Negative** = Losing money, strategy needs work
- **0-20%** = Breaking even, small improvements needed
- **20-40%** = Profitable, good performance
- **>40%** = Very profitable, strong bot

### **Aggression Factor** (Bets+Raises / Calls+Folds)
- **<1.0** = Too passive - not betting enough for value
- **1.0-2.0** = Balanced - good mix of aggression
- **2.0-3.0** = Aggressive - putting pressure on opponents
- **>3.0** = Too aggressive - may be overplaying hands

### **Peak vs. Lowest Chips**
- **Large swings** = High variance, inconsistent
- **Steady growth** = Consistent profitable play
- **Never below starting** = Very tight/conservative

---

## 🎯 Quick Performance Check

Run this checklist after your test:

### ✅ Is My Bot Competitive?
- [ ] Win rate >30%?
- [ ] Final chips >$1000 (positive)?
- [ ] Aggression factor between 1.0-2.5?
- [ ] Playing at least 20% of hands (not too tight)?
- [ ] Not going broke (<$100 chips)?

**If you checked 4/5**: Your bot is competition-ready! ✅

**If you checked 2-3/5**: Needs minor tuning 🔧

**If you checked 0-1/5**: Review IMPROVEMENT_GUIDE.md for fixes ⚠️

---

## 🔍 Advanced Testing (Optional)

### Test for 500+ Hands (Full Analysis)
For statistical significance, run 500-1000 hands:

```powershell
# Let it run for 20-30 minutes (or press Ctrl+C anytime)
python bot.py dev table-1 TestBot ws://localhost:8080
```

With more hands, you'll get:
- More reliable win rate
- Better opponent type analysis
- Position performance breakdown
- Showdown accuracy

---

## 📁 Where's My Data?

All sessions are logged to:
- **Console output** = Final stats when you press Ctrl+C
- **bot_debug.log** = Detailed debug information
- **bot_decisions.log** = Every action taken
- **logs/game_log_*.txt** = Human-readable game narrative
- **logs/decisions_*.log** = Structured decision data

---

## 🚀 What's Next?

1. **Baseline Test** (5 min): Run 50 hands, note your win rate & ROI
2. **Review Results**: Check if competitive (see checklist above)
3. **Read IMPROVEMENT_GUIDE.md**: Learn what improvements would help most
4. **Test Improvements**: Run another 50 hands and compare

---

## 🐛 Troubleshooting

**"Connection refused"**
- Make sure Terminal 1 (test server) is running first

**"Port already in use"**
```powershell
Get-NetTCPConnection -LocalPort 8080 | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force }
```

**Bot just folds everything**
- This is normal for weak hands
- Check the cards being dealt - bot should raise with AA, KK, AK, etc.

**No stats showing**
- Make sure you press Ctrl+C to stop the bot gracefully
- Stats only print on shutdown

---

## 💡 Pro Tips

1. **Run multiple tests**: Performance varies with hand distribution
2. **Test at different times**: Run 3-5 sessions of 100 hands each
3. **Average the results**: More reliable than single session
4. **Compare before/after**: Test baseline, make changes, test again

---

**Your bot is ready to test! Start with Terminal 1 (server), then Terminal 2 (bot).**
