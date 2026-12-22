"""警察庁「全国警察署の名称及び位置」（R06_keisatsusyo.csv、CC BY）から vendor/police.json を作る。

    python3 tools/make_police.py R06_keisatsusyo.csv

police.json：[[都道府県, 名称, 電話, 住所, [[管轄の名前, [その中の町など] | null, "other" | null], ...]], ...]
管轄の名前は、ツールの市町村の名前と比べられるように NFKC・空白なし・「ヶ」を「ケ」にそろえる。
"""
import csv, io, json, re, sys, unicodedata, pathlib

HERE = pathlib.Path(__file__).resolve().parent.parent
nz = lambda s: re.sub(r'\s+', '', unicodedata.normalize('NFKC', s)).replace('ヶ', 'ケ').replace('ヵ', 'ケ')


def split_top(s, seps='、,'):
    """「、」で分ける（かっこの中は分けない）"""
    out, cur, depth = [], '', 0
    for ch in s:
        if ch in '(（': depth += 1
        if ch in ')）': depth = max(0, depth - 1)
        if ch in seps and not depth:
            out.append(cur); cur = ''
        else:
            cur += ch
    out.append(cur)
    return [x.strip() for x in out if x.strip()]


def sub_name(tok):
    """「東みよし町（毛田（1613～番地）、中庄（…））」→「東みよし町|毛田|中庄」（かっこの中の地区だけが受け持ち）。
    「楢山（石塚町…を除く）」はかっこを取る"""
    m = re.match(r'^(.*?)[(（](.*)[)）]$', tok)
    if not m: return nz(tok)
    if re.search(r'除く|一部', m.group(2)): return nz(m.group(1))
    areas = [nz(re.sub(r'[(（].*?[)）]', '', a)) for a in split_top(m.group(2))]
    areas = [a for a in areas if a and not re.match(r'^[0-9~～\-・]+(番地?)?$', a)]
    return nz(m.group(1)) + ('|' + '|'.join(areas) if areas else '')


def subs(text):
    out, prev = [], ''
    for tok in split_top(text):
        n = sub_name(tok)
        if n.startswith('同') and prev: n = prev + n[1:]           # 「同２丁目」は前の町の名前
        prev = re.split(r'[0-9一二三四五六七八九十~|]', n)[0] or prev
        out.append(n)
    return out


MUNI = json.loads((HERE / 'vendor' / 'muni.json').read_text(encoding='utf-8'))
NAMES = set()
for _p, _g, _c in MUNI.values():
    NAMES.update(x for x in (nz(_c), nz(_g), nz(_g + _c)) if x)
    m_ = re.match(r'^(.+?市)(.+区)$', _c)
    if m_: NAMES.update((nz(m_.group(1)), nz(m_.group(2))))


def juris(text, city):
    base = (re.match(r'^(.+?市)(.+区)$', city) or [None, None])[1]   # 政令市（区だけ書かれているとき、市の名前を足す）
    full = lambda n: base + n if base and re.search(r'区$', n) and '市' not in n else n
    ents = []
    for line in text.split('\n'):
        line = unicodedata.normalize('NFKC', line).strip()
        if not line: continue
        head = re.split(r'[\s、,(（]', line)[0]
        head = re.sub(r'(の内|のうち).*$', '', head)
        if ents and ents[-1][1] is not None and nz(head) not in NAMES and not re.match(r'^[^、,]+?(の内|のうち)', line):
            ents[-1][1] += subs(line)            # 前の行の町の一覧のつづき
            continue
        m = re.match(r'^([^、,]+?)(?:の内|のうち)\s*(.*)$', line)      # 「丸の内」のような町の名前は除く（前に「、」がある）
        if m:
            n, rest = nz(m.group(1)), m.group(2)
            if re.search(r'管轄区域を除く', rest):
                ents.append([full(n), None, 'other'])
            elif re.search(r'を除く区域$', rest):          # 「飛行場の区域を除く区域」など：ほぼ全部
                ents.append([full(n), None, None])
            else:
                ents.append([full(n), subs(rest), None])
            continue
        toks = [t for t in re.split(r'\s+', line) if t]
        if not re.search(r'郡$', toks[0]): toks = [x for t in toks for x in split_top(t)]
        if len(toks) > 1 and re.search(r'郡$', toks[0]):
            ents.append([nz(toks[0]), subs('、'.join(toks[1:])), None])
        else:
            for t in toks:
                ents.append([full(nz(re.sub(r'\(.*\)', '', t))), None, None])
    return ents


rows = list(csv.reader(io.StringIO(open(sys.argv[1], encoding='utf-8-sig').read())))
head = next(r for r in rows if '名称' in r)
out = []
for r in rows[rows.index(head) + 1:]:
    d = dict(zip(head, r))
    if not d.get('名称'): continue
    out.append([d['都道府県'], d['名称'].strip(), d['電話番号'].strip(), d['全体表記'].strip(), juris(d['管轄区域'], nz(d['市区町村']))])
(HERE / 'vendor' / 'police.json').write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
print(len(out), 'stations')
