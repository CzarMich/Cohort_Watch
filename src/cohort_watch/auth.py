import os, bcrypt, jwt
from datetime import datetime, timedelta
from fastapi import HTTPException, Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from .db import conn

JWT_SECRET = os.getenv("JWT_SECRET", "admin")
security = HTTPBearer()

def hash_password(pw: str) -> str:
    return bcrypt.hashpw(pw.encode(), bcrypt.gensalt()).decode()

def verify_password(pw: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(pw.encode(), hashed.encode())
    except Exception:
        return False

def create_token(payload: dict, ttl_hours: int = 8) -> str:
    to_encode = payload | {"iat": int(datetime.utcnow().timestamp()), "exp": int((datetime.utcnow()+timedelta(hours=ttl_hours)).timestamp())}
    return jwt.encode(to_encode, JWT_SECRET, algorithm="HS256")

def decode_token(token: str) -> dict:
    try:
        return jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
    except jwt.PyJWTError:
        raise HTTPException(401, "Invalid token")

def require_role(*roles):
    def dep(creds: HTTPAuthorizationCredentials = Depends(security)):
        payload = decode_token(creds.credentials)
        if roles and payload.get("role") not in roles:
            raise HTTPException(403, "Insufficient role")
        return payload
    return dep

def get_current_user(creds: HTTPAuthorizationCredentials = Depends(security)) -> dict:
    return decode_token(creds.credentials)

def seed_default_admin():
    username = os.getenv("DEFAULT_ADMIN_USER", "admin")
    password = os.getenv("DEFAULT_ADMIN_PASSWORD", "admin")
    with conn() as c:
        cu = c.cursor()
        cu.execute("SELECT id FROM users WHERE username=%s", (username,))
        if not cu.fetchone():
            cu.execute("INSERT INTO users(username,password_hash,role) VALUES (%s,%s,'admin')",
                       (username, hash_password(password)))
