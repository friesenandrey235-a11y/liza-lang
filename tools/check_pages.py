"""Запуск из корня общего комплекта через python3 -m tools.check_pages."""
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from liza.compiler import build
from liza.modules import load
from liza.vm import ARITIES
from liza.web import Application


def get(app, query):
    import json
    status, raw, _ = app.dispatch({"method":"GET","path":"/api/entries/browse","query":query})
    assert status == 200
    return json.loads(raw)


def main():
    program = build(load(Path("Journal/main.liza")), ARITIES)
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "entries.sqlite3"
        app = Application(program, path, None)
        app.initialize()
        db = sqlite3.connect(path)
        try:
            with db:
                db.executemany("INSERT INTO entries(project,kind,title,note,stage) VALUES (?, 'task', ?, '', 'open')",
                               [(str(i%2), str(i)) for i in range(1, 10001)])
            for project in [None,"1"]:
                query = {"limit":"100"}
                if project:
                    query["project"] = project
                ids = []
                for _ in range(101):
                    page = get(app,query)
                    assert page["totals"] == [{"kind":"task","n":5000 if project else 10000}]
                    assert 0 < len(page["items"]) <= 100
                    ids.extend(row["id"] for row in page["items"])
                    if page["next"] is None:
                        break
                    assert page["next"] == ids[-1]
                    query["before"] = str(page["next"])
                assert ids == [i for i in range(10000,0,-1) if not project or i%2 == 1]
                print("OK",len(ids),"rows")
            status,raw,_=app.dispatch({"method":"GET","path":"/api/entries","query":{}})
            import json
            assert status == 200 and [r['id'] for r in json.loads(raw)] == list(range(10000,0,-1))
            print("Full export OK")
        finally:
            db.close()


if __name__ == "__main__":
    main()
