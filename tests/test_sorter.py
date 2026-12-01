"""python tests/test_sorter.py  (synthetic files in a temp folder; needs Pillow and ffmpeg)"""
import os, subprocess, sys, tempfile
from PIL import Image

SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'scripts', 'sorter.py')


def run(*a, ok=True):
    r = subprocess.run([sys.executable, SCRIPT, *a], capture_output=True, text=True, encoding='utf-8')
    assert (r.returncode == 0) == ok, (a, r.stdout, r.stderr)
    assert 'Traceback' not in r.stderr, r.stderr
    return r.stdout + r.stderr


def read(p):
    with open(p, encoding='utf-8-sig') as f:
        return f.read()


def write(p, s, enc='utf-8'):
    with open(p, 'w', encoding=enc) as f:
        f.write(s)


def decide(*rows):
    write('../d.tsv', ''.join('\t'.join(map(str, r)) + '\n' for r in rows))
    return '../d.tsv'


def size(p):
    with Image.open(p) as i:
        return i.size


with tempfile.TemporaryDirectory() as t:
    os.mkdir(os.path.join(t, 'photos 照片'))
    os.chdir(os.path.join(t, 'photos 照片'))
    Image.effect_noise((900, 600), 80).convert('RGB').save('a.jpg', comment=b'PRIVATE')
    with open('a.jpg', 'rb') as s, open('b.jpg', 'wb') as d:
        d.write(s.read())
    Image.linear_gradient('L').save('c.png')
    write('d.jpg', 'broken')
    write('notes.txt', 'keep me')
    subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'testsrc=d=2:s=320x240:r=10', '-pix_fmt', 'yuv420p', 'e 视频.mp4'], check=True)

    out = run('inventory')
    assert 'TOTAL: 6 files' in out and '.txt: 1' in out
    assert not os.path.exists('sorted.csv') and not os.path.exists('_thumbs')
    out = run('thumbs')
    assert '1 2 exact' in out and '4 d.jpg' in out
    assert max(size('_thumbs/001.jpg')) == 512 and size('_thumbs/005.jpg') == (960, 240)
    with open('_thumbs/001.jpg', 'rb') as f:
        assert b'PRIVATE' not in f.read()
    run('thumbs', ok=False)

    for bad in [(1, '../x', 'r'), (1, '/x', 'r'), (1, 'C:/x', 'r'), (1, '_thumbs', 'r'), (99, 'x', 'r'), (4, '01_X', 'r'), (1, 'x')]:
        run('move', decide(bad), ok=False)
    run('move', decide((1, 'A', 'r'), (1, 'B', 'r')), ok=False)
    assert os.path.exists('a.jpg') and not os.path.exists('sorted.csv')

    write('sorted.csv', '')                      # crash before the header was written
    os.mkdir('01_甲')
    write('01_甲/a.jpg', 'already here')
    run('move', decide((1, '01_甲', 'same name'), (2, '_Review/Duplicates', 'dup of 1')))
    assert read('01_甲/a.jpg') == 'already here' and os.path.exists('01_甲/_same_name_2/a.jpg')
    run('audit', ok=False)                       # unfinished
    os.mkdir('02_B')
    os.rename('c.png', '02_B/c.png')             # crash after the move, before the log
    rows = decide((1, '01_甲', 'x'), (2, '_Review/Duplicates', 'x'), (3, '02_B', 'x'), (4, '_Review/Unsure', 'corrupt'), (5, '03_Video', 'x'))
    assert 'moved 3; logged in total 5; still in folder 0' in run('move', rows)
    assert 'moved 0' in run('move', rows)
    write('late.jpg', 'x')
    out = run('audit')                           # the user's own files are notes, not failures
    assert 'AUDIT PASSED: 5' in out and 'there?): 01_甲/a.jpg' in out and 'not sorted: late.jpg' in out
    os.remove('late.jpg')
    good = read('sorted.csv')
    write('sorted.csv', good + 'torn,ro')
    assert 'damaged row' in run('move', rows, ok=False)
    write('sorted.csv', good, 'utf-8-sig')

    assert read('sorted.csv').splitlines()[0] == 'original_path,new_path,category,reason'

    with open('02_B/c.png', 'ab') as f:
        f.write(b'!')
    assert 'content changed: c.png' in run('audit', ok=False)
    write('_thumbs/mine.txt', 'x')
    run('clean', ok=False)
    assert os.path.exists('_thumbs/001.jpg')
    os.remove('_thumbs/mine.txt')
    run('clean')
    os.remove('02_B/c.png')                      # moved away by the user after an earlier round
    Image.new('RGB', (1, 1)).save('a.jpg')       # new file reusing an already logged name
    subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'testsrc=d=0.1:s=64x64:r=10', '-pix_fmt', 'yuv420p', './-short.mp4'], check=True)
    assert '2 thumbnails, 0 errors' in run('thumbs')
    run('move', decide((1, '03_Video', 'x'), (2, '01_甲', 'x')))
    assert os.path.exists('01_甲/_same_name_3/a.jpg')
    out = run('audit')
    assert 'AUDIT PASSED: 7' in out and 'NOTE logged but missing: 02_B/c.png' in out
    run('clean')
    assert not os.path.exists('_thumbs') and read('notes.txt') == 'keep me'
    os.chdir('/')
print('all tests passed')
