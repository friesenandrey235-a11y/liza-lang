import io
import json
import subprocess
import unittest

from liza.lsp import read
from test_liza import ROOT


class LanguageServer(unittest.TestCase):
    def test_full_session(self):
        uri = (ROOT / "sample.liza").as_uri()
        doc = {"uri": uri}
        frames = [
            ("initialize", {}), ("textDocument/didOpen", {"textDocument": {
                "uri": uri, "text": 'print("🐍"); print(missing);'}}),
            ("textDocument/didChange", {"textDocument": doc, "contentChanges": [
                {"text": "fn double(n) {return 2*n;} while true {}"}]}),
            ("textDocument/completion", {"textDocument": doc}), ("shutdown", {}), ("exit", {})
        ]
        payload = bytearray()
        for i, (method, params) in enumerate(frames):
            msg = {"jsonrpc": "2.0", "method": method, "params": params}
            if i in (0, 3, 4):
                msg["id"] = i
            raw = json.dumps(msg, ensure_ascii=False).encode()
            payload.extend(f"Content-Length: {len(raw)}\r\n\r\n".encode() + raw)
        stream = io.BytesIO(subprocess.check_output([ROOT / "liza-cli", "lsp"],
                                                    input=payload, timeout=4))
        self.assertEqual(read(stream)["result"]["capabilities"]["textDocumentSync"], 1)
        diag = read(stream)["params"]["diagnostics"][0]
        self.assertEqual(diag["range"]["start"]["character"], 19)
        self.assertEqual(read(stream)["params"]["diagnostics"], [])
        names = {item["label"] for item in read(stream)["result"]}
        self.assertTrue({"sql", "double", "for"} <= names)
        self.assertIsNone(read(stream)["result"])

    def test_route_definition(self):
        root = ROOT / "liza/templates/api"
        entry = root / "main.liza"
        source = entry.read_text()
        line = next(i for i, text in enumerate(source.splitlines()) if "show_task" in text)
        position = {"line": line, "character": source.splitlines()[line].index("show_task")}
        uri = entry.as_uri()
        frames = [
            {"method": "textDocument/didOpen", "params": {"textDocument": {"uri": uri, "text": source}}},
            {"id": 2, "method": "textDocument/definition",
             "params": {"textDocument": {"uri": uri}, "position": position}},
        ]
        payload = bytearray()
        for msg in frames:
            raw = json.dumps(msg).encode()
            payload.extend(f"Content-Length: {len(raw)}\r\n\r\n".encode() + raw)
        stream = io.BytesIO(subprocess.check_output([ROOT / "liza-cli", "lsp"],
                                                    input=payload, timeout=4))
        self.assertEqual(read(stream)["params"]["diagnostics"], [])
        result = read(stream)["result"]
        controller = root / "controllers.liza"
        self.assertEqual(result["uri"], controller.as_uri())
        self.assertIn("fn show_task", controller.read_text().splitlines()[result["range"]["start"]["line"]])
