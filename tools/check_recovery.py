from pathlib import Path
from tempfile import TemporaryDirectory
from liza.compiler import build
from liza.modules import load
from liza.vm import ARITIES
from liza.web import Application
from .journal_copy import copy

program=build(load(Path('Journal/main.liza')),ARITIES)
with TemporaryDirectory() as temp:
    db,backup,restored=[Path(temp)/f'{n}.db' for n in ('live','backup','restored')]
    app=Application(program, db, None)
    app.initialize()
    def fetch(app):
        return app.dispatch(dict(method="GET",path="/api/entries",query={}))[1]
    status,_,_=app.dispatch(dict(method="POST",path="/api/entries",body={"project":"A","title":"Граф"}))
    assert status==201
    assert copy(db,backup)==copy(backup,restored)==1
    try:
        copy(backup,db)
    except FileExistsError:
        pass
    else:
        raise AssertionError("overwrite")
    fresh=Application(program,restored,None)
    fresh.initialize()
    assert fetch(app)==fetch(fresh)
    print("Recovery OK")
