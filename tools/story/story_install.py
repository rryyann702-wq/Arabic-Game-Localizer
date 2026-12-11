"""Install a verified story host-slot archive into the story pack (in place, same size).
Safety: game must be closed; the current region must be the original or one of our verified builds;
the original region is kept in two backup places; the write is read back and compared."""
import sys, os, json, hashlib, shutil, stat, subprocess, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from story_common import *
from story_verify import verify

BEST = os.environ.get('BACKUP_DIR', os.path.join(WS, 'backup'))
HIST = os.path.join(WS, 'install_history.json')

def sha(b): return hashlib.sha256(b).hexdigest()

def game_running():
    out = subprocess.run(['tasklist', '/NH'], capture_output=True, text=True, creationflags=0x08000000).stdout.lower()
    return 'larp.exe' in out or 'gta vi - darner' in out

def main(new_path):
    if game_running(): print('GAME RUNNING - not installing'); return 2
    if os.path.getsize(STORY) != STORY_SIZE: print('unexpected story pack size'); return 3
    rep = verify(new_path)
    if not rep['ok']: print('verify failed', rep); return 4
    new = open(new_path, 'rb').read(); orig = open(ORIG_KR, 'rb').read()
    assert len(new) == len(orig) == S_KR_LEN
    hist = json.load(open(HIST)) if os.path.exists(HIST) else {'original': sha(orig), 'installed': []}
    known = {hist['original']} | {h['sha'] for h in hist['installed']}
    cur = read_region(STORY, S_KR, S_KR_LEN)
    if sha(cur) not in known: print('current region unknown - refusing', sha(cur)); return 5
    # backups of the original region
    os.makedirs(BEST, exist_ok=True)
    for p in (os.path.join(BEST, 'story_korean_original.bin'),):
        if not os.path.exists(p) or sha(open(p, 'rb').read()) != hist['original']:
            shutil.copyfile(ORIG_KR, p)
    os.chmod(STORY, stat.S_IWRITE | stat.S_IREAD)
    with open(STORY, 'r+b') as f:
        f.seek(S_KR); f.write(new); f.flush(); os.fsync(f.fileno())
    back = read_region(STORY, S_KR, S_KR_LEN)
    ok = back == new and os.path.getsize(STORY) == STORY_SIZE
    hist['installed'].append({'sha': sha(new), 'time': time.strftime('%Y-%m-%d %H:%M:%S'), 'ok': ok,
                              'arabic': rep['arabic'], 'english': rep['english'], 'blank': rep['blank']})
    json.dump(hist, open(HIST, 'w'), indent=1)
    print('installed' if ok else 'READBACK MISMATCH', sha(new), rep)
    return 0 if ok else 6

def restore_original():
    if game_running(): print('GAME RUNNING'); return 2
    orig = open(ORIG_KR, 'rb').read()
    with open(STORY, 'r+b') as f:
        f.seek(S_KR); f.write(orig); f.flush(); os.fsync(f.fileno())
    print('restored original', read_region(STORY, S_KR, S_KR_LEN) == orig); return 0

if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == '--restore': sys.exit(restore_original())
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(WS, 'story_korean_arabic.bin')))
