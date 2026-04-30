from __future__ import annotations

from app.shared.kernel.security import hash_password, verify_password


class PasswordHasher:
    def hash(self, plain: str) -> str:
        return hash_password(plain)

    def verify(self, plain: str, hashed: str) -> bool:
        return verify_password(plain, hashed)
