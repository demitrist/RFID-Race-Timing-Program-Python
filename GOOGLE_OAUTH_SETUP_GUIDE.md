# Google OAuth Setup Guide for ChipTimer

## 🚨 **Important: You Need Your Own OAuth Client**

The demo client credentials in the code are **INVALID** and will cause Error 401. You must create your own Google OAuth client.

## 📋 **Step-by-Step Setup**

### 1. Create Google Cloud Project
1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Click "Select a project" → "New Project"
3. Enter project name: `ChipTimer-Sync`
4. Click "Create"

### 2. Enable Google Sheets API
1. In your project, go to "APIs & Services" → "Library"
2. Search for "Google Sheets API"
3. Click "Enable"

### 3. Create OAuth Credentials
1. Go to "APIs & Services" → "Credentials"
2. Click "+ Create Credentials" → "OAuth client ID"
3. Select "Desktop app"
4. Enter name: `ChipTimer Desktop`
5. Click "Create"

### 4. Get Your Credentials
After creation, you'll see:
- **Client ID**: `1234567890-abcdef.apps.googleusercontent.com`
- **Client Secret**: `GOCSPX-abcdef123456`

### 5. Update Configuration File
Edit `app/core/services/google_auth_service.py` and replace:

```python
def _get_client_config(self) -> Dict[str, Any]:
    return {
        "installed": {
            "client_id": "YOUR_CLIENT_ID_HERE",      # ← Replace this
            "project_id": "chip-timer-sync",
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "auth_provider_x509_cert_url": "https://www.googleapis.com/oauth2/v1/certs",
            "client_secret": "YOUR_CLIENT_SECRET_HERE",  # ← Replace this
            "redirect_uris": ["http://localhost"]
        }
    }
```

## 🗂️ **Alternative: Use Environment Variables**

For better security, you can use environment variables instead of hardcoding:

```python
import os

def _get_client_config(self) -> Dict[str, Any]:
    return {
        "installed": {
            "client_id": os.getenv('GOOGLE_CLIENT_ID', 'YOUR_CLIENT_ID_HERE'),
            "client_secret": os.getenv('GOOGLE_CLIENT_SECRET', 'YOUR_CLIENT_SECRET_HERE'),
            # ... rest of config
        }
    }
```

## 🔗 **Test Your Setup**

1. Set up your Google Sheet with "Participants" worksheet
2. Run the app: `python -m app.main`
3. Go to Settings → Google Sheets
4. Click "Sign in with Google"
5. Should open **only one** browser window
6. Complete OAuth flow
7. Verify status shows "Signed in as (your email)"

## 🛠️ **Troubleshooting**

### Error 401: invalid_client
- **Cause**: Using demo/invalid client credentials
- **Fix**: Replace with your own OAuth client ID/secret

### Multiple Browser Windows
- **Cause**: Port conflicts or multiple auth attempts
- **Fix**: Fixed port 8080, added auth guards

### Redirect URI Mismatch
- **Cause**: OAuth client configured with wrong redirect
- **Fix**: Ensure redirect URI is `http://localhost:8080`

## 📊 **Required Sheet Headers**

Your Google Sheet must have these exact headers in the "Participants" worksheet:

```
Race# | Title | Name | Surname | Gen | Age | Mobile | Email | Town | City | Country | Club | ASA | Lic | Wave | Race Cat | Chip# | Tag#
```

## 🔐 **Security Notes**

- **Never commit** your client secrets to version control
- **Use environment variables** in production
- **Limit scope** to `spreadsheets.readonly` for read-only access
- **Store tokens securely** in app data directory (handled automatically)

## ✅ **Verification Checklist**

- [ ] Created Google Cloud project
- [ ] Enabled Google Sheets API
- [ ] Created Desktop OAuth client
- [ ] Updated client config with your credentials
- [ ] Created Google Sheet with "Participants" worksheet
- [ ] Added required headers to sheet
- [ ] Tested sign-in flow (single browser window)
- [ ] Verified token persistence
- [ ] Tested sheet access

Once configured, the Google Sheets integration will work without the 401 errors and multiple window issues.
