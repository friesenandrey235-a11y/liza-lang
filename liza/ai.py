"""Одноразовый запрос к API Ollama через loopback, без автоматических повторов."""
from http.client import HTTPConnection, HTTPException
import re
from .data import encode, decode

MAX_REPLY = 1024 * 1024


def generate(model, prompt, *, port=11434):
    if not model:
        raise ValueError("Запрос ИИ отключён. Укажите --ollama МОДЕЛЬ")
    if (not re.fullmatch(r"[a-zA-Z0-9._:/-]{1,160}", model)
            or model.lower().endswith(("-cloud", ":cloud"))):
        raise ValueError("Укажите локальную модель")
    if not isinstance(prompt, str) or not 1 <= len(prompt) <= 8192:
        raise ValueError("Ожидается от 1 до 8192 символов")
    body = encode({"model": model, "prompt": prompt, "stream": False,
                   "options": {"num_predict": 512}}).encode("utf-8")
    conn = HTTPConnection("127.0.0.1", port, timeout=60)
    try:
        conn.request("POST", "/api/generate", body, {"Content-Type": "application/json"})
        with conn.getresponse() as reply:
            if reply.status != 200:
                raise ValueError(f"Ollama: HTTP {reply.status}")
            raw = reply.read(MAX_REPLY + 1)
        if len(raw) > MAX_REPLY:
            raise ValueError("Слишком большой ответ Ollama")
        value = decode(raw.decode("utf-8"))
        if (not isinstance(value, dict) or not isinstance(value.get("response"), str)
                or value.get("done") is not True or "error" in value):
            raise ValueError("Неполный ответ Ollama")
        return value["response"]
    except (HTTPException, OSError) as exc:
        raise ValueError(f"Нет ответа от Ollama: {exc}") from None
    finally:
        conn.close()
