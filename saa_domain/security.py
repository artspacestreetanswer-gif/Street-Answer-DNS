import os, hmac, hashlib, secrets, time, base64, json
def password_hash(password, salt=None):
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return "scrypt$" + base64.b64encode(salt).decode() + "$" + base64.b64encode(digest).decode()
def password_verify(password, stored):
    try:
        _, salt, expected = stored.split("$")
        actual = password_hash(password, base64.b64decode(salt)).split("$")[2]
        return hmac.compare_digest(actual, expected)
    except Exception: return False
def sign(value, secret):
    raw = value.encode()
    sig = hmac.new(secret.encode(), raw, hashlib.sha256).digest()
    return base64.urlsafe_b64encode(raw + b"." + sig).decode().rstrip("=")
def unsign(token, secret):
    try:
        raw = base64.urlsafe_b64decode(token + "=" * (-len(token) % 4))
        value, sig = raw.split(b".", 1)
        expected = hmac.new(secret.encode(), value, hashlib.sha256).digest()
        if not hmac.compare_digest(sig, expected): return None
        return value.decode()
    except Exception: return None
def token_hash(token): return hashlib.sha256(token.encode()).hexdigest()
