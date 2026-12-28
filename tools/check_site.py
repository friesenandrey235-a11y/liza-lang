"""Браузерная проверка итогового проекта учебника."""
from pathlib import Path
import shutil, subprocess, tempfile, sqlite3

root=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
    folder=Path(tmp)
    project=folder/'study'
    subprocess.run([root/'Betty/betty','new',project],check=True)
    html=(root/'books/site/index.html').read_text()
    test="""
    (async()=>{
      await refresh();
      input.value='<b>Пройти курс</b>';
      form.requestSubmit();
      for(let i=0;i<150;i++){
        if(list.firstChild && list.firstChild.textContent==='<b>Пройти курс</b>' && !list.querySelector('b')){
          document.body.dataset.result='pass';return;
        }
        await new Promise(r=>setTimeout(r,40));
      }
    })()
    """
    (project/'index.html').write_text(html.replace('</script>',test+'</script>'))
    process=subprocess.Popen([root/'liza-cli','serve',project/'main.liza','--db',folder/'study.db',
        '--index',project/'index.html','--port','0'],stdout=subprocess.PIPE,text=True)
    try:
        url=process.stdout.readline().split()[2]
        run=subprocess.run([shutil.which('google-chrome') or 'chromium','--headless','--disable-gpu',
            '--no-first-run','--disable-background-networking','--user-data-dir='+tmp+'/profile',
            '--virtual-time-budget=8000','--dump-dom',url],capture_output=True,text=True,timeout=30)
        assert 'data-result="pass"' in run.stdout, run.stderr[-500:]
        db=sqlite3.connect(folder/'study.db')
        assert db.execute('select title from tasks').fetchall()==[('<b>Пройти курс</b>',)]
        db.close()
        print('Study OK')
    finally:
        process.terminate()
        process.wait()
