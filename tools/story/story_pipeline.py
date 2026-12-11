"""Unattended pipeline for the story dialogue:
 1. install the interim build (reused Arabic + English instead of empty lines) as soon as the game is closed
 2. translate the remaining story lines with the local LLM (pauses itself while the game runs)
 3. build + verify the final archive, install it when the game is closed
Progress: pipeline_log.txt"""
import sys, os, json, time, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from story_common import WS
import story_install

PY = sys.executable
LOG = os.path.join(WS, 'pipeline_log.txt')
def log(m):
    line = time.strftime('%Y-%m-%d %H:%M:%S ') + m
    print(line, flush=True)
    with open(LOG, 'a', encoding='utf8') as f: f.write(line + '\n')

def run(script, *args):
    log('run ' + script + ' ' + ' '.join(args))
    r = subprocess.run([PY, os.path.join(WS, script), *args], cwd=WS)
    log(f'{script} exit {r.returncode}')
    return r.returncode

def install_when_closed(path, label):
    told = False
    while True:
        if not story_install.game_running():
            rc = story_install.main(path)
            log(f'install {label}: rc={rc}')
            return rc
        if not told: log(f'{label}: waiting for the game to be closed before installing'); told = True
        time.sleep(15)

def main():
    os.environ['PYTHONIOENCODING'] = 'utf-8'
    interim = os.path.join(WS, 'story_korean_interim.bin')
    if os.path.exists(interim) and '--skip-interim' not in sys.argv:
        install_when_closed(interim, 'interim')
    while True:
        rc = run('story_llm.py')
        if rc == 0: break
        log('llm step failed, retry in 60s'); time.sleep(60)
    if run('story_build.py') != 0: log('build failed'); return 1
    if run('story_verify.py') != 0: log('verify failed'); return 1
    rc = install_when_closed(os.path.join(WS, 'story_korean_arabic.bin'), 'final')
    log('PIPELINE DONE' if rc == 0 else 'PIPELINE INSTALL FAILED')
    return rc

if __name__ == '__main__':
    sys.exit(main())
