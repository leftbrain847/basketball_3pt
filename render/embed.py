# Embeds the rendered stills (from render/arena.py) into index.html as one <script id="assets"> block,
# so the page and its day snapshot stay a single self-contained file.
#   python3 render/embed.py <render_out_dir> index.html
import base64, json, sys, re
from pathlib import Path

out, page = Path(sys.argv[1]), Path(sys.argv[2])
meta = json.loads((out / 'meta.json').read_text())
# The court is left/right symmetric and the camera's centre is the image centre, so the right wing (3) and right
# corner (4) are mirror images of the left wing (1) and left corner (0).
from PIL import Image, ImageOps
for src, dst in ((1, 3), (0, 4)):
    if str(dst) in meta['racks']: continue
    ImageOps.mirror(Image.open(out / f'bg{src}.webp')).save(out / f'bg{dst}.webp', quality=80)
    for k in range(len(meta['sways'])):
        ImageOps.mirror(Image.open(out / f'net{src}_{k}.webp')).save(out / f'net{dst}_{k}.webp', quality=88)
    x, y, w, h = meta['racks'][str(src)]['crop']
    meta['racks'][str(dst)] = {'crop': [meta['iw'] - x - w, y, w, h], 'mirrorOf': src}
uri = lambda p: 'data:image/webp;base64,' + base64.b64encode(p.read_bytes()).decode()
racks = sorted(meta['racks'], key=int)
assets = {
    'iw': meta['iw'], 'ih': meta['ih'], 'F': meta['F'], 'cx': meta['cx'], 'cy': meta['cy'], 'sways': meta['sways'],
    'bg': [uri(out / f'bg{i}.webp') for i in racks],
    'crop': [meta['racks'][i]['crop'] for i in racks],
    'net': [[uri(out / f'net{i}_{k}.webp') for k in range(len(meta['sways']))] for i in racks],
    'ball': [uri(out / f'ball{m}.webp') for m in (0, 1)],
}
assert len(assets['bg']) == 5, 'need all 5 racks rendered'
block = '<script id="assets">\nconst ASSETS = ' + json.dumps(assets, separators=(',', ':')) + ';\n</script>'
html = page.read_text()
if '<script id="assets">' in html:
    html = re.sub(r'<script id="assets">.*?</script>', lambda m: block, html, count=1, flags=re.S)
else:
    html = html.replace('<script id="logic">', block + '\n<script id="logic">', 1)
page.write_text(html)
print(f'embedded {len(block) // 1024} KB')
