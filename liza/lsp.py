"""Минимальный LSP по stdio. Содержимое редактора никогда не исполняется."""
import json
from pathlib import Path
import sys
from urllib.parse import unquote, urlsplit

from .compiler import build
from .frontend import Error, RESERVED, lex
from .modules import load
from .vm import ARITIES


HELP = {
    "json_check": "json_check(value, schema) → null или ошибка с code и path",
    "json_equal": "json_equal(a, b) → bool · различает false и 0",
    "sql": "sql(statement, params) · параметры передаются списком",
    "some": "some(items, predicate) → bool · хотя бы один",
    "every": "every(items, predicate) → bool · все элементы",
    "find_first": "find_first(items, predicate, fallback) · первое совпадение",
    "request": "request(method, path, body) · тест с --app",
}


def analyze(uri, source):
    path = Path(unquote(urlsplit(uri).path))
    try:
        ast = load(path, source)
        program = build(ast, ARITIES)
        definitions = {}
        for node in ast.children:
            if node.op in ("fn", "class", "interface", "trait", "enum"):
                definitions[node.value[0]] = node.pos
                if node.op == "enum":
                    for case in node.mods:
                        definitions[node.value[0] + "::" + case] = node.pos
                if node.op == "class":
                    for method in node.children:
                        if method.op == "fn" and "static" in method.mods and "public" in method.mods:
                            definitions[node.value[0] + "::" + method.value[0]] = method.pos
        return [], program.signatures, definitions
    except (Error, ValueError, OSError, RecursionError, RuntimeError) as exc:
        pos = getattr(exc, "pos", None)
        line = column = 0
        message = str(exc)
        if pos and pos.path == str(path.resolve()):
            line = pos.line - 1
            prefix = source.split("\n")[line][:pos.col - 1]
            column = len(prefix.encode("utf-16-le")) // 2
        elif pos:
            message = f"{pos.path}:{pos.line}:{pos.col}: {exc}"
        start = {"line": line, "character": column}
        return [{"range": {"start": start, "end": start}, "severity": 1,
                 "source": "Liza", "message": message}], {}, {}


def definition(source, targets, position):
    """Переход по имени вызываемой функции или обработчику маршрута."""
    line = position["line"]
    lines = source.split("\n")
    if line < 0 or line >= len(lines) or not targets:
        return None
    def offset(text):
        return len(text.encode("utf-16-le")) // 2
    tokens = list(lex(lines[line]))
    for i, token in enumerate(tokens[:-1]):
        key = token.text
        if i >= 2 and tokens[i-1].text == "::":
            key = tokens[i-2].text + "::" + key
        elif i and tokens[i-1].text in (".", "?."):
            continue
        if key not in targets:
            continue
        if tokens[i+1].text not in ("(", "::") and not (i and tokens[i-1].text in ("=>", "::")):
            continue
        start = offset(lines[line][:token.col - 1])
        if start <= position["character"] <= start + offset(token.text):
            pos = targets[key]
            dest = Path(pos.path)
            point = {"line": pos.line - 1, "character": 0}
            return {"uri": dest.as_uri(), "range": {"start": point, "end": point}}
    return None


def send(message):
    raw = json.dumps({"jsonrpc": "2.0", **message}).encode()
    sys.stdout.buffer.write(f"Content-Length: {len(raw)}\r\n\r\n".encode() + raw)
    sys.stdout.buffer.flush()


def read(stream):
    length = None
    for line in stream:
        if not line.strip():
            break
        key, _, value = line.partition(b":")
        if key.lower() == b"content-length":
            length = int(value)
    if length is None:
        return None
    if not 0 < length <= 8_388_608:
        raise ValueError("Недопустимый размер LSP")
    return json.loads(stream.read(length))


def main():
    signatures, documents = {}, {}
    stopped = False
    while (msg := read(sys.stdin.buffer)) is not None:
        method = msg.get("method")
        params = msg.get("params") or {}
        doc = params.get("textDocument", {})
        uri = doc.get("uri")
        response = {"id": msg.get("id")}
        if method == "initialize":
            response["result"] = {"capabilities": {
                "definitionProvider": True, "textDocumentSync": 1, "completionProvider": {}, "positionEncoding": "utf-16"}}
        elif method == "shutdown":
            stopped = True
            response["result"] = None
        elif method == "exit":
            return 0 if stopped else 1
        elif method in ("textDocument/didOpen", "textDocument/didChange", "textDocument/didClose"):
            if method.endswith("didClose"):
                signatures.pop(uri, None)
                documents.pop(uri, None)
                diagnostics = []
            else:
                text = doc["text"] if "text" in doc else params["contentChanges"][-1]["text"]
                diagnostics, signatures[uri], targets = analyze(uri, text)
                documents[uri] = (text, targets)
            send({"method": "textDocument/publishDiagnostics",
                  "params": {"uri": uri, "diagnostics": diagnostics}})
            continue
        elif method == "textDocument/definition":
            source, targets = documents.get(uri, ("", {}))
            response["result"] = definition(source, targets, params["position"])
        elif method == "textDocument/completion":
            functions = ARITIES | signatures.get(uri, {})
            if any(name.startswith("test_") for name in signatures.get(uri, {})):
                functions.setdefault("request", 3)
            response["result"] = [
                {"label": name, "kind": 3, "detail": HELP.get(name, f"Аргументов: {arity}")}
                for name, arity in sorted(functions.items())
            ] + [{"label": word, "kind": 14}
                 for word in sorted(RESERVED | {"for", "in", "import", "external", "route", "use",
                     "private", "public", "protected", "abstract", "final", "static", "parent", "self"})]
            response["result"] += [{"label": key, "kind": 7}
                for key in documents.get(uri, ("", {}))[1] if key not in functions]
        elif "id" in msg:
            response["error"] = {"code": -32601, "message": "Method not found"}
        else:
            continue
        send(response)
    return 0
