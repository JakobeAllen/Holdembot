# Test bot with different stack sizes
Write-Host "=== Stack Size Testing ===" -ForegroundColor Cyan
Write-Host "Testing bot M-ratio zones" -ForegroundColor Yellow
Write-Host ""

$stacks = @(500, 2000)

foreach ($stack in $stacks) {
    $m_ratio = $stack / 15
    $zone = if ($m_ratio -lt 6) { "RED" } elseif ($m_ratio -lt 10) { "ORANGE" } elseif ($m_ratio -lt 20) { "YELLOW" } else { "GREEN" }
    
    Write-Host "Testing with $stack chips (M=$([math]::Round($m_ratio, 1)), Zone=$zone)..." -ForegroundColor Green
    
    # Kill any existing server
    Get-NetTCPConnection -LocalPort 8080 -ErrorAction SilentlyContinue | 
        Select-Object -ExpandProperty OwningProcess | 
        ForEach-Object { Stop-Process -Id $_ -Force -ErrorAction SilentlyContinue }
    
    Start-Sleep -Seconds 1
    
    # Start server with custom stack size
    $server = Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd $PWD; python test_server.py none $stack" -PassThru
    
    Start-Sleep -Seconds 2
    
    # Run bot for 30 hands
    Write-Host "Running bot for 30 hands..." -ForegroundColor Yellow
    $stopwatch = [System.Diagnostics.Stopwatch]::StartNew()
    
    python bot.py dev table-1 bot1 ws://localhost:8080
    
    $stopwatch.Stop()
    Write-Host "Completed in $($stopwatch.Elapsed.TotalSeconds) seconds" -ForegroundColor Cyan
    Write-Host ""
    
    # Stop server
    Stop-Process -Id $server.Id -Force -ErrorAction SilentlyContinue
    
    Start-Sleep -Seconds 2
}

Write-Host "=== Stack Size Testing Complete ===" -ForegroundColor Green
