"""Small, signed daily quiz tokens. No user identity or answers in the token."""
import base64
import hashlib
import hmac
import json
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
MAX_QUESTIONS = 3


def india_day(now=None):
    return (now or datetime.now(timezone.utc)).astimezone(IST).date().isoformat()


def daily_ids(day, ids, count=MAX_QUESTIONS):
    return sorted(set(ids), key=lambda i: hashlib.sha256(f'{day}:{i}'.encode()).digest())[:count]


def revision(rows):
    return hashlib.sha256(json.dumps(rows, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest()


def make_token(secret, day, ids, rev):
    body = base64.urlsafe_b64encode(json.dumps([day, ids, rev], separators=(',', ':')).encode()).decode().rstrip('=')
    sig = hmac.new(secret.encode(), ('daily-challenge:' + body).encode(), hashlib.sha256).hexdigest()
    return body + '.' + sig


def read_token(secret, token, day):
    try:
        body, sig = token.split('.', 1)
        expected = hmac.new(secret.encode(), ('daily-challenge:' + body).encode(), hashlib.sha256).hexdigest()
        if len(token) > 512 or not hmac.compare_digest(expected, sig):
            raise ValueError()
        date, ids, rev = json.loads(base64.urlsafe_b64decode(body + '=' * (-len(body) % 4)))
        if date != day or not isinstance(ids, list) or not 1 <= len(ids) <= MAX_QUESTIONS or any(type(i) is not int or i < 1 for i in ids) or len(set(ids)) != len(ids) or not isinstance(rev, str) or len(rev) != 64:
            raise ValueError()
        return ids, rev
    except (ValueError, TypeError, UnicodeError, OverflowError):
        raise ValueError('Invalid or expired daily challenge') from None
