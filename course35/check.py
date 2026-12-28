from pathlib import Path
import subprocess, tempfile, json
from lessons import lessons

root = Path(__file__).resolve().parents[1]
folder = root/'course35/src'
(folder/'liza.json').write_text(json.dumps(dict(name='course',version='1.0.0',entry='21.liza',dependencies={'betty':'vendor/betty'}),indent=2)+'\n')
cli = root/'liza-cli'
def check(args,expected):
    p = subprocess.run([cli,*args],cwd=folder,capture_output=True,text=True,timeout=12)
    if p.returncode or p.stdout.strip()!=expected:
        raise RuntimeError(f'{args}: {p.stderr[:500]} {p.stdout!r} != {expected!r}')

for i,(_,_,code,_,_,_,answer,*_) in enumerate(lessons,1):
    (folder/f'{i:02}.liza').write_text(code+'\n')
    (folder/f'{i:02}-answer.liza').write_text(answer+'\n')
check(['pkg','lock'],'OK')
errors = []
for i,(_,_,code,out,_,_,answer,expected,_,mode) in enumerate(lessons,1):
    main,solution = f'{i:02}.liza',f'{i:02}-answer.liza'
    try:
        if mode=='http':
            check(['test',solution,'--app',main,'--explain'],expected)
        else:
            for path,want in [(main,out),(solution,expected)]:
                with tempfile.TemporaryDirectory() as tmp:
                    args = ['run',path,'--db',str(Path(tmp)/'study.db')] if mode=='db' else [mode,path]
                    check(args,want)
        print(i,'OK')
    except RuntimeError as exc:
        print(i,exc)
        errors.append(i)
if errors:
    raise SystemExit('Failed '+str(errors))
