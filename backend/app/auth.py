"""用户认证：手机号注册/登录、短信验证码、token 会话、管理员。

- 存储：SQLite（Python 内置 sqlite3，无额外依赖）
- 密码：pbkdf2_hmac + 随机盐
- 验证码：内存存储、6 位、5 分钟有效；MVP 阶段用「模拟验证码」——
  发送后由 send-code 接口直接返回（dev 模式），便于本地测试，
  接入真实短信服务时只需替换 send_code 的实现。
- token：登录/注册后生成，存内存（服务重启后需重新登录）。
"""
from __future__ import annotations

import hashlib
import os
import random
import sqlite3
import threading
import time
import uuid
from datetime import datetime

from .config import DATA_DIR

DB_PATH = DATA_DIR / "users.db"

# 默认管理员账号（首次启动自动创建）
DEFAULT_ADMIN_PHONE = os.environ.get("AI_RETOUCH_ADMIN_PHONE", "13800000000")
DEFAULT_ADMIN_PASSWORD = os.environ.get("AI_RETOUCH_ADMIN_PASSWORD", "admin123")

_lock = threading.Lock()
_codes: dict[str, dict] = {}   # {phone: {code, expire}}
_tokens: dict[str, int] = {}   # {token: user_id}


def _conn() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def _hash(password: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 100000).hex()


def init_db() -> None:
    with _conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                phone TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'user',
                created_at TEXT NOT NULL
            )
            """
        )
        # 迁移：额度相关列（已存在的库追加）
        for col, ddl in [
            ("daily_limit", "ALTER TABLE users ADD COLUMN daily_limit INTEGER DEFAULT 20"),
            ("today_count", "ALTER TABLE users ADD COLUMN today_count INTEGER DEFAULT 0"),
            ("last_date", "ALTER TABLE users ADD COLUMN last_date TEXT DEFAULT ''"),
        ]:
            exists = conn.execute("PRAGMA table_info(users)").fetchall()
            if not any(r["name"] == col for r in exists):
                conn.execute(ddl)
    _ensure_admin()


def _ensure_admin() -> None:
    with _conn() as conn:
        row = conn.execute("SELECT id FROM users WHERE phone=?", (DEFAULT_ADMIN_PHONE,)).fetchone()
        if row is None:
            salt = os.urandom(16).hex()
            conn.execute(
                "INSERT INTO users (phone, password_hash, role, created_at) VALUES (?,?,?,?)",
                (DEFAULT_ADMIN_PHONE, salt + ":" + _hash(DEFAULT_ADMIN_PASSWORD, salt),
                 "admin", datetime.now().isoformat()),
            )


def _verify_password(password: str, stored: str) -> bool:
    try:
        salt, hash_ = stored.split(":", 1)
    except ValueError:
        return False
    return _hash(password, salt) == hash_


# ---------- 验证码 ----------

def send_code(phone: str) -> str:
    """生成并返回 6 位验证码（dev 模式直接返回，接真实短信时改为发送并返回 None）。"""
    code = f"{random.randint(0, 999999):06d}"
    with _lock:
        _codes[phone] = {"code": code, "expire": time.time() + 300}
    return code


def _verify_code(phone: str, code: str) -> bool:
    rec = _codes.get(phone)
    if not rec:
        return False
    if time.time() > rec["expire"]:
        _codes.pop(phone, None)
        return False
    return rec["code"] == code


# ---------- token ----------

def _create_token(user_id: int) -> str:
    token = uuid.uuid4().hex
    with _lock:
        _tokens[token] = user_id
    return token


def get_user_id_by_token(token: str) -> int | None:
    return _tokens.get(token)


def revoke_token(token: str) -> None:
    with _lock:
        _tokens.pop(token, None)


# ---------- 用户操作 ----------

def _get_user(phone: str) -> dict | None:
    with _conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE phone=?", (phone,)).fetchone()
    return dict(row) if row else None


def _get_user_by_id(user_id: int) -> dict | None:
    with _conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
    return dict(row) if row else None


def register(phone: str, code: str, password: str) -> dict:
    """注册：校验验证码 → 创建用户 → 返回 {token, user}。"""
    if not phone or not phone.isdigit() or len(phone) != 11:
        raise ValueError("请输入 11 位手机号")
    if len(password) < 6:
        raise ValueError("密码至少 6 位")
    if not _verify_code(phone, code):
        raise ValueError("验证码错误或已过期")
    with _conn() as conn:
        exists = conn.execute("SELECT id FROM users WHERE phone=?", (phone,)).fetchone()
        if exists:
            raise ValueError("该手机号已注册，请直接登录")
        salt = os.urandom(16).hex()
        cur = conn.execute(
            "INSERT INTO users (phone, password_hash, role, created_at) VALUES (?,?,?,?)",
            (phone, salt + ":" + _hash(password, salt), "user", datetime.now().isoformat()),
        )
        user_id = cur.lastrowid
    user = _get_user_by_id(user_id)
    return {"token": _create_token(user_id), "user": _public_user(user)}


def login(phone: str, password: str) -> dict:
    user = _get_user(phone)
    if not user or not _verify_password(password, user["password_hash"]):
        raise ValueError("手机号或密码错误")
    return {"token": _create_token(user["id"]), "user": _public_user(user)}


def _public_user(user: dict | None) -> dict | None:
    if not user:
        return None
    return {"id": user["id"], "phone": user["phone"], "role": user["role"],
            "created_at": user["created_at"]}


def get_public_user_by_id(user_id: int) -> dict | None:
    return _public_user(_get_user_by_id(user_id))


def is_admin(user_id: int) -> bool:
    user = _get_user_by_id(user_id)
    return bool(user and user["role"] == "admin")


# ---------- 额度 ----------

def _today() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def get_quota(user_id: int) -> dict:
    """返回 {daily_limit, used, remaining}。管理员不限额度。"""
    user = _get_user_by_id(user_id)
    if not user:
        return {"daily_limit": 0, "used": 0, "remaining": 0, "unlimited": False}
    if user["role"] == "admin":
        return {"daily_limit": -1, "used": 0, "remaining": -1, "unlimited": True}
    with _conn() as conn:
        row = conn.execute(
            "SELECT daily_limit, today_count, last_date FROM users WHERE id=?", (user_id,)
        ).fetchone()
    limit = row["daily_limit"] if row["daily_limit"] is not None else 20
    used = row["today_count"] if (row["today_count"] is not None and row["last_date"] == _today()) else 0
    return {"daily_limit": limit, "used": used,
            "remaining": max(0, limit - used), "unlimited": False}


def consume_quota(user_id: int) -> bool:
    """扣减一次额度，成功返回 True；超限或用户不存在返回 False。管理员不限。"""
    user = _get_user_by_id(user_id)
    if not user:
        return False
    if user["role"] == "admin":
        return True
    today = _today()
    with _conn() as conn:
        row = conn.execute(
            "SELECT daily_limit, today_count, last_date FROM users WHERE id=?", (user_id,)
        ).fetchone()
        limit = row["daily_limit"] if row["daily_limit"] is not None else 20
        used = row["today_count"] if (row["today_count"] is not None and row["last_date"] == today) else 0
        if used >= limit:
            return False
        conn.execute(
            "UPDATE users SET today_count=?, last_date=? WHERE id=?", (used + 1, today, user_id)
        )
        return True


def set_user_quota(user_id: int, daily_limit: int) -> bool:
    """管理员设置用户每日额度。"""
    with _conn() as conn:
        cur = conn.execute("UPDATE users SET daily_limit=? WHERE id=?", (daily_limit, user_id))
        return cur.rowcount > 0


# ---------- 管理员 ----------

def list_users() -> list[dict]:
    with _conn() as conn:
        rows = conn.execute(
            "SELECT id, phone, role, created_at, daily_limit, today_count, last_date "
            "FROM users ORDER BY id"
        ).fetchall()
    return [dict(r) for r in rows]


def delete_user(user_id: int) -> bool:
    with _conn() as conn:
        cur = conn.execute("DELETE FROM users WHERE id=? AND role != 'admin'", (user_id,))
        return cur.rowcount > 0


def stats() -> dict:
    with _conn() as conn:
        total = conn.execute("SELECT COUNT(*) c FROM users").fetchone()["c"]
        users = conn.execute("SELECT COUNT(*) c FROM users WHERE role='user'").fetchone()["c"]
        admins = conn.execute("SELECT COUNT(*) c FROM users WHERE role='admin'").fetchone()["c"]
    return {"total": total, "users": users, "admins": admins}
