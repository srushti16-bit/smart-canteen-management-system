#!/usr/bin/env powershell

# Smart Canteen - Quick Start Script (PowerShell)
# Run this script from the project root directory

Write-Host "================================================" -ForegroundColor Cyan
Write-Host "🍽️  Smart Canteen - Quick Start" -ForegroundColor Green
Write-Host "================================================" -ForegroundColor Cyan
Write-Host ""

# Check if backend exists
if (-not (Test-Path "backend")) {
    Write-Host "❌ Error: backend directory not found. Run from project root." -ForegroundColor Red
    exit 1
}

# Start backend server
Write-Host "🚀 Starting backend server..." -ForegroundColor Yellow
Write-Host "   Server URL: http://localhost:5000" -ForegroundColor Cyan
Write-Host "   Keep the terminal window open!" -ForegroundColor Yellow
Write-Host ""

# Start backend in a new PowerShell window
$backendPath = Resolve-Path "backend\app.py"
Start-Process powershell -ArgumentList "-NoExit -Command `"cd '$((Get-Item 'backend').FullName)'; python app.py`""

# Wait for server to start
Start-Sleep -Seconds 3

# Create auto-login page that sets token in localStorage
Write-Host "🔐 Creating auto-login page with demo credentials..." -ForegroundColor Yellow
$autologinHtml = @'
<!doctype html>
<html>
  <head>
    <meta charset="utf-8">
    <title>Smart Canteen - Auto Login</title>
  </head>
  <body style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); display: flex; align-items: center; justify-content: center; min-height: 100vh; margin: 0; font-family: Arial, sans-serif;">
    <div style="text-align: center; color: white;">
      <h2>🍽️ Smart Canteen</h2>
      <p>Logging in as Student...</p>
      <p style="font-size: 14px; opacity: 0.8;">Redirecting to dashboard...</p>
    </div>
    <script>
      // Set demo student credentials in localStorage
      localStorage.setItem('token', 'demo-token-student-' + new Date().getTime());
      localStorage.setItem('user', JSON.stringify({
        id: 1,
        name: 'Demo Student',
        email: 'student@test.com',
        role: 'student'
      }));
      // Redirect to student dashboard after brief delay
      setTimeout(function(){ 
        location.href = 'student-dashboard.html'; 
      }, 500);
    </script>
  </body>
</html>
'@

$autologinPath = Join-Path (Get-Item "frontend").FullName "autologin.html"
Set-Content -Path $autologinPath -Value $autologinHtml -Encoding UTF8

# Open auto-login page in browser (which redirects to dashboard)
Write-Host "🌐 Opening dashboard in your browser..." -ForegroundColor Yellow
Start-Process "file:///$($autologinPath.Replace('\', '/'))"

Write-Host ""
Write-Host "================================================" -ForegroundColor Green
Write-Host "✅ Application started!" -ForegroundColor Green
Write-Host "================================================" -ForegroundColor Green
Write-Host ""
Write-Host "📝 Logged in as:" -ForegroundColor Cyan
Write-Host "   Student: student@test.com (Demo Mode)" -ForegroundColor White
Write-Host ""
Write-Host "🔄 To switch roles:" -ForegroundColor Yellow
Write-Host "   - Press F12 in browser → Console" -ForegroundColor White
Write-Host "   - Run: localStorage.clear()" -ForegroundColor White
Write-Host "   - Go to: login.html" -ForegroundColor White
Write-Host "   - Use: staff@test.com / 123456" -ForegroundColor White
Write-Host ""
Write-Host "📚 For full setup instructions, see README.md" -ForegroundColor Cyan
Write-Host ""
