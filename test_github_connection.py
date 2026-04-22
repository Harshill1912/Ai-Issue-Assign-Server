"""
Test GitHub connection and fetch issues.
This script helps verify your GitHub token and repository configuration.
"""
import os
import sys
from dotenv import load_dotenv
import httpx

load_dotenv()

GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "")
GITHUB_OWNER = os.getenv("GITHUB_OWNER", "")
GITHUB_REPO = os.getenv("GITHUB_REPO", "")

async def test_github_connection():
    """Test GitHub API connection and fetch issues."""
    
    print("=" * 60)
    print("GitHub Connection Test")
    print("=" * 60)
    print()
    
    # Check configuration
    print("[CONFIG] Configuration Check:")
    print(f"   GITHUB_TOKEN: {'[OK] Set' if GITHUB_TOKEN and GITHUB_TOKEN != 'your_github_personal_access_token_here' else '[X] Not set or placeholder'}")
    print(f"   GITHUB_OWNER: {'[OK] ' + GITHUB_OWNER if GITHUB_OWNER else '[X] Not set'}")
    print(f"   GITHUB_REPO: {'[OK] ' + GITHUB_REPO if GITHUB_REPO else '[X] Not set'}")
    print()
    
    if not GITHUB_TOKEN or GITHUB_TOKEN == "your_github_personal_access_token_here":
        print("[ERROR] GitHub token not configured!")
        print()
        print("[INFO] How to get a GitHub token:")
        print("   1. Go to: https://github.com/settings/tokens")
        print("   2. Click 'Generate new token (classic)'")
        print("   3. Select scopes: 'public_repo' (or 'repo' for private)")
        print("   4. Copy the token and add it to your .env file:")
        print("      GITHUB_TOKEN=ghp_your_token_here")
        print()
        return False
    
    if not GITHUB_OWNER or not GITHUB_REPO:
        print("[ERROR] GitHub owner or repo not configured!")
        print()
        print("[INFO] Update your .env file:")
        print("   GITHUB_OWNER=your_username")
        print("   GITHUB_REPO=your_repository_name")
        print()
        return False
    
    # Test API connection
    print("[TEST] Testing GitHub API connection...")
    headers = {
        "Authorization": f"token {GITHUB_TOKEN}",
        "Accept": "application/vnd.github.v3+json",
        "User-Agent": "IssueAssign-Server"
    }
    
    try:
        # Test authentication
        print("   Testing authentication...")
        async with httpx.AsyncClient() as client:
            response = await client.get(
                "https://api.github.com/user",
                headers=headers,
                timeout=10.0
            )
            
            if response.status_code == 200:
                user_data = response.json()
                print(f"   [OK] Authenticated as: {user_data.get('login', 'Unknown')}")
            elif response.status_code == 401:
                print("   [ERROR] Authentication failed! Check your token.")
                return False
            else:
                print(f"   [ERROR] Unexpected error: {response.status_code}")
                print(f"   Response: {response.text[:200]}")
                return False
            
            # Test repository access
            print()
            print(f"[TEST] Testing repository access: {GITHUB_OWNER}/{GITHUB_REPO}...")
            repo_url = f"https://api.github.com/repos/{GITHUB_OWNER}/{GITHUB_REPO}"
            response = await client.get(repo_url, headers=headers, timeout=10.0)
            
            if response.status_code == 200:
                repo_data = response.json()
                print(f"   [OK] Repository found: {repo_data.get('full_name')}")
                print(f"   [INFO] Visibility: {repo_data.get('visibility', 'unknown')}")
                print(f"   [INFO] Stars: {repo_data.get('stargazers_count', 0)}")
            elif response.status_code == 404:
                print("   [ERROR] Repository not found!")
                print(f"   Check that '{GITHUB_OWNER}/{GITHUB_REPO}' exists and is accessible.")
                return False
            elif response.status_code == 403:
                print("   [ERROR] Access forbidden!")
                print("   Your token might not have permission to access this repository.")
                return False
            else:
                print(f"   [ERROR] Error: {response.status_code}")
                print(f"   Response: {response.text[:200]}")
                return False
            
            # Fetch issues
            print()
            print("[TEST] Fetching issues...")
            issues_url = f"{repo_url}/issues"
            response = await client.get(
                issues_url,
                headers=headers,
                params={"state": "open", "per_page": 10},
                timeout=10.0
            )
            
            if response.status_code == 200:
                issues = response.json()
                print(f"   [OK] Found {len(issues)} open issues")
                
                if issues:
                    print()
                    print("   Sample issues:")
                    for i, issue in enumerate(issues[:5], 1):
                        print(f"   {i}. #{issue.get('number')}: {issue.get('title', 'No title')[:50]}")
                        print(f"      Labels: {', '.join([l['name'] for l in issue.get('labels', [])]) or 'None'}")
                else:
                    print("   [INFO] No open issues found in this repository.")
            else:
                print(f"   [ERROR] Error fetching issues: {response.status_code}")
                print(f"   Response: {response.text[:200]}")
                return False
            
            print()
            print("=" * 60)
            print("[SUCCESS] All tests passed! Your GitHub integration is ready.")
            print("=" * 60)
            print()
            print("[NEXT STEPS]")
            print("   1. Your server should be running at http://127.0.0.1:8000")
            print("   2. Go to http://127.0.0.1:8000/docs")
            print("   3. Use POST /fetch-issues to fetch and store issues")
            print("   4. Use POST /assign-issues to assign them to developers")
            print()
            return True
            
    except httpx.TimeoutException:
        print("   [ERROR] Connection timeout. Check your internet connection.")
        return False
    except Exception as e:
        print(f"   [ERROR] Error: {str(e)}")
        return False

if __name__ == "__main__":
    import asyncio
    success = asyncio.run(test_github_connection())
    sys.exit(0 if success else 1)
