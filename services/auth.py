"""Comptes utilisateurs : inscription, connexion, changement de mot de passe.

Les mots de passe ne sont jamais stockés en clair : PBKDF2-HMAC-SHA256 avec sel aléatoire.
Les comptes de démonstration n'ont pas de mot de passe et ne sont accessibles que
via le bouton « Démonstration ».
"""

from __future__ import annotations

import hashlib
import hmac
import os
import re

from database import repositories as repo
from database.demo_data import DEMO_EMAILS, DEMO_NAMES, seed_demo_account
from services.categories import PROFILE_LABELS
from services.models import User

PBKDF2_ITERATIONS = 310_000
MIN_PASSWORD_LENGTH = 8
MAX_NAME_LENGTH = 80
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class AuthError(ValueError):
    """Erreur d'authentification ou de validation, message destiné à l'utilisateur."""


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str | None) -> bool:
    if not stored:
        return False
    try:
        algorithm, iterations, salt_hex, digest_hex = stored.split("$")
        if algorithm != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), int(iterations)
        )
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(digest.hex(), digest_hex)


def validate_email(email: str | None) -> str:
    normalized = (email or "").strip().lower()
    if not _EMAIL_RE.match(normalized) or len(normalized) > 254:
        raise AuthError("Saisissez une adresse e-mail valide.")
    return normalized


def validate_password(password: str | None) -> str:
    if not password or len(password) < MIN_PASSWORD_LENGTH:
        raise AuthError(f"Le mot de passe doit contenir au moins {MIN_PASSWORD_LENGTH} caractères.")
    return password


def register_user(email: str | None, name: str | None, profile: str, password: str | None) -> User:
    email = validate_email(email)
    name = (name or "").strip()
    if not name:
        raise AuthError("Indiquez votre prénom ou le nom à afficher.")
    if len(name) > MAX_NAME_LENGTH:
        raise AuthError(f"Le nom ne peut pas dépasser {MAX_NAME_LENGTH} caractères.")
    if profile not in PROFILE_LABELS:
        raise AuthError("Choisissez un profil valide.")
    validate_password(password)
    try:
        return repo.create_user(email, name, profile, hash_password(password))
    except repo.DuplicateEmailError as exc:
        raise AuthError(str(exc)) from exc


def authenticate(email: str | None, password: str | None) -> User | None:
    try:
        normalized = validate_email(email)
    except AuthError:
        return None
    found = repo.find_user_by_email(normalized)
    if found is None:
        hash_password(password or "")  # même coût de calcul pour limiter les écarts de temps
        return None
    user, stored = found
    if user.is_demo or not verify_password(password or "", stored):
        return None
    return user


def change_password(user_id: int, current: str | None, new: str | None) -> None:
    stored = repo.get_password_hash(user_id)
    if not stored:
        raise AuthError("Ce compte n'utilise pas de mot de passe.")
    if not verify_password(current or "", stored):
        raise AuthError("Le mot de passe actuel est incorrect.")
    validate_password(new)
    repo.update_password_hash(user_id, hash_password(new))


def open_demo_account(profile: str) -> User:
    """Ouvre (et crée au besoin) le compte de démonstration du profil choisi."""
    if profile not in DEMO_EMAILS:
        raise AuthError("Profil de démonstration inconnu.")
    found = repo.find_user_by_email(DEMO_EMAILS[profile])
    if found is not None:
        return found[0]
    user = repo.create_user(DEMO_EMAILS[profile], DEMO_NAMES[profile], profile, None, is_demo=True)
    seed_demo_account(user.id, profile)
    return user
