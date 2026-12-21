"""Authentication and RBAC for the Assessment (AMIP) module.

When ASSESSMENT_AUTH_REQUIRED=false (the default for local migration_assistant use),
unauthenticated requests fall back to the local platform_admin user (or the role
specified in the X-Assessment-Role header for RBAC demos). When
ASSESSMENT_AUTH_REQUIRED=true, a valid Bearer JWT is strictly required.
"""

from __future__ import annotations

import os
from datetime import UTC, datetime, timedelta
from typing import Any

import bcrypt
import jwt
from fastapi import Depends, HTTPException, Request

from app.assessment.config import (
    get_admin_credentials,
    get_jwt_secret,
    is_auth_required,
)
from app.assessment.store import db

ROLES = {
    "platform_admin": "Platform Administrator",
    "migration_lead": "Migration Lead",
    "solution_architect": "Solution Architect",
    "app_sme": "Application SME",
    "reviewer": "Reviewer",
    "read_only": "Read Only",
}
A, L, S, M, R, O = ROLES.keys()
PERMISSIONS = {
    "program.create": {A, L},
    "program.edit": {A, L},
    "app.create": {A, L},
    "app.edit": {A, L, S},
    "app.assign": {A, L},
    "answer.edit": {A, L, S, M},
    "doc.upload": {A, L, S, M},
    "extraction.validate": {A, S, M},
    "record.edit": {A, L, S, M},
    "assessment.run": {A, S},
    "assessment.override": {A, S},
    "assessment.review": {A, S},
    "comment.add": {A, L, S, M, R},
    "report.export": {A, L, S, R},
    "info_request.create": {A, L, S},
    "policy.manage": {A},
    "integration.manage": {A},
    "integration.ingest": {A, L, S, M},
    "template.manage": {A},
    "rules.manage": {A},
    "users.manage": {A},
    "audit.view": {A, L},
    "settings.manage": {A},
}
TOKEN_HOURS = 8
MAX_FAILED = 5


def permissions_for(role: str) -> list[str]:
    return sorted(p for p, roles in PERMISSIONS.items() if role in roles)


def hash_password(pw: str) -> str:
    return bcrypt.hashpw(pw.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(pw: str, hashed: str) -> bool:
    return bcrypt.checkpw(pw.encode("utf-8"), hashed.encode("utf-8"))


def issue_token(user_id: str) -> str:
    exp = datetime.now(tz=UTC) + timedelta(hours=TOKEN_HOURS)
    return jwt.encode(
        {"sub": user_id, "exp": exp, "iss": "amip"},
        get_jwt_secret(),
        algorithm="HS256",
    )


class LocalPasswordProvider:
    """Replaceable provider. An OIDC provider can implement the same authenticate() contract."""

    name = "local"

    async def authenticate(self, email: str, password: str) -> dict[str, Any]:
        user = await db.users.find_one({"email": email.lower().strip()})
        if not user or not user.get("active", True):
            raise HTTPException(401, "Invalid email or password")
        locked = user.get("locked_until")
        if locked and locked > datetime.now(tz=UTC).isoformat():
            raise HTTPException(
                423,
                "Account temporarily locked after failed attempts. Try again in 15 minutes.",
            )
        if not verify_password(password, user["password_hash"]):
            failed = user.get("failed_logins", 0) + 1
            upd: dict[str, Any] = {"failed_logins": failed}
            if failed >= MAX_FAILED:
                upd = {
                    "failed_logins": 0,
                    "locked_until": (datetime.now(tz=UTC) + timedelta(minutes=15)).isoformat(),
                }
            await db.users.update_one({"id": user["id"]}, {"$set": upd})
            raise HTTPException(401, "Invalid email or password")
        await db.users.update_one(
            {"id": user["id"]},
            {"$set": {"failed_logins": 0, "locked_until": None}},
        )
        return user


AUTH_PROVIDERS = {"local": LocalPasswordProvider()}


def provider() -> LocalPasswordProvider:
    return AUTH_PROVIDERS[os.environ.get("AUTH_PROVIDER", "local")]


async def _default_local_user(role_override: str | None = None) -> dict[str, Any]:
    role = role_override if role_override in ROLES else "platform_admin"
    if role != "platform_admin":
        demo = await db.users.find_one({"role": role, "active": True}, {"_id": 0, "password_hash": 0})
        if demo:
            return demo
    admin_email, _ = get_admin_credentials()
    admin = await db.users.find_one(
        {"email": admin_email.lower()}, {"_id": 0, "password_hash": 0}
    )
    if admin:
        if role != "platform_admin":
            progs = await db.migration_programs.find({}, {"id": 1}).to_list(200)
            return {
                **admin,
                "role": role,
                "name": f"Local {ROLES[role]}",
                "program_ids": [p["id"] for p in progs],
            }
        return admin
    progs = await db.migration_programs.find({}, {"id": 1}).to_list(200)
    return {
        "id": "usr_local_admin",
        "email": admin_email.lower(),
        "name": f"Local {ROLES[role]}",
        "role": role,
        "program_ids": [p["id"] for p in progs],
        "active": True,
        "created_at": datetime.now(tz=UTC).isoformat(),
    }


async def current_user(request: Request) -> dict[str, Any]:
    header = request.headers.get("Authorization", "")
    if header.startswith("Bearer "):
        try:
            payload = jwt.decode(
                header[7:],
                get_jwt_secret(),
                algorithms=["HS256"],
                issuer="amip",
            )
        except jwt.PyJWTError as exc:
            raise HTTPException(401, "Session expired or invalid") from exc
        user = await db.users.find_one({"id": payload["sub"]}, {"_id": 0, "password_hash": 0})
        if not user or not user.get("active", True):
            raise HTTPException(401, "Account inactive")
        return user
    if not is_auth_required():
        role_hdr = request.headers.get("X-Assessment-Role", "").strip()
        return await _default_local_user(role_hdr or None)
    raise HTTPException(401, "Not authenticated")


def require(perm: str):
    async def check(user: dict[str, Any] = Depends(current_user)) -> dict[str, Any]:  # noqa: B008
        if user["role"] not in PERMISSIONS[perm]:
            raise HTTPException(403, "You do not have permission for this action")
        return user

    return check


def is_admin(user: dict[str, Any]) -> bool:
    return user["role"] == A


def program_scope(user: dict[str, Any]) -> dict[str, Any]:
    return {} if is_admin(user) else {"program_id": {"$in": user.get("program_ids", [])}}


def check_program(user: dict[str, Any], program_id: str) -> None:
    if not (is_admin(user) or program_id in user.get("program_ids", [])):
        raise HTTPException(404, "Program not found")


async def load_app(app_id: str, user: dict[str, Any]) -> dict[str, Any]:
    app = await db.applications.find_one({"id": app_id, **program_scope(user)}, {"_id": 0})
    if not app:
        raise HTTPException(404, "Application not found")
    return app


def public_user(u: dict[str, Any]) -> dict[str, Any]:
    return {
        k: u.get(k)
        for k in ["id", "email", "name", "role", "program_ids", "active", "created_at"]
    } | {"role_label": ROLES.get(u.get("role", ""), u.get("role"))}
