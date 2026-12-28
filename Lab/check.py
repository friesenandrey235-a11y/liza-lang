"""Сопоставление мобильной ВМ с эталоном и тесты экрана из APK."""
from pathlib import Path
import tempfile, subprocess, random, zipfile, json, shutil
from liza.compiler import build
from liza.modules import load
from liza.vm import ARITIES, execute

program=build(load(Path("Lab/lessons.liza")), ARITIES)
rng=random.Random(41)
cases=[]
for i in range(100):
    matrix=[[rng.randrange(2) for _ in range(6)] for _ in range(6)]
    for name,args in [('bfs',[matrix,i%6]),('regions',[rng.sample(range(8),i%9),rng.sample(range(8),i%7)]),
                      ('product',[[[i,-i],[7,2]],[-5,i]])]:
        cases.append([name,args,execute(program,entry=name,arguments=args,limit=50000)])

with tempfile.TemporaryDirectory() as temp:
    root=Path(temp)/'assets'
    with zipfile.ZipFile("build/Liza-Lab-0.1.0.apk") as apk:
        for item in apk.namelist():
            if item.startswith('assets/'): apk.extract(item,temp)
    test=root/'vmtest.js'
    test.write_text((root/'lessons.js').read_text()+(root/'runtime.js').read_text()+
        "\nfor(const [fn,args,want] of "+json.dumps(cases)+")require('assert').deepStrictEqual(run(fn,...args),want);")
    subprocess.run(['node',test],check=True)
    print('300 comparisons OK')
    with (root/'app.js').open('a') as f:
        f.write("""
function check(ok){if(!ok)throw Error("failed")}
$('#next').click();check(index===1);$('#save').click();$('#history').click();
check($('#saved button'));$('#saved button').click();check(index===1);
$('#edit').click();$('#edges button').click();check(!edges.includes('AB'));
$('#edges button').click();$('#edit').click();
show(1);$('#choices button').click();check(!sets[0].includes(1));
show(2);check($('output').textContent==='17');$('#grid input').value=2;
$('#grid input').oninput();check($('output').textContent==='22');
$('form input').value=61;$('form button').click();check($('#grade').textContent.startsWith('Верно'));
show(0);check(document.documentElement.scrollWidth<=innerWidth);
document.body.dataset.result='pass';
""")
    for width in [360,412]:
        cmd=[shutil.which('google-chrome') or 'chromium','--headless','--no-first-run','--disable-background-networking',
             '--disable-gpu','--user-data-dir='+temp+'/profile'+str(width),'--window-size='+str(width)+',900',
             '--screenshot='+str(Path('build',f'lab-{width}.png').resolve()),'--dump-dom',(root/'index.html').as_uri()]
        result=subprocess.run(cmd,capture_output=True,text=True,timeout=25)
        if 'data-result="pass"' not in result.stdout:
            raise RuntimeError(result.stderr[-650:]+result.stdout[-450:])
        print(width,'OK')
