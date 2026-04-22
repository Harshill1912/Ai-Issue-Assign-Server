# PowerShell script to help setup GitHub integration
Write-Host "`n========================================" -ForegroundColor Cyan
Write-Host "GitHub Integration Setup" -ForegroundColor Cyan
Write-Host "========================================`n" -ForegroundColor Cyan

Write-Host "This script will help you configure GitHub integration.`n" -ForegroundColor Yellow

# Check if .env exists
if (-not (Test-Path ".env")) {
    Write-Host "❌ .env file not found!" -ForegroundColor Red
    Write-Host "Creating .env file from .env.example..." -ForegroundColor Yellow
    if (Test-Path ".env.example") {
        Copy-Item ".env.example" ".env"
        Write-Host "✅ Created .env file" -ForegroundColor Green
    } else {
        Write-Host "❌ .env.example not found. Please create .env manually." -ForegroundColor Red
        exit 1
    }
}

Write-Host "`n📝 Step 1: Get GitHub Personal Access Token" -ForegroundColor Yellow
Write-Host "   1. Go to: https://github.com/settings/tokens" -ForegroundColor White
Write-Host "   2. Click 'Generate new token (classic)'" -ForegroundColor White
Write-Host "   3. Name it: IssueAssign-Server" -ForegroundColor White
Write-Host "   4. Select scopes:" -ForegroundColor White
Write-Host "      - public_repo (for public repos)" -ForegroundColor Gray
Write-Host "      - repo (for private repos)" -ForegroundColor Gray
Write-Host "   5. Generate and copy the token`n" -ForegroundColor White

$token = Read-Host "Enter your GitHub token (or press Enter to skip)"
if ($token) {
    # Update .env file
    $envContent = Get-Content ".env" -Raw
    if ($envContent -match "GITHUB_TOKEN=.*") {
        $envContent = $envContent -replace "GITHUB_TOKEN=.*", "GITHUB_TOKEN=$token"
    } else {
        $envContent += "`nGITHUB_TOKEN=$token"
    }
    Set-Content ".env" -Value $envContent
    Write-Host "✅ Token saved to .env" -ForegroundColor Green
}

Write-Host "`n📝 Step 2: Configure Repository" -ForegroundColor Yellow
$owner = Read-Host "Enter GitHub username/organization (e.g., 'octocat')"
$repo = Read-Host "Enter repository name (e.g., 'Hello-World')"

if ($owner -and $repo) {
    $envContent = Get-Content ".env" -Raw
    if ($envContent -match "GITHUB_OWNER=.*") {
        $envContent = $envContent -replace "GITHUB_OWNER=.*", "GITHUB_OWNER=$owner"
    } else {
        $envContent += "`nGITHUB_OWNER=$owner"
    }
    if ($envContent -match "GITHUB_REPO=.*") {
        $envContent = $envContent -replace "GITHUB_REPO=.*", "GITHUB_REPO=$repo"
    } else {
        $envContent += "`nGITHUB_REPO=$repo"
    }
    Set-Content ".env" -Value $envContent
    Write-Host "✅ Repository configured: $owner/$repo" -ForegroundColor Green
}

Write-Host "`n🧪 Step 3: Testing connection..." -ForegroundColor Yellow
Write-Host "Running connection test...`n" -ForegroundColor White

# Activate venv and run test
& ".\venv\Scripts\python.exe" -m test_github_connection

Write-Host "`n========================================" -ForegroundColor Cyan
Write-Host "Setup Complete!" -ForegroundColor Cyan
Write-Host "========================================`n" -ForegroundColor Cyan

Write-Host "Next steps:" -ForegroundColor Yellow
Write-Host "1. If test passed, your server can now fetch real issues!" -ForegroundColor White
Write-Host "2. Go to: http://127.0.0.1:8000/docs" -ForegroundColor White
Write-Host "3. Use POST /fetch-issues to fetch issues from GitHub" -ForegroundColor White
Write-Host "4. Use POST /assign-issues to assign them automatically`n" -ForegroundColor White
