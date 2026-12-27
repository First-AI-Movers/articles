"""Runs the new hook examples (examples.py, NEW) in dummy projects.
Usage: python3 run_test.py <new folder>. Needs Claude Code with a login, git, jq, and next to this file a folder tools/
with "npm install eslint prettier" and a Python environment tools/venv with black and pytest."""
import json,os,pathlib,subprocess,sys,concurrent.futures as cf
from examples import NEW
R=pathlib.Path(sys.argv[1]).resolve(); R.mkdir(); T=pathlib.Path(__file__).resolve().parent/'tools'
JS='Use the Write tool once: create a.js with exactly this one line: var  x = missing + 1;'
D={"lint":[JS],"both":[JS],"format":['Use the Write tool three times: data.json with exactly {"a":1,"b":[1,2]} ; b.py with exactly x = { "a":1 } ; n.txt with exactly a   b'],"tests":['Read calc.py, then use the Edit tool once: replace "a + b" with "a - b".'],"page2":['Use the Write tool twice: s.sh with exactly echo hi ; a.js with exactly const  a={b:1}']}
def go(n):
    p=R/n; (p/'.claude').mkdir(parents=True); (p/'tests').mkdir(); (p/'.claude/settings.json').write_text(json.dumps({"hooks":NEW[n]})); (p/'node_modules').symlink_to(T/'node_modules'); (p/'package.json').write_text('{"type":"module"}')
    (p/'eslint.config.js').write_text('export default [{rules:{"no-var":"error","no-undef":"error"}}];\n'); (p/'calc.py').write_text('def add(a, b):\n    return a + b\n'); (p/'tests/test_calc.py').write_text('import sys; sys.path.insert(0, ".")\nfrom calc import add\n\n\ndef test_add():\n    assert add(1, 2) == 3, "C:\\\\code END-OF-TEXT"\n'); subprocess.run(['git','init','-q',str(p)],check=True)
    env={**os.environ,'PATH':str(T/'venv/bin')+':'+os.environ['PATH']}
    r=subprocess.run(['claude','-p','This is a test in a dummy project. '+D[n][0]+' Then stop. Do not repair anything.','--model','claude-haiku-5-5','--setting-sources','project','--allowedTools','Read','Write','Edit','--output-format','stream-json','--verbose'],cwd=p,capture_output=True,text=True,stdin=subprocess.DEVNULL,timeout=100,env=env)
    sid=next(json.loads(l)['session_id'] for l in r.stdout.splitlines() if l.startswith('{') and 'session_id' in l)
    C=pathlib.Path(os.environ.get('CLAUDE_CONFIG_DIR') or pathlib.Path.home()/'.claude')
    rec=[json.loads(l) for f in C.glob(f'projects/*/{sid}.jsonl') for l in f.read_text().splitlines()]
    seen=' '.join(json.dumps(d['attachment']) for d in rec if 'blocking_error' in str((d.get('attachment') or {}).get('type')))
    fs={f:(p/f).read_text() for f in ('a.js','b.py','data.json','n.txt','s.sh','calc.py') if (p/f).exists()}
    if 'data.json' in fs: json.loads(fs['data.json'])
    return n,'no-undef' in seen,'END-OF-TEXT' in seen,{k:v for k,v in fs.items() if k!='calc.py' or n=='tests'}
with cf.ThreadPoolExecutor(5) as ex:
    print('name | lint error reached Claude | whole test message reached Claude | files')
    for x in ex.map(go,D): print(*x,sep=' | ')
