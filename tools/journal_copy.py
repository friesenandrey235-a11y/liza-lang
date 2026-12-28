"""Создать или восстановить автономную копию Journal в новом файле."""
import argparse
from contextlib import closing
import os
from pathlib import Path
import sqlite3

def copy(source, target):
    with closing(sqlite3.connect(source.resolve().as_uri()+"?mode=ro",uri=True)) as src:
        src.execute("SELECT id,revision,title FROM entries LIMIT 0")
        fd=os.open(target,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
        os.close(fd)
        try:
            with closing(sqlite3.connect(target)) as dest:
                src.backup(dest)
                if dest.execute("PRAGMA integrity_check").fetchall()!=[("ok",)] or dest.execute("PRAGMA foreign_key_check").fetchone():
                    raise ValueError("Проверка копии не прошла")
                return dest.execute("SELECT COUNT(*) FROM entries").fetchone()[0]
        except BaseException:
            target.unlink(missing_ok=True)
            raise

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source",type=Path)
    parser.add_argument("target",type=Path)
    args=parser.parse_args()
    print("Записей в копии",copy(args.source,args.target))
