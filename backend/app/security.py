import secrets

from cryptography.fernet import Fernet
from itsdangerous import BadSignature, URLSafeTimedSerializer

from app.config import settings

_fernet = Fernet(settings.token_encryption_key.encode())
_state = URLSafeTimedSerializer(settings.state_secret, salt="ig-oauth-state")


def encrypt(plain: str) -> str:
    return _fernet.encrypt(plain.encode()).decode()


def decrypt(token: str) -> str:
    return _fernet.decrypt(token.encode()).decode()


def make_state() -> str:
    """Signed, time-limited value sent to Instagram and checked on return (CSRF guard)."""
    return _state.dumps({"n": secrets.token_urlsafe(8)})


def state_is_valid(value: str, max_age: int = 600) -> bool:
    try:
        _state.loads(value, max_age=max_age)
        return True
    except BadSignature:  # also covers SignatureExpired
        return False
