import os
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL") or "sqlite:///./lms_local.db"
if "@host:" in DATABASE_URL or "username:password" in DATABASE_URL:
    DATABASE_URL = "sqlite:///./lms_local.db"
JWT_SECRET = os.getenv("JWT_SECRET")

# 100ms video conferencing configuration
HMS_APP_ACCESS_KEY = os.getenv("HMS_APP_ACCESS_KEY")
HMS_APP_SECRET = os.getenv("HMS_APP_SECRET")
HMS_SUBDOMAIN = os.getenv("HMS_SUBDOMAIN")   # e.g. "myapp" (from 100ms dashboard)
JITSI_DOMAIN = os.getenv("JITSI_DOMAIN")
