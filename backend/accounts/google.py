"""Sign in with Google: OpenID Connect, code flow with PKCE.

The browser goes to Google and comes back with a code. The server swaps the code for the
person's details directly with Google, so nothing the browser sends is taken on trust.
"""
import base64
import hashlib
import json
import secrets
import time
from urllib.parse import urlencode

import httpx
from django.conf import settings

FLOW, PENDING, FRESH = "google_flow", "google_pending", "google_at"
FLOW_SECONDS = 10 * 60
PENDING_SECONDS = 30 * 60
FRESH_SECONDS = 10 * 60


class GoogleProblem(Exception):
    pass


def enabled():
    return bool(settings.GOOGLE_CLIENT_ID and settings.GOOGLE_CLIENT_SECRET)


def redirect_uri():
    return f"{settings.WEB_ORIGIN}/api/v1/auth/google/callback"


def safe_next(value):
    """Only paths on this site."""
    ok = value.startswith("/") and value[1:2] not in {"/", "\\"} and value.isprintable()
    return value if ok else "/"


def begin(request, next_path):
    flow = {"state": secrets.token_urlsafe(32), "nonce": secrets.token_urlsafe(32),
            "verifier": secrets.token_urlsafe(64), "next": safe_next(next_path), "at": time.time()}
    request.session[FLOW] = flow
    challenge = base64.urlsafe_b64encode(hashlib.sha256(flow["verifier"].encode()).digest()).rstrip(b"=").decode()
    return f"{settings.GOOGLE_AUTH_URL}?" + urlencode({
        "client_id": settings.GOOGLE_CLIENT_ID, "redirect_uri": redirect_uri(), "response_type": "code",
        "scope": "openid email profile", "state": flow["state"], "nonce": flow["nonce"],
        "code_challenge": challenge, "code_challenge_method": "S256", "prompt": "select_account",
    })


def finish(request):
    """Check the answer from Google. Returns who it is and where they were going."""
    flow = request.session.pop(FLOW, None)
    state = request.query_params.get("state", "")
    if not flow or time.time() - flow["at"] > FLOW_SECONDS or not secrets.compare_digest(
            state.encode(), flow["state"].encode()):
        raise GoogleProblem("state")
    code = request.query_params.get("code")
    if not code:
        raise GoogleProblem("cancelled")
    try:
        answer = httpx.post(settings.GOOGLE_TOKEN_URL, timeout=10, data={
            "client_id": settings.GOOGLE_CLIENT_ID, "client_secret": settings.GOOGLE_CLIENT_SECRET,
            "code": code, "code_verifier": flow["verifier"], "grant_type": "authorization_code",
            "redirect_uri": redirect_uri()})
        answer.raise_for_status()
        # This came straight from Google over HTTPS, so its signature need not be checked again.
        body = answer.json()["id_token"].split(".")[1]
        claims = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
    except (httpx.HTTPError, ValueError, KeyError, IndexError, AttributeError, TypeError) as exc:
        raise GoogleProblem("exchange") from exc
    if not (
        isinstance(claims, dict)
        and claims.get("iss") in {"https://accounts.google.com", "accounts.google.com"}
        and claims.get("aud") == settings.GOOGLE_CLIENT_ID
        and isinstance(claims.get("exp"), (int, float)) and claims["exp"] > time.time()
        and claims.get("nonce") == flow["nonce"]
        and claims.get("sub") and claims.get("email") and claims.get("email_verified") is True
    ):
        raise GoogleProblem("claims")
    who = {"sub": str(claims["sub"]), "email": str(claims["email"]).lower(),
           "name": str(claims.get("name") or "")[:60], "next": flow["next"], "at": time.time()}
    return who, flow["next"]


def pending(request):
    """Someone Google has vouched for who has no account here yet, or has not linked it."""
    who = request.session.get(PENDING)
    return who if who and time.time() - who["at"] < PENDING_SECONDS else None


def recently_confirmed(request):
    return time.time() - request.session.get(FRESH, 0) < FRESH_SECONDS
