from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import threading
import unittest
from unittest.mock import patch
from liza.ai import generate
from liza.vm import execute
from liza.frontend import Error
from test_liza import compile_text, cli, EX


class AI(unittest.TestCase):
    def test_default_denied(self):
        with patch("liza.ai.HTTPConnection") as conn:
            with self.assertRaisesRegex(Error, "отключён"):
                execute(compile_text('ai("hello");'))
            for model, prompt in [("a:cloud", "test"), ("a", ""), ("a", "x"*8193)]:
                with self.assertRaises(ValueError):
                    generate(model, prompt)
            conn.assert_not_called()
        self.assertEqual(cli("serve", EX/"hello.liza", "--ollama", "a").returncode, 2)

    def test_protocol(self):
        captured = []
        class Fake(BaseHTTPRequestHandler):
            def do_POST(self):
                value = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                captured.append((self.path, value))
                self.send_response(200)
                self.end_headers()
                self.wfile.write(json.dumps({"done": value["prompt"] != "bad",
                                             "response": "while true {}"}).encode())

            def log_message(self, *args):
                pass
        with HTTPServer(("127.0.0.1", 0), Fake) as http:
            worker = threading.Thread(target=http.serve_forever, args=(0.02,), daemon=True)
            worker.start()
            try:
                def local(model, prompt):
                    return generate(model, prompt, port=http.server_port)
                with patch("liza.vm.generate", local):
                    seen = []
                    execute(compile_text('print(ai("Привет"));'), model="test", output=seen.append)
                    self.assertEqual(seen, ["while true {}"])
                    with self.assertRaisesRegex(Error, "Неполный"):
                        execute(compile_text('ai("bad");'), model="test")
            finally:
                http.shutdown()
                worker.join()
        self.assertEqual(captured[0], ("/api/generate", {"model":"test", "prompt":"Привет",
                          "stream": False, "options":{"num_predict":512}}))
