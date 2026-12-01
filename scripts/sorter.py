"""Usage (run inside the photo folder): sorter.py inventory | thumbs | move DECISIONS.tsv | audit | clean"""
import csv, hashlib, os, random, re, shutil, subprocess, sys
from collections import Counter

PHOTO = ('.jpg', '.jpeg', '.png', '.heic', '.heif', '.webp', '.gif', '.bmp', '.tif', '.tiff')
VIDEO = ('.mov', '.mp4', '.m4v', '.avi', '.mkv', '.webm', '.3gp')
INDEX, LOG = '_thumbs/index.csv', 'sorted.csv'
GENERATED = re.compile(r'(\d+|sample\d+)\.jpg|_f[012]\.png|index\.csv')


def sha(p):
    with open(p, 'rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def media():
    return sorted(f for f in os.listdir('.') if os.path.isfile(f) and f.lower().endswith(PHOTO + VIDEO))


def load_index():
    if not os.path.exists(INDEX):
        sys.exit('No _thumbs/index.csv: run "thumbs" first.')
    with open(INDEX, encoding='utf-8', newline='') as f:
        return {int(r['n']): r for r in csv.DictReader(f)}


def load_log():
    if not os.path.exists(LOG):
        return []
    with open(LOG, encoding='utf-8-sig', newline='') as f:
        rows = [r for r in list(csv.reader(f))[1:] if r]
    if any(len(r) != 4 for r in rows):
        sys.exit(f'{LOG} has a damaged row (interrupted write?): fix it before continuing.')
    return rows


def inventory():
    n, size = Counter(), Counter()
    for f in os.listdir('.'):
        if os.path.isfile(f) and f != LOG:
            e = os.path.splitext(f)[1].lower() or '(none)'
            n[e] += 1
            size[e] += os.path.getsize(f)
    for e, c in n.most_common():
        print(f'{e}: {c} files, {size[e]:,} bytes' + ('' if e in PHOTO + VIDEO else ' (not media, left alone)'))
    print(f'TOTAL: {sum(n.values())} files, {sum(size.values()):,} bytes')
    sub = sum(len(fs) for d, _, fs in os.walk('.') if d != '.' and '_thumbs' not in d.split(os.sep))
    print(f'In subfolders (not included): {sub}; already logged in {LOG}: {len(load_log())}')


def dhash(im):
    from PIL import Image
    g = im.convert('L').resize((9, 8), Image.LANCZOS).tobytes()
    return sum(1 << (y * 8 + x) for y in range(8) for x in range(8) if g[y * 9 + x] > g[y * 9 + x + 1])


def video_strip(f):
    from PIL import Image
    src = os.path.join('.', f)
    dur = float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', src], stderr=subprocess.DEVNULL).split()[0])
    frames = []
    for k, ts in enumerate((0, dur / 2, max(dur - .3, 0))):
        p = f'_thumbs/_f{k}.png'
        for t in (ts, max(ts - 1, 0), 0):  # the last frame can start earlier than dur-0.3
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', str(t), '-i', src, '-frames:v', '1', '-pix_fmt', 'rgb24', p], stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if os.path.exists(p):
                break
        try:
            with Image.open(p) as i0:
                im = i0.convert('RGB')
        finally:
            if os.path.exists(p):
                os.remove(p)
        size = im.size
        im.thumbnail((512, 512))
        frames.append(im)
    strip = Image.new('RGB', (sum(i.width for i in frames), max(i.height for i in frames)))
    x = 0
    for i in frames:
        strip.paste(i, (x, 0))
        x += i.width
    return strip, *size, '', dur


def photo_thumb(f):
    from PIL import Image, ImageOps
    with Image.open(f) as i0:
        e = i0.getexif()
        exif = str(e.get_ifd(0x8769).get(36867) or e.get(306) or '')
        im = ImageOps.exif_transpose(i0)
        w, h = im.size
        if im.mode in ('RGBA', 'LA', 'P'):
            im = im.convert('RGBA')
            bg = Image.new('RGB', im.size, 'white')
            bg.paste(im, mask=im.getchannel('A'))
            im = bg
        im = im.convert('RGB')
        im.thumbnail((512, 512), Image.LANCZOS)
    return im, w, h, exif, ''


def thumbs():
    if os.path.exists(INDEX):
        sys.exit('_thumbs/index.csv already exists: keep using it so IDs stay valid (run "clean" to start over).')
    files = media()
    if not files:
        sys.exit('No photos or videos here.')
    if any(f.lower().endswith(VIDEO) for f in files) and not (shutil.which('ffmpeg') and shutil.which('ffprobe')):
        sys.exit('Videos found but ffmpeg/ffprobe is not on PATH.')
    if any(f.lower().endswith(('.heic', '.heif')) for f in files):
        try:
            import pillow_heif
        except ImportError:
            sys.exit('HEIC files found: pip install pillow-heif')
        pillow_heif.register_heif_opener()
    from PIL import Image, ImageDraw, ImageFilter, ImageStat
    os.makedirs('_thumbs', exist_ok=True)
    rows = []
    for n, f in enumerate(files, 1):
        digest = sha(f)
        try:
            im, w, h, exif, dur = (video_strip if f.lower().endswith(VIDEO) else photo_thumb)(f)
            im.info.clear()  # Pillow would copy the JPEG comment into the thumbnail
            im.save(f'_thumbs/{n:03d}.jpg', quality=85)
            edges = im.convert('L').filter(ImageFilter.Kernel((3, 3), (0, 1, 0, 1, -4, 1, 0, 1, 0), 1, 128))
            rows.append([n, f, w, h, exif, dur, round(ImageStat.Stat(edges).var[0]), dhash(im), digest, ''])
        except Exception as x:
            rows.append([n, f, '', '', '', '', '', '', digest, f'{type(x).__name__}: {x}'])
    ok = [r for r in rows if not r[9]]
    pick = sorted(random.sample(ok, min(150, len(ok))))
    for a in range(0, len(pick), 20):
        sheet = Image.new('RGB', (1500, 1200), 'black')
        d = ImageDraw.Draw(sheet)
        for j, r in enumerate(pick[a:a + 20]):
            with Image.open(f'_thumbs/{r[0]:03d}.jpg') as i:
                i.thumbnail((296, 296))
                x, y = j % 5 * 300, j // 5 * 300
                sheet.paste(i, (x + (300 - i.width) // 2, y + (300 - i.height) // 2))
            d.rectangle((x, y, x + 12 * len(str(r[0])) + 8, y + 22), fill='yellow')
            d.text((x + 3, y), str(r[0]), fill='red', font_size=20)
        sheet.save(f'_thumbs/sample{a // 20 + 1}.jpg', quality=85)
    # Written last: its presence means the thumbnail run finished.
    with open(INDEX, 'w', newline='', encoding='utf-8') as o:
        c = csv.writer(o)
        c.writerow('n file w h exif dur sharp dhash sha256 error'.split())
        c.writerows(rows)
    print(f'{len(ok)} thumbnails, {len(rows) - len(ok)} errors, {len(pick)} in sample sheets')
    print('-- cannot open (send to _Review)')
    for r in rows:
        if r[9]:
            print(r[0], r[1], r[9])
    print('-- duplicates: id id exact|distance')
    # shortcut: O(n^2) pair check, switch to a BK-tree past ~10k files
    for i, r in enumerate(rows):
        for q in rows[i + 1:]:
            if r[8] == q[8]:
                print(r[0], q[0], 'exact')
            elif not r[9] and not q[9] and (r[7] ^ q[7]).bit_count() <= 6:
                print(r[0], q[0], (r[7] ^ q[7]).bit_count())
    print('-- files')
    for r in ok:
        print(r[0], r[1], f'{r[2]}x{r[3]}', r[4], 'sharp', r[6])


def read_decisions(path, idx):
    out, seen = [], set()
    with open(path, encoding='utf-8-sig') as f:
        for no, line in enumerate(f, 1):
            if not line.strip():
                continue
            p = line.rstrip('\r\n').split('\t')
            if len(p) != 3 or not all(s.strip() for s in p) or not p[0].strip().isdigit():
                sys.exit(f'Line {no}: expected ID<TAB>folder<TAB>reason')
            n, cat, why = int(p[0]), p[1].strip().replace('\\', '/').rstrip('/'), p[2].strip()
            parts = cat.split('/')
            if n not in idx or n in seen:
                sys.exit(f'Line {no}: unknown or repeated ID {n}')
            if any(not s or s.strip(' .') != s or re.search(r'[<>:"|?*\x00-\x1f]', s) for s in parts) or parts[0].lower() == '_thumbs':
                sys.exit(f'Line {no}: bad folder {cat!r}')
            if idx[n]['error'] and parts[0] != '_Review':
                sys.exit(f'Line {no}: ID {n} could not be opened, it must go to _Review')
            seen.add(n)
            out.append((n, cat, why))
    return out


def slots(cat, f):
    """cat/f, then cat/_same_name_2/f, cat/_same_name_3/f, ..."""
    k = 1
    while True:
        yield k, f'{cat}/{f}' if k == 1 else f'{cat}/_same_name_{k}/{f}'
        k += 1


def move(path):
    idx = load_index()
    decisions = read_decisions(path, idx)
    log = load_log()
    done, taken = {r[0] for r in log}, {r[1] for r in log}
    new = not os.path.exists(LOG) or not os.path.getsize(LOG)
    moved = 0
    with open(LOG, 'a', newline='', encoding='utf-8-sig' if new else 'utf-8') as o:
        w = csv.writer(o)
        if new:
            w.writerow(['original_path', 'new_path', 'category', 'reason'])
        for n, cat, why in decisions:
            f, want = idx[n]['file'], idx[n]['sha256']
            here = os.path.exists(f)
            if f in done and not here:
                continue
            if here:
                if sha(f) != want:
                    sys.exit(f'Changed since inventory, not moved: {f}')
                k, dst = next((k, p) for k, p in slots(cat, f) if not os.path.lexists(p))
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                # shortcut: Windows refuses to overwrite here; elsewhere only the check above protects, fine for one process
                os.rename(f, dst)
            else:  # moved just before an interruption: log it now
                for k, dst in slots(cat, f):
                    if not os.path.exists(dst):
                        sys.exit(f'Missing from both source and target: {f}')
                    if dst not in taken and sha(dst) == want:
                        break
            if sha(dst) != want:
                sys.exit(f'Hash changed during move: {dst}')
            if k > 1:
                why += ' (same name already in target, both kept)'
            w.writerow([f, dst, cat, why])
            o.flush()
            os.fsync(o.fileno())
            done.add(f)
            taken.add(dst)
            moved += 1
            if moved % 50 == 0:
                print(f'progress: {moved} in this run')
    print(f'moved {moved}; logged in total {len(taken)}; still in folder {len(media())}')


def audit():
    idx, log = load_index(), load_log()
    bad, notes, by_name = [], [], {}
    current = {r['file'] for r in idx.values()}
    for r in log:
        if not os.path.isfile(r[1]):
            (bad if r[0] in current else notes).append(f'logged but missing: {r[1]}')
        elif os.path.basename(r[1]) != r[0]:
            bad.append(f'renamed: {r[1]}')
        else:
            by_name.setdefault(r[0], []).append(sha(r[1]))
    for r in idx.values():
        if r['sha256'] not in by_name.get(r['file'], []):
            bad.append(f'not sorted or content changed: {r["file"]}')
    logged = {r[1] for r in log}
    if len(logged) != len(log):
        bad.append('a new path is logged twice')
    for cat in {r[2] for r in log}:
        for d, _, fs in os.walk(cat):
            notes += [f'not in log (was already there?): {p}' for p in (os.path.join(d, f).replace(os.sep, '/') for f in fs) if p not in logged]
    notes += [f'added after thumbs, not sorted: {f}' for f in media() if f not in current]
    for c, k in sorted(Counter(r[2] for r in log).items()):
        print(k, c)
    for r in log:
        if r[2].startswith('_Review'):
            print('CHECK', r[1], '|', r[3])
    for s in notes:
        print('NOTE', s)
    print('AUDIT FAILED\n' + '\n'.join(bad) if bad else f'AUDIT PASSED: {len(log)} files, names and hashes unchanged')
    sys.exit(bool(bad))


def clean():
    if not os.path.isdir('_thumbs'):
        return print('No _thumbs folder.')
    extra = [f for f in os.listdir('_thumbs') if not GENERATED.fullmatch(f) or not os.path.isfile(f'_thumbs/{f}')]
    if extra:
        sys.exit(f'Not removed, _thumbs holds files this script did not make: {extra}')
    for f in os.listdir('_thumbs'):
        os.remove(f'_thumbs/{f}')
    os.rmdir('_thumbs')
    print('_thumbs removed')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')
    cmds = {'inventory': inventory, 'thumbs': thumbs, 'audit': audit, 'clean': clean}
    if len(sys.argv) == 3 and sys.argv[1] == 'move':
        move(sys.argv[2])
    elif len(sys.argv) == 2 and sys.argv[1] in cmds:
        cmds[sys.argv[1]]()
    else:
        sys.exit(__doc__)
