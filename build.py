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

out = HERE / 'dist' / NAME
out.parent.mkdir(exist_ok=True)
out.write_text(html, encoding='utf-8')
print(f'{out}  {out.stat().st_size / 1024 / 1024:.1f} MB')
