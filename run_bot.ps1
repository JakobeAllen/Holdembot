# Texas Hold'em Poker Bot Runner
# Easy script to launch the bot with custom configuration

param(
    [string]$ApiKey = "dev",
    [string]$TableName = "table-1",
    [string]$PlayerName = "bot1",
    [string]$ServerUrl = "ws://localhost:8080"
)

Write-Host "=========================================" -ForegroundColor Cyan
Write-Host "   🃏  Texas Hold'em Poker Bot  🃏" -ForegroundColor Green
Write-Host "=========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Configuration:" -ForegroundColor Yellow
Write-Host "  API Key     : $ApiKey"
Write-Host "  Table       : $TableName"
Write-Host "  Player Name : $PlayerName"
Write-Host "  Server URL  : $ServerUrl"
Write-Host ""

# Check if Python is installed
$pythonCmd = $null
if (Get-Command python -ErrorAction SilentlyContinue) {
    $pythonCmd = "python"
} elseif (Get-Command python3 -ErrorAction SilentlyContinue) {
    $pythonCmd = "python3"
} else {
    Write-Host "❌ Error: Python is not installed or not in PATH" -ForegroundColor Red
    Write-Host "Please install Python 3.7+ from https://www.python.org/" -ForegroundColor Yellow
    exit 1
}

Write-Host "✅ Found Python: $pythonCmd" -ForegroundColor Green

# Check if requirements are installed
Write-Host ""
Write-Host "Checking dependencies..." -ForegroundColor Yellow

$pipList = & $pythonCmd -m pip list 2>$null
if ($pipList -notmatch "websockets") {
    Write-Host "📦 Installing required packages..." -ForegroundColor Yellow
    & $pythonCmd -m pip install -r requirements.txt
    if ($LASTEXITCODE -ne 0) {
        Write-Host "❌ Failed to install dependencies" -ForegroundColor Red
        exit 1
    }
    Write-Host "✅ Dependencies installed successfully" -ForegroundColor Green
} else {
    Write-Host "✅ All dependencies are installed" -ForegroundColor Green
}

# Launch the bot
Write-Host ""
Write-Host "🚀 Launching poker bot..." -ForegroundColor Green
Write-Host "Press Ctrl+C to stop the bot" -ForegroundColor Yellow
Write-Host ""

& $pythonCmd bot.py $ApiKey $TableName $PlayerName $ServerUrl

# Catch exit
if ($LASTEXITCODE -ne 0) {
    Write-Host ""
    Write-Host "❌ Bot exited with error code: $LASTEXITCODE" -ForegroundColor Red
} else {
    Write-Host ""
    Write-Host "👋 Bot shut down gracefully" -ForegroundColor Green
}
