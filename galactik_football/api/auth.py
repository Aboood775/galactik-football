"""Who is calling the API: verifies Supabase Auth access tokens (sign-in happens in the app).

Tokens are ES256 JWTs signed by the Supabase project; the public keys come from its JWKS
endpoint and are cached, so verifying a request sends nothing to Supabase. Only accounts
created from the Galactik Football app (``user_metadata.app``) are accepted, because the
Supabase project can be shared with other apps.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import jwt

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class User:
    id: str
    email: str


class AuthError(Exception):
    pass


Verifier = Callable[[str], User]


def supabase_verifier(supabase_url: str, required_app: str | None) -> Verifier:
    jwks = jwt.PyJWKClient(
        f"{supabase_url.rstrip('/')}/auth/v1/.well-known/jwks.json", cache_keys=True
    )

    def verify(token: str) -> User:
        try:
            key = jwks.get_signing_key_from_jwt(token).key
            # leeway: a laptop clock a minute or two behind would see a fresh token as
            # "issued in the future" and refuse it
            claims: dict[str, Any] = jwt.decode(
                token, key, algorithms=["ES256", "RS256"], audience="authenticated", leeway=120
            )
        except jwt.PyJWTError as e:
            log.info("token refused: %s", e)
            raise AuthError(f"invalid token: {e}") from None
        meta = claims.get("user_metadata") or {}
        flag = required_app.replace("-", "_") if required_app else None
        if required_app and meta.get("app") != required_app and meta.get(flag) is not True:
            log.info("token refused: account not marked for %s", required_app)
            raise AuthError("account not created for this app")
        return User(id=str(claims["sub"]), email=str(claims.get("email") or ""))

    return verify
