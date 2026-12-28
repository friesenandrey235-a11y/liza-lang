"""Только через pg_test.sh с пустым временным кластером."""
from pathlib import Path
from threading import Thread
from liza.compiler import build
from liza.modules import load
from liza.vm import ARITIES
from liza.web import server
from liza.webtest import request
from liza.postgres import POSTGRES, Postgres


def exercise(path, cases):
    program = build(load(Path(path)), ARITIES)
    with server(program, db=POSTGRES) as srv:
        thread = Thread(target=srv.serve_forever,args=(.02,),daemon=True)
        thread.start()
        try:
            for method,url,body,expected in cases:
                reply = request(srv.server_address, method, url, body)
                assert reply["status"] == expected, reply
                yield reply["body"]
        finally:
            srv.shutdown()
            thread.join()


if __name__ == "__main__":
    import os
    import sys
    if len(sys.argv) != 2 or not Path(sys.argv[1],"cluster","postmaster.pid").is_file():
        raise SystemExit("Запускайте только через tools/pg_test.sh")
    os.environ["LIZA_POSTGRES_DSN"] = "host=" + sys.argv[1] + " dbname=postgres"
    with Postgres() as data:
        print(data.sql("SELECT version() AS v",[])[0]["v"])
    rows = list(exercise("Betty/template/main.liza",[
        ("POST","/tasks",{"title":"Learn λ"},201),
        ("PATCH","/tasks/1",{"status":"done"},200),
        ("GET","/tasks",None,200),
        ("DELETE","/tasks/1",None,204)]))
    assert rows[2][0]["status"] == "done"
    rows = list(exercise("Journal/main.liza",[
        ("POST","/api/entries",{"project":"A","title":"Liza's λ"},201),
        ("PATCH","/api/entries/1",{"revision":1,"stage":"done"},200),
        ("PATCH","/api/entries/1",{"revision":1,"stage":"open"},409),
        ("GET","/api/entries/page?project=A",None,200)]))
    page, = exercise("Journal/main.liza",[
        ("GET","/api/entries/browse?project=A&q=liza&stage=done",None,200)])
    assert page["totals"] == [{"kind":"task","n":1}]
    assert rows[3]["items"][0]["revision"] == 2
    assert rows[3]["items"][0]["title"] == "Liza's λ"
    try:
        with Postgres() as data:
            data.sql("DELETE FROM entries WHERE id=?",[1])
            raise RuntimeError("test rollback")
    except RuntimeError:
        pass
    with Postgres() as data:
        assert data.sql("SELECT id FROM entries",[]) == [{"id":1}]
    with Postgres() as lock:
        lock.sql("SELECT id FROM entries WHERE id=? FOR UPDATE",[1])
        busy, old = list(exercise("Journal/main.liza",[
            ("PATCH","/api/entries/1",{"revision":2,"stage":"open"},503),
            ("GET","/api/entries/1",None,200)]))
        assert busy["code"] == "database_busy" and old["revision"] == 2
    unchanged, = exercise("Journal/main.liza",[
        ("PATCH","/api/entries/1",{"revision":2,"stage":"done"},200)])
    assert unchanged == old
    print("PostgreSQL OK")
