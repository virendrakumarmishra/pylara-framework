# pylara-framework/src/pylara/Auth/Hash.py
import base64
import hashlib
import hmac
import secrets


class Hash:
    ALGORITHM = "pbkdf2_sha256"
    ITERATIONS = 260_000

    @classmethod
    def make(cls, password: str) -> str:
        """Hash a plain-text password with a unique cryptographic salt."""
        salt = secrets.token_hex(16)
        dk = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt.encode("utf-8"),
            cls.ITERATIONS,
        )
        b64_hash = base64.b64encode(dk).decode("ascii")
        return f"{cls.ALGORITHM}${cls.ITERATIONS}${salt}${b64_hash}"

    @classmethod
    def check(cls, password: str, hashed_value: str) -> bool:
        """Verify a plain-text password against a stored hash."""
        try:
            algorithm, iterations_str, salt, stored_hash = hashed_value.split("$", 3)
            if algorithm != cls.ALGORITHM:
                return False
            dk = hashlib.pbkdf2_hmac(
                "sha256",
                password.encode("utf-8"),
                salt.encode("utf-8"),
                int(iterations_str),
            )
            computed_hash = base64.b64encode(dk).decode("ascii")
            return hmac.compare_digest(computed_hash, stored_hash)
        except (ValueError, TypeError):
            return False