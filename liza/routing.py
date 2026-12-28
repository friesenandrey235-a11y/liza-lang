"""Таблица маршрутов. Никаких вызовов приложения при проверке."""
from dataclasses import dataclass
import re

from .frontend import Error

METHODS = ("GET", "POST", "PUT", "PATCH", "DELETE")
PARAM = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")


@dataclass(frozen=True)
class Route:
    method: str
    path: str
    action: str
    pattern: tuple

    def match(self, parts):
        if len(parts) != len(self.pattern):
            return None
        params = {}
        for segment, actual in zip(self.pattern, parts):
            if segment.startswith("{"):
                if not actual:
                    return None
                params[segment[1:-1]] = actual
            elif actual != segment:
                return None
        return params


def compile_routes(nodes, signatures):
    routes = []
    for node in nodes:
        if node.op != "route":
            continue
        method, path, action = node.value
        if "handle" in signatures:
            raise Error(node.pos, "Выберите route или handle, их нельзя смешивать")
        if method not in METHODS:
            raise Error(node.pos, f"Неизвестный HTTP-метод {method}")
        if signatures.get(action) != 1:
            raise Error(node.pos, f"Нужна функция {action} с одним параметром")
        if not path.startswith("/") or "//" in path or any(c in path for c in "?#%"):
            raise Error(node.pos, f"Недопустимый путь {path}")
        pattern = tuple(path[1:].split("/"))
        params = set()
        for part in pattern:
            if "{" in part or "}" in part:
                if not PARAM.fullmatch(part) or part in params:
                    raise Error(node.pos, f"Неверный или повторный параметр {part}")
                params.add(part)
            elif part in (".", "..") or (not part and path != "/") or any(c.isspace() for c in part):
                raise Error(node.pos, f"Недопустимый сегмент в {path}")
        for old in routes:
            if len(old.pattern) != len(pattern):
                continue
            overlaps = all(a == b or a.startswith("{") or b.startswith("{")
                           for a, b in zip(old.pattern, pattern))
            if overlaps and old.method == method and old.path.count("{") == len(params):
                raise Error(node.pos, f"Конфликт {method} {path} с {old.path}")
        routes.append(Route(method, path, action, pattern))
    return sorted(routes, key=lambda route: route.path.count("{"))


def resolve(routes, method, path, *, explanation=None):
    parts = path[1:].split("/")
    matches = {}
    for route in routes:
        params = route.match(parts)
        if params is not None:
            matches.setdefault(route.method, (route, params))
    if not matches:
        return None, {}, ""
    allowed = [m for m in METHODS if m in matches]
    if "GET" in matches:
        allowed.insert(1, "HEAD")
    allowed.append("OPTIONS")
    route, params = matches.get("GET" if method == "HEAD" else method, (None, {}))
    if route and explanation is not None:
        explanation["route"] = route.path
    return route.action if route else None, params, ", ".join(allowed)
