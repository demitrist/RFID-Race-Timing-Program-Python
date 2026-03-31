"""
Google OAuth authentication service for desktop applications
"""

import sys
import json
import logging
import webbrowser
import os
from typing import Optional, Dict, Any, Tuple
from pathlib import Path
from datetime import datetime

from PyQt6.QtCore import QObject, pyqtSignal
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

logger = logging.getLogger(__name__)


def get_credentials_path(filename: str = 'credentials.json') -> str:
    """Resolve credentials file path for frozen and unfrozen execution."""
    if getattr(sys, 'frozen', False):
        base = sys._MEIPASS  # PyInstaller temp extraction dir
    else:
        base = os.path.dirname(__file__)
    return os.path.join(base, 'credentials', filename)


class GoogleAuthService(QObject):
    """
    Google OAuth authentication service for desktop applications
    
    Handles OAuth flow for desktop apps, token storage, and API client creation.
    Uses local HTTP server for OAuth callback.
    """
    
    # Signals
    authentication_changed = pyqtSignal(bool)  # True if authenticated
    authentication_error = pyqtSignal(str)  # Error message
    
    # OAuth scopes needed for Google Sheets and userinfo
    SCOPES = [
        'https://www.googleapis.com/auth/spreadsheets',  # Read/write access for results upload
        'https://www.googleapis.com/auth/userinfo.email',
        'openid'
    ]
    
    def __init__(self, credentials_file: Optional[str] = None):
        super().__init__()
        self.credentials_file = credentials_file or self._get_client_secrets_path()
        self.token_file = self._get_token_file_path()
        self._credentials: Optional[Credentials] = None
        self._authenticated = False
        
        logger.info(f"GoogleAuthService initialized with token file: {self.token_file}")
    
    def _get_client_secrets_path(self) -> str:
        """Get default OAuth client credentials file path"""
        # For desktop apps, we'll use a built-in client ID
        # In production, this should be replaced with your own client credentials
        return get_credentials_path('oauth_client.json')
    
    def _get_token_file_path(self) -> str:
        """Get secure token storage path"""
        # Store tokens in user's data directory
        import os
        app_data_dir = os.environ.get('APPDATA', os.path.expanduser('~'))
        token_dir = Path(app_data_dir) / 'ChipTimer' / 'tokens'
        token_dir.mkdir(parents=True, exist_ok=True)
        return str(token_dir / 'google_sheets_token.json')
    
    def is_authenticated(self) -> bool:
        """Check if user is authenticated"""
        # Load credentials if not already loaded
        if not self._credentials:
            self._credentials = self._load_credentials()
        
        if not self._credentials:
            return False
        
        # Check if credentials are valid and not expired
        if self._credentials.valid:
            self._authenticated = True
            return True
        
        # Try to refresh if expired
        if self._credentials.expired and self._credentials.refresh_token:
            try:
                self._credentials.refresh(Request())
                self._save_credentials(self._credentials)
                logger.info("Credentials refreshed successfully")
                self._authenticated = True
                return True
            except Exception as e:
                logger.error(f"Failed to refresh credentials: {e}")
                return False
        
        return False
    
    def get_user_email(self) -> Optional[str]:
        """Get authenticated user's email address"""
        if not self.is_authenticated():
            return None
        try:
            service = build('oauth2', 'v2', credentials=self._credentials)
            user_info = service.userinfo().get().execute()
            return user_info.get('email')
        except Exception as e:
            logger.error(f"Failed to get user email: {e}")
            return None
    
    def get_authenticated_sheets_client(self):
        """
        Get authenticated Google Sheets API client for write operations
        
        Returns:
            Google Sheets API service instance or None if not authenticated
        """
        if not self.is_authenticated():
            logger.warning("Not authenticated - cannot get Sheets client")
            return None
        
        try:
            from googleapiclient.discovery import build
            return build('sheets', 'v4', credentials=self._credentials)
        except Exception as e:
            logger.error(f"Failed to create Sheets client: {e}")
            return None
    
    def authenticate(self) -> bool:
        """
        Authenticate user using OAuth flow
        
        Returns:
            True if authentication successful, False otherwise
        """
        try:
            logger.info("Starting Google OAuth authentication")
            
            # Try to load existing credentials
            credentials = self._load_credentials()
            
            if credentials and credentials.valid:
                self._credentials = credentials
                self._authenticated = True
                logger.info("Using valid existing credentials")
            elif credentials and credentials.expired and credentials.refresh_token:
                logger.info("Refreshing expired credentials")
                try:
                    credentials.refresh(Request())
                    self._save_credentials(credentials)
                    self._credentials = credentials
                    self._authenticated = True
                    logger.info("Credentials refreshed successfully")
                except Exception as refresh_error:
                    logger.error(f"Failed to refresh credentials: {refresh_error}")
                    # Delete invalid token and start new OAuth flow
                    try:
                        import os
                        os.remove(self.token_file)
                        logger.info("Removed invalid token file")
                    except Exception:
                        pass
                    # Start new OAuth flow
                    credentials = self._run_oauth_flow()
                    if credentials:
                        self._save_credentials(credentials)
                        self._credentials = credentials
                        self._authenticated = True
                    else:
                        self._authenticated = False
            else:
                logger.info("Starting new OAuth flow")
                credentials = self._run_oauth_flow()
                if credentials:
                    self._save_credentials(credentials)
                    self._credentials = credentials
                    self._authenticated = True
                else:
                    self._authenticated = False
            
            self.authentication_changed.emit(self._authenticated)
            return self._authenticated
            
        except Exception as e:
            logger.error(f"Authentication failed: {e}")
            self.authentication_error.emit(f"Authentication failed: {str(e)}")
            self._authenticated = False
            self.authentication_changed.emit(False)
            return False
    
    def sign_in(self) -> bool:
        """
        Public method to sign in user (alias for authenticate)
        
        Returns:
            True if authentication successful, False otherwise
        """
        return self.authenticate()
    
    def _load_credentials(self) -> Optional[Credentials]:
        """Load credentials from token file"""
        try:
            if Path(self.token_file).exists():
                with open(self.token_file, 'r') as token:
                    token_data = json.load(token)
                    
                    # Handle legacy token format (convert "token" to "access_token")
                    if 'token' in token_data and 'access_token' not in token_data:
                        token_data['access_token'] = token_data.pop('token')
                        logger.info("Converted legacy token format")
                        # Save the corrected format
                        self._save_credentials(Credentials.from_authorized_user_info(token_data, self.SCOPES))
                    
                    # Validate token structure
                    if not isinstance(token_data, dict) or 'access_token' not in token_data:
                        logger.error("Invalid token format, clearing file")
                        try:
                            os.remove(self.token_file)
                            logger.info("Removed invalid token file")
                        except Exception:
                            pass
                        return None
                    
                    # Check if token has required fields
                    if not all(key in token_data for key in ['access_token', 'refresh_token', 'client_id', 'client_secret']):
                        logger.error("Token missing required fields, clearing file")
                        try:
                            os.remove(self.token_file)
                            logger.info("Removed invalid token file")
                        except Exception:
                            pass
                        return None
                    
                    credentials = Credentials.from_authorized_user_info(token_data, self.SCOPES)
                    
                    # Validate token expiry
                    if credentials.expiry and credentials.expiry < datetime.now():
                        logger.warning("Token expired, attempting refresh")
                        try:
                            credentials.refresh(Request())
                            self._save_credentials(credentials)
                            logger.info("Token refreshed successfully")
                        except Exception as e:
                            logger.error(f"Failed to refresh token: {e}")
                            # Continue with expired token anyway
                    else:
                        self._credentials = credentials
                        logger.info("Loaded valid credentials")
                    
                    return credentials
        except Exception as e:
            logger.error(f"Failed to load credentials: {e}")
            return None
    
    def _save_credentials(self, credentials: Credentials) -> None:
        """Save credentials to token file"""
        try:
            token_data = {
                'token': credentials.token,
                'refresh_token': credentials.refresh_token,
                'token_uri': credentials.token_uri,
                'client_id': credentials.client_id,
                'client_secret': credentials.client_secret,
                'scopes': credentials.scopes,
                'expiry': credentials.expiry.isoformat() if credentials.expiry else None
            }
            
            with open(self.token_file, 'w') as token:
                json.dump(token_data, token)
            
            logger.info("Credentials saved successfully")
        except Exception as e:
            logger.error(f"Failed to save credentials: {e}")
    
    def _run_oauth_flow(self) -> Optional[Credentials]:
        """Run OAuth flow for desktop application using system browser only"""
        try:
            # For desktop apps, we need to use a client ID configured for installed apps
            # Create a flow with required scopes
            flow = InstalledAppFlow.from_client_config(
                self._get_client_config(), 
                self.SCOPES
            )
            
            # Use system browser only - no GUI components
            # This will open the default system browser for authentication
            # Use a specific port to avoid conflicts
            credentials = flow.run_local_server(
                port=8080,  # Use fixed port to avoid conflicts
                prompt='consent',
                access_type='offline',
                open_browser=True  # Ensure system browser is used
            )
            
            logger.info("OAuth flow completed successfully")
            return credentials
            
        except Exception as e:
            logger.error(f"OAuth flow failed: {e}")
            self.authentication_error.emit(f"OAuth flow failed: {str(e)}")
            return None
    
    def _get_client_config(self) -> Dict[str, Any]:
        """
        Get OAuth client configuration
        
        For production, this should use your own Google OAuth client credentials.
        Now using user's actual client credentials.
        """
        return {
            "installed": {
                "client_id": "1040471596197-etc9bqh7l29j3ooq43nc69bj5o89ko67.apps.googleusercontent.com",
                "project_id": "chip-timer-sync",
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": "https://oauth2.googleapis.com/token",
                "auth_provider_x509_cert_url": "https://www.googleapis.com/oauth2/v1/certs",
                "client_secret": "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",  # User's actual client secret
                "redirect_uris": ["http://localhost:8080"]
            }
        }
    
    def get_credentials(self) -> Optional[Credentials]:
        """Get current credentials for API calls"""
        return self._credentials


# Global instance for app-wide access
_google_auth_service: Optional[GoogleAuthService] = None


def get_google_auth_service() -> GoogleAuthService:
    """Get the global Google auth service instance"""
    global _google_auth_service
    if _google_auth_service is None:
        _google_auth_service = GoogleAuthService()
    return _google_auth_service
