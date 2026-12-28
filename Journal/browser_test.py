"""Проверка интерфейса через отдельный профиль Chrome и временную SQLite."""
from pathlib import Path
import os
import sqlite3
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent
chrome = shutil.which("google-chrome") or shutil.which("chromium")
liza = os.getenv("LIZA_BIN") or str(ROOT.parent / "liza-cli")
script = """
async function exercise(){
 const wait=async ok=>{for(let i=0;i<100;i++){if(ok())return;await new Promise(r=>setTimeout(r,40))}throw Error('timeout')};
 await wait(()=>document.querySelector('.empty button'));
 document.querySelector('.empty button').click();
 form.requestSubmit();
 await wait(()=>document.querySelector('.item'));
 document.querySelector('.item').click();
 form.elements.stage.value='done';
 form.requestSubmit();
 await wait(()=>document.querySelector('.done'));
 $('q').value='xyz';await draw();
 if(document.querySelector('.item'))throw Error('filter');
 reset();await wait(()=>entries.length===1);
 $('add').click();
 form.elements.title.value='Изучить новую версию Betty';
 form.elements.project.value='Betty';
 form.elements.note.value='Сравнить обработку запросов и ответы HTTP';
 form.elements.stage.value='active';
 form.requestSubmit();
 await wait(()=>entries.length===2);
 if(document.documentElement.scrollWidth>innerWidth||$("tabs").scrollWidth>$("tabs").clientWidth)throw Error('overflow');
 document.body.dataset.result='pass';
}
exercise().catch(e=>document.body.dataset.result=String(e));
"""
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp)
    for width,height in [(1280,850),(390,850),(1024,800)]:
        html = path/'test.html'
        if width == 1024:
            db=sqlite3.connect(path/'1024.db')
            with db:
                db.execute("CREATE TABLE betty_migrations(name TEXT PRIMARY KEY, applied TEXT DEFAULT CURRENT_TIMESTAMP)")
                db.execute("INSERT INTO betty_migrations(name) VALUES ('001_entries')")
                db.execute("CREATE TABLE entries(id INTEGER PRIMARY KEY,project TEXT,kind TEXT,title TEXT,note TEXT,stage TEXT,revision INTEGER DEFAULT 1,updated TEXT DEFAULT CURRENT_TIMESTAMP)")
                db.executemany("INSERT INTO entries(project,kind,title,note,stage) VALUES (?,'task',?,'','open')",[(str(i%2),'Граф '+str(i)) for i in range(1,10001)])
            db.close()
            script="""
(async()=>{
 const wait=async ok=>{for(let i=0;i<600;i++){if(ok())return;await new Promise(r=>setTimeout(r,20))}throw Error('wait')};
 await wait(()=>entries.length===20);
 $('projects').value='1';$('q').value='граф';await draw();
 if($('range').textContent!=='1–20 из 5000')throw Error('count');
 $('forward').click();await wait(()=>entries[0].id===9959);
 if($('projects').value!=='1'||$('q').value!=='граф')throw Error('filters');
 $('previous').click();await wait(()=>entries[0].id===9999);
 let data,downloaded=false;
 window.Blob=class extends Blob {
   constructor(parts,opts){super(parts,opts);data=JSON.parse(parts.join(''))}
 };
 HTMLAnchorElement.prototype.click=function(){downloaded=this.download.endsWith('.json')&&this.href.startsWith('blob:')};
 await $('export').onclick();
 if(!downloaded)throw Error('download');
 if(data.length!==10000||new Set(data.map(x=>x.id)).size!==10000)throw Error('export');
 document.body.dataset.result='pass';
})().catch(e=>document.body.dataset.result=String(e))
"""

        html.write_text((ROOT/'index.html').read_text().replace('</script>',script+'</script>'))
        proc = subprocess.Popen([liza,'serve',ROOT/'main.liza','--db',path/f'{width}.db',
                                 '--index',html,'--port','0'],stdout=subprocess.PIPE,text=True)
        try:
            url = proc.stdout.readline().split()[2]
            run = subprocess.run([chrome,'--headless','--disable-gpu','--no-first-run',
                '--disable-background-networking',f'--user-data-dir={path}/profile{width}',
                f'--window-size={width},{height}','--virtual-time-budget=18000','--dump-dom',
                f'--screenshot={path}/{width}.png',url],capture_output=True,text=True,timeout=30)
            if 'data-result="pass"' not in run.stdout:
                print(run.stderr[-500:],run.stdout[run.stdout.find('<body'):][:400])
                raise RuntimeError('Ошибка проверки интерфейса')
            if os.getenv('PREVIEW_DIR'):
                shutil.copy(path/f'{width}.png',Path(os.environ['PREVIEW_DIR'])/f'{width}.png')
            print(width, 'OK')
        finally:
            proc.terminate()
            proc.wait()
