#!/usr/bin/env powershell
# Test script to demonstrate performance tracking

Write-Host "=" -ForegroundColor Cyan -NoNewline
Write-Host "===========================================================" -ForegroundColor Cyan
Write-Host "  🎯 Performance Testing Script" -ForegroundColor Green
Write-Host "==============================================================" -ForegroundColor Cyan

Write-Host "`n📋 This script will:" -ForegroundColor Yellow
Write-Host "   1. Start the test server in the background" -ForegroundColor White
Write-Host "   2. Run your bot for 50 hands (about 2-3 minutes)" -ForegroundColor White
Write-Host "   3. Stop automatically and show performance report" -ForegroundColor White
Write-Host "   4. Save detailed metrics to logs/performance_*.json" -ForegroundColor White

Write-Host "`n⚠️  Press Ctrl+C anytime to stop and see final stats`n" -ForegroundColor Yellow

# Check if port 8080 is in use
$portCheck = Get-NetTCPConnection -LocalPort 8080 -ErrorAction SilentlyContinue
if ($portCheck) {
    Write-Host "⚠️  Port 8080 is in use. Attempting to free it..." -ForegroundColor Yellow
    $portCheck | ForEach-Object { 
        try { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue } 
        catch { }
    }
    Start-Sleep -Seconds 2
}

# Start test server in background
Write-Host "🎰 Starting test server..." -ForegroundColor Cyan
$serverJob = Start-Job -ScriptBlock {
    Set-Location C:\holdembot
    python test_server.py
}

Start-Sleep -Seconds 3

# Check if server started
if ($serverJob.State -eq "Running") {
    Write-Host "✅ Test server running on ws://localhost:8080`n" -ForegroundColor Green
} else {
    Write-Host "❌ Failed to start test server" -ForegroundColor Red
    Stop-Job $serverJob
    Remove-Job $serverJob
    exit 1
}

# Run the bot
Write-Host "🤖 Starting bot... (running for 50 hands)`n" -ForegroundColor Cyan
Write-Host "=" -ForegroundColor DarkGray -NoNewline
Write-Host "=============================================================`n" -ForegroundColor DarkGray

try {
    # Run bot and limit to ~50 hands by stopping after 2 minutes
    $botProcess = Start-Process -FilePath "python" -ArgumentList "bot.py dev table-1 TestBot ws://localhost:8080" -NoNewWindow -PassThru -WorkingDirectory "C:\holdembot"
    
    # Wait for 2 minutes or until user presses Ctrl+C
    $timeout = 120 # 2 minutes
    $elapsed = 0
    
    while ($elapsed -lt $timeout -and !$botProcess.HasExited) {
        Start-Sleep -Seconds 5
        $elapsed += 5
        
        # Show progress
        $hands = [math]::Floor($elapsed / 2.4) # Roughly 1 hand every 2.4 seconds
        Write-Host "`r⏱️  Running... ~$hands hands played (${elapsed}s elapsed)" -NoNewline -ForegroundColor DarkGray
    }
    
    Write-Host "`n"
    
    # Stop the bot gracefully
    if (!$botProcess.HasExited) {
        Write-Host "`n🛑 Stopping bot to generate performance report...`n" -ForegroundColor Yellow
        Stop-Process -Id $botProcess.Id -ErrorAction SilentlyContinue
        Start-Sleep -Seconds 2
    }
    
} catch {
    Write-Host "`n⚠️  Bot stopped by user" -ForegroundColor Yellow
} finally {
    # Stop server
    Write-Host "🛑 Stopping test server..." -ForegroundColor Cyan
    Stop-Job $serverJob -ErrorAction SilentlyContinue
    Remove-Job $serverJob -ErrorAction SilentlyContinue
}

# Look for the latest performance file
Write-Host "`n📊 Checking for performance data..." -ForegroundColor Cyan
$perfFiles = Get-ChildItem -Path "C:\holdembot\logs" -Filter "performance_*.json" -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending

if ($perfFiles) {
    $latestPerfFile = $perfFiles[0]
    Write-Host "✅ Performance data saved to: $($latestPerfFile.Name)" -ForegroundColor Green
    
    # Display summary from JSON
    try {
        $perfData = Get-Content $latestPerfFile.FullName | ConvertFrom-Json
        
        Write-Host "`n" -NoNewline
        Write-Host "=" -ForegroundColor Cyan -NoNewline
        Write-Host "==============================================================" -ForegroundColor Cyan
        Write-Host "  📊 PERFORMANCE SUMMARY" -ForegroundColor Green
        Write-Host "==============================================================" -ForegroundColor Cyan
        
        Write-Host "`n🎴 Hands Played: " -NoNewline -ForegroundColor Yellow
        Write-Host $perfData.hands_played -ForegroundColor White
        
        Write-Host "🏆 Hands Won: " -NoNewline -ForegroundColor Yellow
        Write-Host "$($perfData.hands_won) (" -NoNewline -ForegroundColor White
        Write-Host "$([math]::Round($perfData.win_rate, 1))%)" -ForegroundColor Green
        
        Write-Host "💰 Final Chips: " -NoNewline -ForegroundColor Yellow
        $chipChange = $perfData.final_chips - $perfData.starting_chips
        $chipChangeColor = if ($chipChange -gt 0) { "Green" } else { "Red" }
        Write-Host "$($perfData.final_chips) (" -NoNewline -ForegroundColor White
        Write-Host "$($chipChange)" -NoNewline -ForegroundColor $chipChangeColor
        Write-Host ", " -NoNewline -ForegroundColor White
        Write-Host "$([math]::Round($perfData.roi, 1))%)" -ForegroundColor $chipChangeColor
        
        if ($perfData.sharpe_ratio) {
            Write-Host "📈 Sharpe Ratio: " -NoNewline -ForegroundColor Yellow
            Write-Host "$([math]::Round($perfData.sharpe_ratio, 2))" -ForegroundColor White
        }
        
        # Show recommendations if available
        if ($perfData.recommendations -and $perfData.recommendations.Count -gt 0) {
            Write-Host "`n💡 TOP RECOMMENDATIONS:" -ForegroundColor Yellow
            for ($i = 0; $i -lt [math]::Min(3, $perfData.recommendations.Count); $i++) {
                Write-Host "   $($i+1). $($perfData.recommendations[$i])" -ForegroundColor White
            }
        }
        
        Write-Host "`n📁 Full report: logs\$($latestPerfFile.Name)" -ForegroundColor Cyan
        Write-Host "==============================================================" -ForegroundColor Cyan
        
    } catch {
        Write-Host "⚠️  Could not parse performance data: $_" -ForegroundColor Yellow
    }
} else {
    Write-Host "⚠️  No performance data found. Bot may not have completed any hands." -ForegroundColor Yellow
}

Write-Host "`n✅ Test complete!`n" -ForegroundColor Green
Write-Host "📖 See IMPROVEMENT_GUIDE.md for how to use this data`n" -ForegroundColor Cyan
