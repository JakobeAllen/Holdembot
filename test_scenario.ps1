# Test bot against different opponent types
Write-Host "=== Scenario Testing ===" -ForegroundColor Cyan
Write-Host "Testing bot vs different opponent types" -ForegroundColor Yellow
Write-Host ""

$types = @("Rock", "LAG", "Fish", "TAG")

foreach ($type in $types) {
    Write-Host "Testing vs all $type opponents..." -ForegroundColor Green
    
    # Kill any existing server
    Get-NetTCPConnection -LocalPort 8080 -ErrorAction SilentlyContinue | 
        Select-Object -ExpandProperty OwningProcess | 
        ForEach-Object { Stop-Process -Id $_ -Force -ErrorAction SilentlyContinue }
    
    Start-Sleep -Seconds 1
    
    # Start server with forced opponent type
    $server = Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd $PWD; python test_server.py $type" -PassThru
    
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

Write-Host "=== Scenario Testing Complete ===" -ForegroundColor Green
