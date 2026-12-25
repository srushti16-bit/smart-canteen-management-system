#!/usr/bin/env python3
"""Auto-register/login helper

Creates `frontend/autologin.html` that sets `localStorage.token` and `localStorage.user`
then opens the page in the default browser so you are automatically taken to the
`student-dashboard.html` as a logged in user.

Usage (from repo root):
    python backend/scripts/auto_login.py

Notes:
- Requires the backend server to be running at http://localhost:5000
"""
import os
import json
import time
import sys

try:
    import requests
except Exception:
    print("Missing dependency 'requests'. Install with: pip install -r backend/requirements.txt")
    raise


BASE = "http://localhost:5000/api"
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
FRONTEND_DIR = os.path.join(PROJECT_ROOT, 'frontend')

TEST_EMAIL = 'test@example.com'
TEST_PASS = 'pass'


def register(email=TEST_EMAIL, password=TEST_PASS):
    payload = {
        'name': 'Test User',
        'email': email,
        'password': password,
        'phone': '1234567890',
        'role': 'student'
    }
    try:
        r = requests.post(f"{BASE}/register", json=payload, timeout=5)
        if r.status_code == 201:
            print('Registration successful')
            return True
        elif r.status_code == 400 and 'Email already registered' in r.text:
            print('Email already registered — continuing to login')
            return True
        else:
            print('Registration response:', r.status_code, r.text)
            return False
    except Exception as e:
        print('Registration failed:', str(e))
        return False


def login(email=TEST_EMAIL, password=TEST_PASS):
    try:
        r = requests.post(f"{BASE}/login", json={'email': email, 'password': password}, timeout=5)
        if r.ok:
            return r.json()
        else:
            print('Login failed:', r.status_code, r.text)
            return None
    except Exception as e:
        print('Login request failed:', str(e))
        return None


def write_autologin(token, user):
    target = os.path.join(FRONTEND_DIR, 'autologin.html')
    token_js = json.dumps(token)
    user_js = json.dumps(user)

    # Build HTML without f-string to avoid JS braces colliding with Python f-string
    html = ("<!doctype html>\n"
            "<html>\n"
            "  <head>\n"
            "    <meta charset=\"utf-8\">\n"
            "    <title>Auto Login</title>\n"
            "  </head>\n"
            "  <body>\n"
            "    <script>\n"
            "      // Set token and user in localStorage then redirect\n"
            "      var token = " + token_js + ";\n"
            "      var user = " + user_js + ";\n"
            "      localStorage.setItem('token', token);\n"
            "      localStorage.setItem('user', JSON.stringify(user));\n"
            "      // Small delay so the browser persists storage, then redirect\n"
            "      setTimeout(function(){ location.href = 'student-dashboard.html'; }, 200);\n"
            "    </script>\n"
            "    <p>Logging in... If you are not redirected, open "
            "<a href=\"student-dashboard.html\">student-dashboard.html</a>.</p>\n"
            "  </body>\n"
            "</html>\n")

    with open(target, 'w', encoding='utf-8') as f:
        f.write(html)

    print('Wrote autologin to', target)
    return target



def open_in_browser(path):
    try:
        if sys.platform.startswith('win'):
            os.startfile(path)
        elif sys.platform.startswith('darwin'):
            os.system(f'open "{path}"')
        else:
            os.system(f'xdg-open "{path}"')
    except Exception as e:
        print('Failed to open browser automatically:', e)


def main():
    print('Auto-login helper starting...')
    if not register():
        print('Registration step did not succeed; aborting.')
        return

    time.sleep(0.5)
    res = login()
    if not res:
        print('Login failed; aborting.')
        return

    token = res.get('token')
    user = res.get('user')
    if not token or not user:
        print('Login response did not contain token/user:', res)
        return

    path = write_autologin(token, user)
    open_in_browser(path)


if __name__ == '__main__':
    main()
