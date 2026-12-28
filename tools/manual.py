"""Сборка из корня проекта: python3 tools/manual.py. Зависимость сборки: markdown-it-py."""
from html import escape
from pathlib import Path
from urllib.parse import unquote
import re
from markdown_it import MarkdownIt

ROOT = Path(__file__).resolve().parents[1]
chapters = {
    "docs/VSCODE.md": "Установка VS Code",
    "docs/INTRODUCTION.md": "Введение",
    "docs/LIZA-2.md": "Объекты и функции",
    "docs/LIZA-2.5.md": "От языка до журнала",
    "docs/LIZA-3.md": "API в Liza 3.0",
    "docs/WEB.md": "Liza Web",
    "docs/AUDIT-1.0.md": "Аудит и план до 2.0",
    "docs/EDITORS.md": "Среда разработки",
    "docs/TUTORIAL.md": "От строки до процессора",
    "docs/BACKEND.md": "Серверная разработка",
    "docs/LANGUAGE.md": "Справочник языка",
    "docs/RELEASE.md": "Границы 1.0",
    "README.md": "Запуск примеров",
    "CHANGELOG.md": "История версий",
}
markdown = MarkdownIt("commonmark", {"html": False}).enable("table")
ids = {name: f"chapter{i}" for i, name in enumerate(chapters, 1)}
sources, sections, navigation = {}, [], []


def link(match):
    target = unquote(match[1])
    if target.startswith(("http:", "https:", "#")):
        return match[0]
    file = (path.parent / target).resolve().relative_to(ROOT).as_posix()
    if file not in ids:
        ids[file] = f"source{len(sources)}"
        sources[file] = (ROOT / file).read_text(encoding="utf-8")
    return 'href="#' + ids[file] + '"'


for i, (name, label) in enumerate(chapters.items(), 1):
    path = ROOT / name
    body = re.sub('href="([^"]+)"', link, markdown.render(path.read_text(encoding="utf-8")))
    sections.append(f'<article id="{ids[name]}"><small>ГЛАВА {i:02}</small>{body}</article>')
    navigation.append(f'<a href="#{ids[name]}"><b>{i:02}</b> {label}</a>')

for file, content in sources.items():
    sections.append(f'<article id="{ids[file]}"><small>ПРИЛОЖЕНИЕ</small><h2>{escape(file)}</h2>'
                    f'<pre><code>{escape(content)}</code></pre><a href="#files">К списку файлов ↑</a></article>')
index = '<article id="files"><h1>Приложения</h1>' + "".join(
    f'<a href="#{ids[f]}">{escape(f)}</a><br>' for f in sorted(sources)) + '</article>'
sections.insert(len(chapters), index)

page = """<!doctype html><html lang="ru"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Liza 3.0 · Введение в язык</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f9f8f4;color:#1d292d;font:17px/1.65 system-ui,sans-serif}
nav{background:#14282a;color:#f3f1df;position:fixed;inset:0 auto 0 0;width:278px;overflow:auto;padding:38px 22px}
nav a{display:block;font-size:14px;color:#f4f3ed;text-decoration:none;padding:11px 6px;border-bottom:1px solid #355052}
nav a:hover,nav a.active{color:#ffd495;background:#233b3a}b{color:#cbac7d;margin-right:8px;font:13px monospace}
nav strong{display:block;font:42px Georgia,serif;padding-bottom:24px}main{margin-left:278px;padding:0 6vw 20vh}
header,article{max-width:830px;margin:auto;padding:54px 0;border-bottom:1px solid #d3d9d3;overflow-wrap:anywhere}
header{padding-top:78px}header div{font:clamp(74px,11vw,132px)/1.1 Georgia,serif;letter-spacing:-.055em}
header em{font:italic 27px Georgia,serif;color:#8b5a36}small{font:600 12px system-ui;letter-spacing:.16em;color:#76532d}
h1,h2,h3{font-family:Georgia,serif;font-weight:500;line-height:1.22}h1{font-size:clamp(32px,4vw,49px);margin:.4em 0}
h2{font-size:29px;margin:1.65em 0 .55em}a{color:#006c68;text-underline-offset:3px}
pre{position:relative;white-space:pre;overflow:auto;border-radius:6px;padding:24px;background:#162c31;color:#eff5e9;font:15px/1.65 monospace}
button{display:block;margin:0 0 10px auto;border:1px solid #7a9797;background:transparent;color:#d6e9e6;border-radius:4px;padding:6px 12px;cursor:pointer}
table{display:block;overflow:auto;border-collapse:collapse;font-size:15px}td,th{padding:10px;text-align:left;border-bottom:1px solid #d6ddd8}th{background:#ecece4}
li{margin:.5em 0}::selection{background:#dec18d;color:#192929}
@media(max-width:850px){nav{position:static;width:auto;padding:14px}nav strong{font-size:27px;padding:0}nav a{display:inline-block;margin-right:6px}main{margin:0}header,article{padding:32px 0}}
@media print{nav,button{display:none}main{margin:0;padding:0}article{break-before:page}pre{white-space:pre-wrap;color:black;background:white;border:1px solid #ccc}body{font-size:11pt}}
</style><body><nav><strong>λ &nbsp;Liza</strong>""" + "".join(navigation) + """
<a href="#files">Исходники и лицензия</a></nav><main>
<header><small>DEVELOPING LAB · ИЗДАНИЕ 3.0</small><div>Liza</div><em>Введение в язык программирования</em>
<p>От первого выражения и математических алгоритмов до собственного HTTP-приложения с SQLite.</p>
<a href="#chapter1">Начать с первой программы →</a></header>""" + "".join(sections) + """
</main><script>
for (const block of document.querySelectorAll('pre')) {
 const code = block.querySelector('code'), button = document.createElement('button');
 button.textContent='Копировать';
 button.onclick=async()=>{try{await navigator.clipboard.writeText(code.textContent);button.textContent='Скопировано'}
 catch {const r=document.createRange();r.selectNodeContents(code);const s=getSelection();s.removeAllRanges();s.addRange(r);button.textContent='Нажмите Ctrl+C'}};
 block.prepend(button);
}
const observer=new IntersectionObserver(entries=>{for (const e of entries) if(e.isIntersecting)
 for(const a of document.querySelectorAll('nav a')) a.classList.toggle('active',a.hash==='#'+e.target.id)}, {rootMargin:'-10% 0px -80% 0px'});
document.querySelectorAll('article').forEach(a=>observer.observe(a));
</script></body></html>"""
assert set(re.findall('href="#(.*?)"', page)) <= set(re.findall('id="(.*?)"', page))
(ROOT / "docs/Liza-3.0.html").write_text(page, encoding="utf-8")
print(len(chapters), "глав,", len(sources), "приложений")
