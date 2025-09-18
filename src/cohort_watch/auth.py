
import os, bcrypt, jwt
from datetime import datetime, timedelta
from fastapi import HTTPException, Header

JWT_SECRET = os.getenv('JWT_SECRET', 'dev-secret')
JWT_ALG = 'HS256'

def hash_password(pw: str) -> str:
    return bcrypt.hashpw(pw.encode(), bcrypt.gensalt()).decode()

def verify_password(pw: str, pw_hash: str) -> bool:
    try:
        return bcrypt.checkpw(pw.encode(), pw_hash.encode())
    except Exception:
        return False

def create_token(username: str, role: str = 'admin', ttl_minutes: int = 60) -> str:
    payload = {'sub': username, 'role': role, 'exp': datetime.utcnow() + timedelta(minutes=ttl_minutes)}
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALG)

def decode_token(token: str) -> dict:
    try:
        return jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALG])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")

def auth_dependency(authorization: str = Header(None), x_api_key: str = Header(None, alias="X-API-Key")):
    api_key_env = os.getenv("API_KEY", "").strip()
    if x_api_key and api_key_env and x_api_key == api_key_env:
        # API key auth path
        return {"sub": "api-key", "role": "apikey"}
    # Fallback to JWT
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Missing bearer token or X-API-Key")
    token = authorization.split(" ", 1)[1].strip()
    return decode_token(token)


def require_role(user: dict, roles: list[str]):
    role = user.get('role') or user.get('payload', {}).get('role')
    if role not in roles:
        from fastapi import HTTPException
        raise HTTPException(status_code=403, detail="Insufficient role")
    return True
