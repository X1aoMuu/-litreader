"""用户认证服务：注册、登录、token 会话管理。

安全设计说明：
- 密码不存明文，使用 PBKDF2-HMAC-SHA256 加盐哈希（标准库 hashlib 实现，无第三方依赖）。
- 登录成功后签发随机 token（secrets.token_hex），存入 auth_tokens 表，带过期时间。
- 每次受保护接口校验 token 是否有效且未过期。
"""
import hashlib
import secrets
import time
from datetime import datetime, timedelta

from app.core.database import get_connection

TOKEN_TTL_HOURS = 24  # token 有效期（小时）
_ITERATIONS = 100_000  # PBKDF2 迭代次数


def hash_password(password: str, salt: str = None) -> str:
    """对密码进行 PBKDF2 加盐哈希，返回 "iterations$salt$hash" 字符串。"""
    salt = salt or secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), _ITERATIONS)
    return f"{_ITERATIONS}${salt}${dk.hex()}"


def verify_password(password: str, stored: str) -> bool:
    """校验密码是否匹配存储的哈希。"""
    try:
        iterations, salt, _ = stored.split("$")
        dk = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt.encode("utf-8"), int(iterations)
        )
        return secrets.compare_digest(dk.hex(), stored.split("$")[2])
    except (ValueError, IndexError):
        return False


def register(username: str, password: str, nickname: str = "") -> dict:
    """注册新用户。用户名重复时抛出 ValueError。"""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            # 检查用户名是否已存在
            cur.execute("SELECT id FROM users WHERE username=%s", (username,))
            if cur.fetchone():
                raise ValueError("用户名已存在")
            pwd_hash = hash_password(password)
            cur.execute(
                "INSERT INTO users (username, password_hash, nickname) VALUES (%s, %s, %s)",
                (username, pwd_hash, nickname),
            )
            conn.commit()
            user_id = cur.lastrowid
    finally:
        conn.close()
    return {"id": user_id, "username": username, "nickname": nickname}


def login(username: str, password: str) -> dict:
    """校验用户名密码，成功后签发 token。失败抛出 ValueError。"""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, username, nickname, password_hash FROM users WHERE username=%s",
                (username,),
            )
            row = cur.fetchone()
            if not row or not verify_password(password, row[3]):
                raise ValueError("用户名或密码错误")
            user_id, uname, nick, _ = row
            # 签发 token
            token = secrets.token_hex(32)
            expires = datetime.now() + timedelta(hours=TOKEN_TTL_HOURS)
            cur.execute(
                "INSERT INTO auth_tokens (token, user_id, expires_at) VALUES (%s, %s, %s)",
                (token, user_id, expires),
            )
            conn.commit()
    finally:
        conn.close()
    return {"id": user_id, "username": uname, "nickname": nick, "token": token}


def get_user_by_token(token: str) -> dict:
    """根据 token 获取当前登录用户，无效或过期返回 None。"""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT u.id, u.username, u.nickname
                FROM auth_tokens t JOIN users u ON t.user_id = u.id
                WHERE t.token=%s AND t.expires_at > NOW()
                """,
                (token,),
            )
            row = cur.fetchone()
            if not row:
                return None
            return {"id": row[0], "username": row[1], "nickname": row[2]}
    finally:
        conn.close()


def logout(token: str):
    """注销：删除对应 token。"""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM auth_tokens WHERE token=%s", (token,))
            conn.commit()
    finally:
        conn.close()
