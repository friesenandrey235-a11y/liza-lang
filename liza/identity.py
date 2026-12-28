"""Идентификация локальных API-клиентов по заранее выданным токенам."""
from hashlib import sha256
from hmac import compare_digest
import re
from .bridge import decode


def load_users(path):
    users = decode(path.read_text(encoding="utf-8"), unique=True)
    if not isinstance(users, dict) or not users:
        raise ValueError("Нужен непустой список пользователей API в виде объекта")
    seen = set()
    for name, digest in users.items():
        if (not re.fullmatch(r"[A-Za-z0-9_-]{1,64}",name) or not isinstance(digest,str)
                or not re.fullmatch(r"[a-f0-9]{64}", digest) or digest in seen):
            raise ValueError("Неверная запись или повтор хеша токена")
        seen.add(digest)
    return users


def identify(users, headers):
    if len(headers) != 1 or not re.fullmatch(r"Bearer [A-Za-z0-9_-]{43,128}", headers[0]):
        return None
    digest = sha256(headers[0][7:].encode("ascii")).hexdigest()
    return next((name for name, saved in users.items() if compare_digest(digest, saved)), None)
