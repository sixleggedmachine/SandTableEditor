"""Signing in: the page asks for EDITOR_PASSWORD once and gets a cookie.

The cookie holds an end date and a signature. The signing key lives in DATA/secrets/session.key,
so a restart or an update of the container keeps everyone signed in, and the password is part of
the signature, so changing it signs everyone out.
"""
import hashlib
import hmac
import http.cookies
import secrets
import threading
import time

import config
from config import SECRETS, ApiError, write_atomic

COOKIE = "sand_session"
KEEP = 30 * 86400                   # seconds a sign-in lasts with "keep me signed in"
SHORT = 12 * 3600                   # and without: also gone when the browser closes
TRIES, WAIT = 5, 30                 # wrong passwords before a pause, and seconds of pause
LOCK = threading.Lock()
FAILS = {}                          # address: (how many, time of the last one)


def _key():
    path = SECRETS / "session.key"
    try:
        key = path.read_bytes()
    except FileNotFoundError:
        key = b""
    if len(key) < 32:
        with LOCK:
            if not path.exists() or path.stat().st_size < 32:
                write_atomic(path, secrets.token_bytes(32), mode=0o600)
            key = path.read_bytes()
    return key


def _sign(text):
    lock = hashlib.sha256(config.PASSWORD.encode()).digest()
    return hmac.new(_key() + lock, text.encode(), hashlib.sha256).hexdigest()


def allowed(headers):
    if not config.PASSWORD:
        return True
    try:
        jar = http.cookies.SimpleCookie(headers.get("Cookie", ""))
    except http.cookies.CookieError:
        return False
    if COOKIE not in jar:
        return False
    body, _, sig = jar[COOKIE].value.rpartition(".")
    if not body or not hmac.compare_digest(sig.encode(), _sign(body).encode()):
        return False
    end = body.partition(".")[0]
    return end.isdigit() and int(end) > time.time()


def sign_in(body, address, secure):
    """The Set-Cookie value for a right password."""
    if not config.PASSWORD:
        return None
    now = time.time()
    with LOCK:
        for a in [a for a, (_, at) in FAILS.items() if now - at > 900]:
            del FAILS[a]
        count, at = FAILS.get(address, (0, 0))
        left = at + WAIT - now
        if count >= TRIES and left > 0:
            raise ApiError(429, "Too many wrong passwords. Try again in %d seconds." % (int(left) + 1))
        if not hmac.compare_digest(str(body.get("password") or "").encode(), config.PASSWORD.encode()):
            FAILS[address] = (count + 1, now)
            raise ApiError(403, "That password is not right.")
        FAILS.pop(address, None)
    keep = bool(body.get("keep"))
    text = "%d.%s" % (now + (KEEP if keep else SHORT), secrets.token_hex(8))
    return _cookie("%s.%s" % (text, _sign(text)), KEEP if keep else None, secure)


def sign_out(secure):
    return _cookie("", 0, secure)


def _cookie(value, age, secure):
    return "%s=%s; Path=/; HttpOnly; SameSite=Lax%s%s" % (
        COOKIE, value, "" if age is None else "; Max-Age=%d" % age, "; Secure" if secure else "")
