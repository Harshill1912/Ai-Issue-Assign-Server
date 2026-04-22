# PowerShell script to update .env file for Facebook React repository
Write-Host "Updating .env file for Facebook React repository..." -ForegroundColor Yellow

$envFile = ".env"

if (-not (Test-Path $envFile)) {
    Write-Host "[ERROR] .env file not found!" -ForegroundColor Red
    exit 1
}

# Read current content
$content = Get-Content $envFile -Raw

# Update GITHUB_OWNER
if ($content -match "GITHUB_OWNER=.*") {
    $content = $content -replace "GITHUB_OWNER=.*", "GITHUB_OWNER=facebook"
    Write-Host "[OK] Updated GITHUB_OWNER to 'facebook'" -ForegroundColor Green
} else {
    Write-Host "[WARNING] GITHUB_OWNER not found, adding it..." -ForegroundColor Yellow
    $content += "`nGITHUB_OWNER=facebook"
}

# Update GITHUB_REPO
if ($content -match "GITHUB_REPO=.*") {
    $content = $content -replace "GITHUB_REPO=.*", "GITHUB_REPO=react"
    Write-Host "[OK] Updated GITHUB_REPO to 'react'" -ForegroundColor Green
} else {
    Write-Host "[WARNING] GITHUB_REPO not found, adding it..." -ForegroundColor Yellow
    $content += "`nGITHUB_REPO=react"
}

# Write back to file
Set-Content $envFile -Value $content

Write-Host "`n========================================" -ForegroundColor Cyan
Write-Host "Update Complete!" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "`nYour .env file is now configured for:" -ForegroundColor Yellow
Write-Host "  Repository: facebook/react" -ForegroundColor White
Write-Host "`nNext steps:" -ForegroundColor Yellow
Write-Host "1. Restart your backend server (if running)" -ForegroundColor White
Write-Host "2. Test connection: python test_github_connection.py" -ForegroundColor White
Write-Host "3. Fetch issues from the Dashboard or API docs" -ForegroundColor White
