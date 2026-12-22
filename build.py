"""src/業務計画書づくり.html の部品（cdnjs・jsDelivr から読むもの）を
vendor/ に置いた中身に置き換えて、dist/業務計画書づくり.html（ネットがなくても動く 1 つの HTML）を作る。

    python3 build.py
"""
import base64
import json
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
NAME = '業務計画書づくり.html'
CDN = 'https://cdnjs.cloudflare.com/ajax/libs'


def vendor(name):
    # </script> がそのまま入っていると HTML が途中で切れるので逃がす
    return (HERE / 'vendor' / name).read_text(encoding='utf-8').replace('</script', '<\\/script')


def replace_once(html, old, new):
    if html.count(old) != 1:
        raise SystemExit(f'置き換える所が見つからない: {old[:80]}')
    return html.replace(old, new)


html = (HERE / 'src' / NAME).read_text(encoding='utf-8')
html = replace_once(html, f'<script src="{CDN}/pdf.js/3.11.174/pdf.min.js"></script>',
                    '<script>\n' + vendor('pdf.min.js') + '\n</script>')
html = replace_once(html, f'<script src="{CDN}/jszip/3.10.1/jszip.min.js"></script>',
                    '<script>\n' + vendor('jszip.min.js') + '\n</script>')
html = replace_once(html, f'<script src="{CDN}/xlsx/0.18.5/xlsx.full.min.js"></script>',
                    '<script>\n' + vendor('xlsx.full.min.js') + '\n</script>')
html = replace_once(html, f'<script id="pdfWorkerSrc" type="text/plain" data-src="{CDN}/pdf.js/3.11.174/pdf.worker.min.js"></script>',
                    '<script id="pdfWorkerSrc" type="text/plain">\n' + vendor('pdf.worker.min.js') + '\n</script>')

# 日本語の PDF の文字を読むための表（CMap）
cmaps = {p.stem: base64.b64encode(p.read_bytes()).decode('ascii')
         for p in sorted((HERE / 'vendor' / 'cmaps').glob('*.bcmap'))}
old = '<script id="cmapData" type="application/json" data-src="https://cdn.jsdelivr.net/npm/pdfjs-dist@3.11.174/cmaps/">{}</script>'
html = replace_once(html, old, old.replace('>{}<', '>' + json.dumps(cmaps) + '<'))

# 前に作った「フローチャート・工程表作成ツール（フロー・工程表のみ）」を中に入れる。
# 保存場所の名前を変えて、単体のツールで作ったものを上書きしないようにする（横家くん４ の元のファイルは変えない）
fk = (HERE / 'vendor' / 'flow-koutei.html').read_text(encoding='utf-8')
for k in ('fc-tool-v1', 'koutei-tool-v1', 'fc-koutei-view'):
    if f'"{k}"' not in fk:
        raise SystemExit(f'フローチャート・工程表作成ツールの保存場所 {k} が見つからない')
    fk = fk.replace(f'"{k}"', f'"gk-{k}"')
html = replace_once(html, '<script id="flowToolSrc" type="text/plain"></script>',
                    '<script id="flowToolSrc" type="text/plain">' + base64.b64encode(fk.encode('utf-8')).decode('ascii') + '</script>')

# 労働基準監督署の一覧（厚生労働省の所在地一覧から）、市町村の一覧（国土地理院の市区町村コード＋郡の名前）、
# 警察署（警察庁）・消防本部（消防庁 全国消防便覧）・病院（厚生労働省 医療情報ネット＋地方厚生局）の一覧。作り方は tools/
for sid, fname, empty in (('kantokuData', 'kantoku.json', '[]'), ('muniData', 'muni.json', '{}'), ('policeData', 'police.json', '[]'),
                          ('fireData', 'fire.json', '[]'), ('hospData', 'hosp.json', '[]')):
    data = json.loads((HERE / 'vendor' / fname).read_text(encoding='utf-8'))
    old = f'<script id="{sid}" type="application/json" data-src="../vendor/{fname}">{empty}</script>'
    html = replace_once(html, old, old.replace(f'>{empty}<', '>' + json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/') + '<'))

out = HERE / 'dist' / NAME
out.parent.mkdir(exist_ok=True)
out.write_text(html, encoding='utf-8')
print(f'{out}  {out.stat().st_size / 1024 / 1024:.1f} MB')
