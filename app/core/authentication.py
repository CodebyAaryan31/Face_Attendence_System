"""Authentication and user management service."""

import sqlite3
from typing import Any, Dict, List, Optional

from app.database.db_manager import DatabaseManager, hash_password, verify_password
from app.database.repositories import UserRepository
from app.utils.validators import validate_required


class AuthenticationService:
    """Handles user login, role checks, and user account management."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db
        self.repo = UserRepository(db)

    def authenticate(self, username: str, password: str) -> Dict[str, Any]:
        uname = validate_required(username, "Username")
        pwd = validate_required(password, "Password")

        user = self.repo.get_by_username(uname)
        if not user or not verify_password(pwd, user["password_hash"]):
            raise ValueError("Invalid username or password.")
        if not user["is_active"]:
            raise ValueError("This user account is deactivated. Contact an administrator.")

        self.repo.log_audit(
            user_id=user["id"],
            username=user["username"],
            action_type="LOGIN",
            entity_type="user",
            entity_id=user["id"],
            details=f"User {user['username']} ({user['role']}) logged in.",
        )

        safe_user = dict(user)
        safe_user.pop("password_hash", None)
        return safe_user

    def list_users(self, include_inactive: bool = False) -> List[Dict[str, Any]]:
        return self.repo.list_users(include_inactive=include_inactive)

    def create_user(
        self,
        username: str,
        password: str,
        full_name: str,
        role: str,
        actor: Dict[str, Any],
    ) -> int:
        if actor.get("role") != "Admin":
            raise PermissionError("Only administrators can create user accounts.")
        uname = validate_required(username, "Username")
        pwd = validate_required(password, "Password")
        if len(pwd) < 6:
            raise ValueError("Password must be at least 6 characters long.")
        fname = validate_required(full_name, "Full Name")
        if role not in ("Admin", "Teacher"):
            raise ValueError("Role must be Admin or Teacher.")

        try:
            user_id = self.repo.create_user(uname, hash_password(pwd), fname, role)
        except sqlite3.IntegrityError as exc:
            raise ValueError(f"Username '{uname}' already exists.") from exc

        self.repo.log_audit(
            user_id=actor["id"],
            username=actor["username"],
            action_type="CREATE_USER",
            entity_type="user",
            entity_id=user_id,
            details=f"Created user '{uname}' with role '{role}'.",
        )
        return user_id

    def set_user_active(
        self, target_user_id: int, is_active: bool, actor: Dict[str, Any]
    ) -> None:
        if actor.get("role") != "Admin":
            raise PermissionError("Only administrators can modify user status.")
        if target_user_id == actor["id"] and not is_active:
            raise ValueError("You cannot deactivate your own account while logged in.")
        self.repo.update_user_status(target_user_id, 1 if is_active else 0)
        self.repo.log_audit(
            user_id=actor["id"],
            username=actor["username"],
            action_type="UPDATE_USER_STATUS",
            entity_type="user",
            entity_id=target_user_id,
            details=f"Set user #{target_user_id} active={is_active}.",
        )

    def change_password(
        self, user_id: int, new_password: str, actor: Optional[Dict[str, Any]] = None
    ) -> None:
        pwd = validate_required(new_password, "New Password")
        if len(pwd) < 6:
            raise ValueError("Password must be at least 6 characters long.")
        self.repo.update_password(user_id, hash_password(pwd))
        if actor:
            self.repo.log_audit(
                user_id=actor["id"],
                username=actor["username"],
                action_type="CHANGE_PASSWORD",
                entity_type="user",
                entity_id=user_id,
                details=f"Password updated for user #{user_id}.",
            )
