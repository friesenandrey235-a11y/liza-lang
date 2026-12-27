"""Минимальный LSP по stdio. Содержимое редактора никогда не исполняется."""
import json
from pathlib import Path
import sys
from urllib.parse import unquote, urlsplit

from .compiler import build
from .frontend import Error, RESERVED
from .modules import load
from .vm import ARITIES


def analyze(uri, source):
    path = Path(unquote(urlsplit(uri).path))
    try:
        program = build(load(path, source), ARITIES)
        return [], program.signatures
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
                 "source": "Liza", "message": message}], {}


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
    signatures = {}
    stopped = False
    while (msg := read(sys.stdin.buffer)) is not None:
        method = msg.get("method")
        params = msg.get("params") or {}
        doc = params.get("textDocument", {})
        uri = doc.get("uri")
        response = {"id": msg.get("id")}
        if method == "initialize":
            response["result"] = {"capabilities": {
                "textDocumentSync": 1, "completionProvider": {}, "positionEncoding": "utf-16"}}
        elif method == "shutdown":
            stopped = True
            response["result"] = None
        elif method == "exit":
            return 0 if stopped else 1
        elif method in ("textDocument/didOpen", "textDocument/didChange", "textDocument/didClose"):
            if method.endswith("didClose"):
                signatures.pop(uri, None)
                diagnostics = []
            else:
                text = doc["text"] if "text" in doc else params["contentChanges"][-1]["text"]
                diagnostics, signatures[uri] = analyze(uri, text)
            send({"method": "textDocument/publishDiagnostics",
                  "params": {"uri": uri, "diagnostics": diagnostics}})
            continue
        elif method == "textDocument/completion":
            functions = ARITIES | signatures.get(uri, {})
            response["result"] = [
                {"label": name, "kind": 3, "detail": f"Аргументов: {arity}"}
                for name, arity in sorted(functions.items())
            ] + [{"label": word, "kind": 14}
                 for word in sorted(RESERVED | {"for", "in", "import", "external"})]
        elif "id" in msg:
            response["error"] = {"code": -32601, "message": "Method not found"}
        else:
            continue
        send(response)
    return 0
