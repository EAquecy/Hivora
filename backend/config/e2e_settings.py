"""For the browser tests: a stand-in for Google that the tests run themselves."""
from .settings import *  # noqa: F403

GOOGLE_CLIENT_ID = "e2e-client"
GOOGLE_CLIENT_SECRET = "e2e-secret"
GOOGLE_AUTH_URL = "http://localhost:8200/auth"
GOOGLE_TOKEN_URL = "http://localhost:8200/token"
