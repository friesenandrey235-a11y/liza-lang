"""Минимальная подстановка текста для доверенных HTML-шаблонов."""
from html import escape
import re


class Page:
    def __init__(self, text):
        self.text = text


def view(template, values):
    if not isinstance(template, str) or not isinstance(values, dict):
        raise TypeError("view ожидает шаблон и объект")
    def replace(match):
        name = match.group(1)
        if name not in values or type(values[name]) not in (str, int, float, bool):
            raise ValueError(f"Нужно скалярное поле {name}")
        return escape(str(values[name]), quote=True)
    return {"status":200,"body":Page(re.sub(r"{{\s*(\w+)\s*}}", replace, template))}
