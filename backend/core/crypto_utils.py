"""Utility for encrypting/decrypting sensitive data (API keys)."""

from cryptography.fernet import Fernet
import base64
import hashlib
from config import settings


def _get_fernet() -> Fernet:
    """Derive a Fernet key from the app secret key."""
    # Use SHA-256 to convert any-length secret to a 32-byte key, then base64 encode
    key = hashlib.sha256(settings.SECRET_KEY.encode()).digest()
    return Fernet(base64.urlsafe_b64encode(key))


def encrypt(plaintext: str) -> str:
    """Encrypt a plaintext string."""
    if not plaintext:
        return ""
    f = _get_fernet()
    return f.encrypt(plaintext.encode()).decode()


def decrypt(ciphertext: str) -> str:
    """Decrypt an encrypted string."""
    if not ciphertext:
        return ""
    f = _get_fernet()
    return f.decrypt(ciphertext.encode()).decode()
