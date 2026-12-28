"""Создание автономного учебного проекта без сетевых зависимостей."""
import json
from pathlib import Path

from .packages import valid_name

SERVICE = '''fn valid_title(value) {
    return is_string(value) && len(trim(value)) > 0 && len(trim(value)) <= 200;
}
'''

APP = '''import "service.liza";

sql("CREATE TABLE IF NOT EXISTS notes(id INTEGER PRIMARY KEY, title TEXT NOT NULL)", []);

fn handle(λrequest) {
    if λrequest.path == "/" {
        return response(200, {"service": "notes", "collection": "/notes"});
    }
    if λrequest.path ≠ "/notes" {
        return response(404, "Not found");
    }
    if λrequest.method == "GET" {
        return response(200, sql("SELECT id,title FROM notes ORDER BY id", []));
    }
    if λrequest.method == "POST" {
        if !is_object(λrequest.body) { return response(400, "Expected JSON object"); }
        λtitle := get(λrequest.body, "title", null);
        if !valid_title(λtitle) { return response(400, "Invalid title"); }
        λsaved := sql("INSERT INTO notes(title) VALUES (?)", [trim(λtitle)]);
        return response(201, {"id": λsaved.last_id, "title": trim(λtitle)});
    }
    return response(405, "Expected GET or POST");
}
'''

TESTS = '''import "service.liza";

fn test_valid_title() {
    assert_eq(valid_title("Лиза"), true);
}

fn test_invalid_title() {
    assert_eq(valid_title(null), false);
    assert_eq(valid_title("   "), false);
    assert_eq(valid_title("x" * 201), false);
}
'''


def create(folder, *, api=False):
    if not valid_name(folder.name):
        raise ValueError("Имя каталога должно соответствовать [a-z][a-z0-9_-]*")
    manifest = {"name": folder.name, "version": "0.1.0",
                "entry": "main.liza", "dependencies": {}}
    files = {
        "main.liza": APP, "service.liza": SERVICE, "checks.liza": TESTS,
        "liza.json": json.dumps(manifest, indent=2) + "\n",
        "liza.lock": json.dumps({"format": 1, "packages": {}}, indent=2) + "\n",
        ".gitignore": "*.sqlite3*\n",
        "README.md": "# Заметки на Liza\n\nИз каталога проекта выполните liza test checks.liza, "
                     "затем liza serve main.liza --db notes.sqlite3. Вызовите GET /notes "
                     'или POST /notes с телом {"title":"Пример"} в формате JSON.\n'
    }
    if api:
        template = Path(__file__).parent / "templates" / "api"
        del files["service.liza"]
        for name in ("main.liza", "controllers.liza", "rules.liza", "checks.liza",
                     "http_tests.liza", "requests.http", "README.md"):
            files[name] = (template / name).read_text(encoding="utf-8")
    folder.mkdir(mode=0o700)
    for name, content in files.items():
        with (folder / name).open("x", encoding="utf-8") as out:
            out.write(content)
    print(f"Создан проект {folder}. Сначала проверьте {folder / 'checks.liza'}.")
