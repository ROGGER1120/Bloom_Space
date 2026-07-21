import os
from dotenv import load_dotenv

# Load variables from .env file (ignored if file doesn't exist)
load_dotenv()

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'bloomspace-secret-key-9f3j29d0s'
    BASE_DIR = os.path.abspath(os.path.dirname(__file__))
    DATABASE = os.path.join(BASE_DIR, 'database', 'bloomspace.db')
    UPLOAD_FOLDER = os.path.join(BASE_DIR, 'static', 'uploads')
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16 MB limit

    # Google OAuth 2.0 credentials
    # Set these as environment variables or in a .env file — never hardcode them.
    GOOGLE_CLIENT_ID = os.environ.get('GOOGLE_CLIENT_ID', '')
    GOOGLE_CLIENT_SECRET = os.environ.get('GOOGLE_CLIENT_SECRET', '')
    GOOGLE_DISCOVERY_URL = 'https://accounts.google.com/.well-known/openid-configuration'
