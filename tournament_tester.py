"""
Tournament Test - Runs real 8-bot tournaments to measure win rate
Simulates the actual competition format
"""

import subprocess
import time
import sys

def run_tournament(tournament_num: int):
    """Run one 8-player tournament"""
    print(f"\n{'='*60}")
    print(f"🏆 Tournament #{tournament_num}")
    print(f"{'='*60}\n")
    
    # Start test server in background
    print("Starting test server...")
    server = subprocess.Popen(
        ["python", "test_server.py"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL
    )
    
    time.sleep(2)  # Wait for server to start
    
    # Start your bot
    print("Starting JakobeBot...")
    bot = subprocess.Popen(
        ["python", "bot.py", "JakobeBot"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True
    )
    
    # Wait up to 60 seconds for bot to finish
    try:
        stdout, stderr = bot.communicate(timeout=60)
        
        # Check if bot won (look for "GAME WON" or final chips > 1500)
        won = "GAME WON" in stdout or "Final Chips: $2" in stdout
        
        print(f"✅ Tournament complete")
        if won:
            print(f"🏆 JakobeBot WON!")
            return True
        else:
            print(f"❌ JakobeBot eliminated")
            return False
            
    except subprocess.TimeoutExpired:
        print("⏱️  Tournament timeout")
        bot.kill()
        return False
    finally:
        # Cleanup
        server.terminate()
        server.wait()
        time.sleep(1)

def main():
    """Run multiple tournaments and track win rate"""
    print("""
╔══════════════════════════════════════════════════════════╗
║       🏆  TOURNAMENT WIN RATE TESTER  🏆                 ║
║       Tests your bot in real tournaments                ║
╚══════════════════════════════════════════════════════════╝
""")
    
    num_tournaments = 10
    wins = 0
    
    print(f"\nRunning {num_tournaments} tournaments...\n")
    
    for i in range(1, num_tournaments + 1):
        won = run_tournament(i)
        if won:
            wins += 1
        
        win_rate = (wins / i) * 100
        print(f"\n📊 Current Stats: {wins}/{i} wins ({win_rate:.1f}%)")
        
        time.sleep(2)  # Brief pause between tournaments
    
    # Final results
    print(f"\n{'='*60}")
    print(f"📊 FINAL RESULTS")
    print(f"{'='*60}")
    print(f"   Tournaments: {num_tournaments}")
    print(f"   Wins: {wins}")
    print(f"   Win Rate: {(wins/num_tournaments)*100:.1f}%")
    print(f"\n   Target: 25-35% (elite tier)")
    
    if wins / num_tournaments >= 0.25:
        print(f"   ✅ EXCELLENT - Bot is competitive!")
    elif wins / num_tournaments >= 0.15:
        print(f"   ⚠️  GOOD - Bot can compete")
    else:
        print(f"   ❌ NEEDS WORK - Win rate too low")
    
    print(f"{'='*60}\n")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n👋 Test stopped by user")
        sys.exit(0)
