from lessons import lessons
from html import escape as esc
from pathlib import Path
dest=Path(__file__).resolve().parent
parts=['''<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Программирование на Liza 3.5 · Практический курс</title>
<style>
*{box-sizing:border-box}html{--ink:#152f39;--green:#03695d;--mint:#e5f3eb;--paper:#fffef9;--rust:#944222;font:17px/1.58 "DejaVu Sans",sans-serif;color:var(--ink);background:#e9eeec}
body{margin:0}a{color:var(--green);text-underline-offset:3px}main{max-width:850px;margin:26px auto;padding:0 15px}section{background:var(--paper);padding:clamp(18px,5vw,58px);margin-bottom:20px;border-radius:12px;scroll-margin:65px}
h1,h2,h3{font-family:"DejaVu Serif",serif;line-height:1.16;margin:.75em 0 .5em;overflow-wrap:anywhere}h1{font-size:clamp(28px,5vw,48px);letter-spacing:-.04em}h2{font-size:1.85em;letter-spacing:-.03em}h3{font-size:1.14em}
.k{border-top:2px solid var(--green);padding-top:10px;font-size:.76em;letter-spacing:.10em;font-weight:bold;color:var(--green)}
.sign{font:italic 8em/1 serif;color:var(--green);margin:10% 0 5%}p{margin:.75em 0}
pre{white-space:pre-wrap;overflow-wrap:anywhere;margin:.6em 0;padding:1em;background:#183640;color:#f9fcf6;border-radius:7px;font: .86em/1.48 "DejaVu Sans Mono",monospace}
code{font:.88em "DejaVu Sans Mono",monospace}pre em{color:#ffd197;font-style:normal}pre b{color:#8eead2}
.out,.tip{padding:.75em 1em;background:var(--mint);color:#123e3a}.tip{border-left:3px solid var(--green);margin:1em 0}
.tip strong,.caption{color:var(--green)}.caption{font-size:.81em;font-weight:bold;letter-spacing:.03em}summary,label,button{cursor:pointer}summary{font-weight:bold;color:var(--rust);padding:.7em 0}button{background:var(--mint);color:var(--green);border:1px solid #b8d8cd;padding:6px 11px;border-radius:6px;font-weight:600}details{margin-bottom:1em}nav{display:flex;align-items:center;justify-content:space-evenly;position:sticky;top:0;z-index:2;background:#183640;padding:13px 5px;font-size:.88em;color:white}nav a{color:white}
.toc{display:grid;gap:6px}.toc a{text-decoration:none;border-bottom:1px solid #d5e4df;padding:4px 0}.toc a:hover{text-decoration:underline}.toc span{display:inline-block;width:2.4em;color:var(--rust)}.controls{display:flex;justify-content:space-between;align-items:center;gap:9px;flex-wrap:wrap}.print{display:none}
@page{size:A4;margin:17mm 17mm 18mm;@bottom-left{content:"LIZA   /   3.5       •       ПРАКТИКУМ";font:8pt sans-serif;color:#03695d}@bottom-right{content:counter(page);font:bold 9pt sans-serif;color:#03695d}}
@page:first{@bottom-left{content:none}@bottom-right{content:none}}
@media print{html,body,main,section{margin:0;padding:0;background:white;max-width:none}html{font:10.4pt/1.48 "DejaVu Sans";print-color-adjust:exact}section{break-before:page}section:first-child{break-before:auto}.screen,nav,details,button{display:none!important}.print{display:block}h1{font-size:33pt}h2{font-size:21pt}h3{font-size:13pt}pre{font-size:9pt;line-height:1.35;background:#f1f4f4;color:var(--ink);padding:3mm;border-radius:0;break-inside:avoid}pre b{color:var(--green)}pre em{color:var(--rust)}.out{background:var(--mint)}.sign{font-size:108pt;margin:28mm 0 14mm}.toc{gap:2.2mm}.toc a{padding:1mm 0}.sol{break-inside:avoid;margin:6mm 0 10mm}.long{font-size:9.8pt}.long pre{font-size:8.6pt;line-height:1.28}.tip{margin:3mm 0}}
@media screen and (max-width:600px){html{font-size:15px}.sign{font-size:6em}h2{font-size:1.6em}pre{font-size:.81em}main{padding:0 7px}nav{font-size:12px}}
</style>
<nav><a href="#contents">Оглавление</a><a href="#start">Установка</a><a href="#quick">Шпаргалка</a><span id="progress">0 / 21</span></nav>
<main>
<section><div class=k>DEVELOPING LAB &nbsp; / &nbsp; ПРАКТИЧЕСКИЙ КУРС</div><div class=sign>λ</div><h1>Программирование<br>на Liza 3.5</h1><h3>От первой строки до API заметок на Betty 1.0</h3><p>21 занятие &nbsp; · &nbsp; 42 файла с кодом &nbsp; · &nbsp; решения и тесты</p>
<div class=tip>В каждом занятии сначала предскажите результат. Затем запустите пример, измените его и объясните расхождение своими словами. Завершите работу собственной версией решения.</div><p><a href="#start">Подготовить рабочее место →</a></p></section>
<section id=contents><div class=k>МАРШРУТ ОБУЧЕНИЯ</div><h2>Оглавление</h2><div class=toc>''']
add=parts.append
for i,(title,*_) in enumerate(lessons,1):
    add(f'<a href="#ch{i}"><span>{i:02}</span>{esc(title)}</a>')
add('''</div><p><a href="#quick">Краткий справочник</a> · <a href="#start">Перед первым занятием</a></p><p class=print><a href="#ans1">Решения упражнений</a></p></section>
<section id=start><div class=k>ПОДГОТОВКА &nbsp; / &nbsp; LINUX</div><h2>С чего начать</h2>
<p>Распакуйте общий архив Liza 3.5. Откройте в VS Code папку, где лежат liza-cli, course35, Journal и Betty. Нужен Python версии 3.10 или новее с модулем sqlite3. Все команды книги выполняются из корня этого комплекта.</p>
<pre>python3 -c "import sqlite3, sys; print(sys.version)"
./liza-cli --version
./liza-cli check course35/src/01.liza
./liza-cli run course35/src/01.liza</pre>
<p>Версия должна быть 3.5.0. Если при распаковке пропало право запуска, используйте вместо ./liza-cli команду python3 -m liza. Для Windows команды с python3 обычно заменяют на python. На Windows этот комплект отдельно не проверялся.</p>
<h3>Редактор и первая попытка</h3><p>Откройте палитру команд Ctrl+Shift+P, выберите Extensions: Install from VSIX… и файл dist/liza-language-3.5.0.vsix. Создайте файл practice.liza. Перепечатайте пример из первого занятия и сохраните. В терминале выполните следующую команду.</p>
<pre>./liza-cli run practice.liza --explain</pre>
<p>Обычный вывод программы и объяснения идут в разные потоки. В одном терминале их порядок может отличаться. В режиме run показаны первые 40 событий и счётчики инструкций, без значений переменных. Запуск выполняет программу со всеми разрешёнными ей действиями.</p>
<h3>Как работать с заданиями</h3>
<p>Примеры лежат в course35/src, решения имеют суффикс -answer. Для глав 18–21 ответ представляет собой отдельный файл теста. Напишите свою версию рядом, сохранив оригиналы. Для глав 19–21 нужны папка vendor и файлы liza.json и liza.lock рядом с программой.</p>
<p>В HTML отметки хранятся в браузере, если доступно локальное хранилище. Книга не выполняет код внутри страницы. В PDF решения находятся в конце. Для запуска берите файлы из архива, чтобы сохранить отступы и символы.</p></section>''')
import re
def code(s):
    tokens=re.split(r'("[^"]*"|#[^\n]*|\b(?:fn|let|if|else|return|for|in|while|class|import|interface|extends|implements|private|new|try|catch|throw|route|true|false|null)\b)',s)
    return '<pre>'+''.join(esc(t) if j%2==0 else ('<em>'+esc(t)+'</em>' if t.startswith(('"','#')) else '<b>'+t+'</b>') for j,t in enumerate(tokens))+'</pre>'
def cmd(i,mode,answer=False):
    x=f'course35/src/{i:02}'
    path=x+('-answer' if answer else '')+'.liza'
    if mode=='http': return f'./liza-cli test {x}-answer.liza --app {x}.liza --explain'
    if mode=='db':return f'./liza-cli run {path} --db study-{i}'+('-answer' if answer else '')+'.sqlite3'
    return f'./liza-cli {mode} {path}'
def solution(i):
    title,intro,src,out,why,task,ans,result,tip,mode=lessons[i-1]
    return code(ans)+'<div class=caption>'+esc(cmd(i,mode,True))+'</div><pre class=out>'+esc(result)+'</pre>'
for i,(title,intro,src,out,why,task,ans,result,tip,mode) in enumerate(lessons,1):
    label='Проверка вместе с решением' if mode=='http' else 'Ожидаемый вывод'
    add(f'''<section id=ch{i} class="{'long' if i>=18 else ''}"><div class=k>ЗАНЯТИЕ &nbsp; {i:02} &nbsp; / &nbsp; 21</div><h2>{esc(title)}</h2><p>{esc(intro)}</p>
    <div class=controls><span class=caption>course35/src/{i:02}.liza</span><button class=copy>Копировать код</button></div>{code(src)}
    <div class=caption>{label} · {esc(cmd(i,mode))}</div><pre class=out>{esc(out)}</pre><p>{esc(why)}</p>
    <h3>Задание {i:02}</h3><p>{esc(task)}</p><div class=tip>{esc(tip)}</div>
    <details><summary>Посмотреть решение и результат</summary>{solution(i)}</details>
    <a class=print href="#ans{i}">К решению →</a><div class="controls screen"><label><input type=checkbox id=ok{i}> Разобрался</label><a href="#{'ch'+str(i+1) if i<21 else 'quick'}">Дальше →</a></div></section>''')
add('''<section id=quick><div class=k>СПРАВОЧНИК &nbsp; / &nbsp; LIZA И BETTY</div><h2>Как искать ошибку</h2>
<h3>1. Программа не запускается</h3><p>Прочитайте имя файла, номер строки и позицию. Проверьте скобки, точки с запятой, видимость переменной и число аргументов. В команде check приложение разбирается и компилируется без исполнения.</p>
<pre>./liza-cli check course35/src/09.liza
./liza-cli run course35/src/09.liza --explain</pre>
<h3>2. Программа выдаёт неожиданное значение</h3><p>Упростите входные данные до одного примера. Проверьте граничный случай. Для структуры JSON различайте отсутствие ключа, null, false и 0. Для значений API используйте json_equal и assert_json. Обычное сравнение == допускает равенство false и 0.</p>
<h3>3. Сервер отвечает ошибкой</h3><p>404 означает, что ресурс не найден, 405 — метод не поддерживается для пути, 409 в Journal указывает на конфликт ревизии, 422 — на проблему с данными. При 500 посмотрите сообщение локального сервера. Код 201 означает создание, 204 — успех без тела.</p>
<pre>./liza-cli routes Journal/main.liza
(cd Journal &amp;&amp; ./betty test --explain)</pre>
<p>При 422 проверьте, изменилась ли запись после запроса. Для этого отправьте GET и сравните с сохранённой копией. Фиксация транзакции возможна и после одного чтения. Откат SQLite не отменяет действий во внешних системах.</p>
<h3>4. Как продолжить</h3><p>Сделайте копию проекта из главы 21. Добавьте поле проекта, фильтр и второй тест для пустой страницы. Перед изменением схемы создайте новую учебную базу. Сравните свою пагинацию с Journal. Для реальных клиентских данных требуются отдельные решения по доступу, восстановлению и эксплуатации.</p><a href="#contents">К оглавлению ↑</a></section>''')
for i in range(1,22,2):
    add('<section class=print><div class=k>РЕШЕНИЯ &nbsp; / &nbsp; СВЕРЬТЕ СВОЙ РЕЗУЛЬТАТ</div>')
    for j in range(i,min(i+2,22)):
        add(f'<div class=sol id=ans{j}><h3>{j:02} · {esc(lessons[j-1][0])}</h3>'+solution(j)+f'<a href="#ch{j}">К заданию {j:02} ↑</a></div>')
    add('</section>')
add('''</main><script>
const checks=[...document.querySelectorAll("input")];
function count(){document.getElementById("progress").textContent=checks.filter(c=>c.checked).length+" / "+checks.length}
for(const c of checks){const key="liza35."+c.id;try{c.checked=localStorage.getItem(key)==="1"}catch{}c.onchange=()=>{count();try{localStorage.setItem(key,c.checked?"1":"0")}catch{}}}count();
for (const b of document.querySelectorAll(".copy")) b.onclick=async()=>{const p=b.parentElement.nextElementSibling;try{await navigator.clipboard.writeText(p.textContent);b.textContent="Скопировано"}catch{const r=document.createRange();r.selectNodeContents(p);getSelection().removeAllRanges();getSelection().addRange(r);b.textContent="Нажмите Ctrl+C"}};
</script></html>''')
(dest/'Liza-3.5-Course.html').write_text(''.join(parts))
