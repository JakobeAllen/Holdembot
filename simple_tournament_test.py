"""
Simple Tournament Test - Runs 8 bots against each other
Usage: python simple_tournament_test.py
"""

import asyncio
import subprocess
import time

async def run_bot(bot_name: str):
    """Start one bot process"""
    proc = await asyncio.create_subprocess_exec(
        "python", "bot.py", bot_name,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE
    )
    return proc

async def run_tournament():
    """Run one tournament with 8 bots"""
    print("\n" + "="*60)
    print("🏆 Starting 8-Player Tournament")
    print("="*60)
    
    # Start test server
    print("Starting server...")
    server = await asyncio.create_subprocess_exec(
        "python", "test_server.py",
        stdout=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.DEVNULL
    )
    
    await asyncio.sleep(2)  # Server startup time
    
    # Start 8 bots
    bot_names = ["JakobeBot"] + [f"Bot{i}" for i in range(2, 9)]
    bots = []
    
    print(f"Starting {len(bot_names)} bots...")
    for name in bot_names:
        bot = await run_bot(name)
        bots.append((name, bot))
        await asyncio.sleep(0.5)  # Stagger starts
    
    print("✅ All bots connected - tournament starting!\n")
    
    # Wait for bots to finish (max 5 minutes)
    try:
        await asyncio.wait_for(
            asyncio.gather(*[bot.wait() for _, bot in bots]),
            timeout=300
        )
    except asyncio.TimeoutError:
        print("⏱️  Tournament timeout")
    
    # Cleanup
    for _, bot in bots:
        try:
            bot.kill()
        except:
            pass
    
    server.terminate()
    await server.wait()
    
    print("\n🏁 Tournament finished!")

async def run_multiple_tournaments(count: int):
    """Run multiple tournaments"""
    print(f"\n🎰 Running {count} tournaments...")
    print("="*60)
    
    for i in range(count):
        print(f"\nTournament {i+1}/{count}")
        await run_tournament()
        await asyncio.sleep(2)  # Cleanup time
    
    print(f"\n{'='*60}")
    print(f"✅ Completed {count} tournaments!")
    print(f"Check bot.py final stats for win rates")
    print(f"{'='*60}\n")

if __name__ == "__main__":
    print("""
╔══════════════════════════════════════════════════════════╗
║       🏆  SIMPLE TOURNAMENT TESTER  🏆                   ║
║       Runs 8 bots in real tournaments                   ║
╚══════════════════════════════════════════════════════════╝
""")
    
    # Run 10 tournaments
    asyncio.run(run_multiple_tournaments(10))
