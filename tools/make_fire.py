"""消防庁「全国消防便覧」（令和4年3月、PDF）から vendor/fire.json を作る（pdftotext が要る）。

    python3 tools/make_fire.py 20220304_binran.pdf

fire.json：[[都道府県, 消防本部の名前, 代表電話, 住所, [受け持ちの市町村コード], [[市町村コード, 一部の地区], ...]], ...]
受け持ちの市町村は、構成市町村の欄・本部の名前と住所の市町村・消防団の欄（右の欄）から。
"""
import re, json, unicodedata, collections
import subprocess, sys, pathlib
HERE = pathlib.Path(__file__).resolve().parent.parent
txt = subprocess.run(['pdftotext', '-layout', sys.argv[1], '-'], capture_output=True, text=True).stdout
pages = txt.split('\f')
PREFS = '北海道 青森県 岩手県 宮城県 秋田県 山形県 福島県 茨城県 栃木県 群馬県 埼玉県 千葉県 東京都 神奈川県 新潟県 富山県 石川県 福井県 山梨県 長野県 岐阜県 静岡県 愛知県 三重県 滋賀県 京都府 大阪府 兵庫県 奈良県 和歌山県 鳥取県 島根県 岡山県 広島県 山口県 徳島県 香川県 愛媛県 高知県 福岡県 佐賀県 長崎県 熊本県 大分県 宮崎県 鹿児島県 沖縄県'.split()
short = {p[:-1] if p[-1] in '県府都' and p != '北海道' else p: p for p in PREFS}
nk = lambda s: unicodedata.normalize('NFKC', s)
def left(line):
    # いちばん左の欄（行頭から 2 つ以上の空白まで）
    if len(line) - len(line.lstrip(' ')) > 3: return ''
    return re.split(r'\s{2,}', line.strip())[0] if line.strip() else ''
hqs = []
cur = None
for pg in pages:
    m = re.search(r'―\s*(\S+?)-\d+\s*―', pg)
    pref = short.get(m.group(1)) if m else None
    lines = pg.split('\n')
    i = 0
    while i < len(lines):
        ln = lines[i]
        if ln.startswith('□') or ln.startswith('［非常備］'):
            carry = []
            if cur:
                # 見出しのすぐ上の行の右の欄は、次の本部のもの
                carry = cur['tlines'][-4:]; cur['tlines'] = cur['tlines'][:-4]
                hqs.append(cur)
            cur = {'pref': pref, 'lines': [], 'tlines': carry, 'jobi': ln.startswith('□')}
            rest = ln[1:] if ln.startswith('□') else ''
            cur['lines'].append(rest); cur['tlines'].append(ln)
        elif cur is not None:
            cur['lines'].append(ln); cur['tlines'].append(ln)
        i += 1
if cur: hqs.append(cur)
out = []
for h in hqs:
    if not h['jobi']: continue
    L = h['lines']
    lefts = [left(x) for x in L]
    # 名前：「消防長」の行までの左の欄をつないで、「消防本部・消防局・消防庁」まで
    RANK = r'^消防(総監|司監|正監|監|司令長|司令補|司令|士長)'
    ki = next((j for j, t in enumerate(lefts) if re.match(r'^消防(局)?長', t)), None)
    kr = next((j for j, t in enumerate(lefts) if re.match(RANK, t)), None)
    if ki is None and kr is None: continue
    if ki is None or (kr is not None and kr < ki): ki = kr - 1 if kr > 0 and not lefts[kr - 1] else kr
    head_end = min(x for x in (ki, kr) if x is not None)
    name = re.sub(r'[\s\d]+', '', ''.join(lefts[:head_end]))
    mm = re.search(r'^(.*?(消防本部|消防局|消防庁))', name)
    name = mm.group(1) if mm else name
    # 住所：消防長の階級・名前の行のあと、〒 の前まで。電話：〒 のあとの最初の番号
    addr, tel, zipc = '', '', ''
    j = (kr + 1) if kr is not None and kr >= ki else ki + 1
    while j < len(lefts) and not lefts[j]: j += 1
    if j < len(lefts) and re.match(RANK, lefts[j]): j += 1     # 階級と名前の行
    while j < min(len(lefts), ki + 25):
        t = lefts[j]
        if t.startswith('〒'):
            zipc = t[1:].strip()
            for t2 in lefts[j + 1:j + 12]:
                if t2.startswith('〒'): continue
                mm = re.search(r'\(?(0[1-9]\d{0,3})\)?\s*-?\s*(\d{1,4})-(\d{3,4})', nk(t2)) or re.search(r'(0[1-9]\d{0,3})\((\d{1,4})\)(\d{3,4})', nk(t2))
                if mm: tel = f'{mm.group(1)}-{mm.group(2)}-{mm.group(3)}'; break
            break
        if t and not re.match(r'^(消|防|長|次|参|事|理|本部)$', t): addr += t
        j += 1
    # 構成市町村（「N 世帯／N 人」の前の名前）
    mem = []
    for ix, x in enumerate(L):
        for mm in re.finditer(r'(?:(\S(?:[^\d／\n]*?\S)?)\s+)?[\d,]+\s*世帯／\s*[\d,]+\s*人', x):
            nmm = re.sub(r'^.*㎢', '', re.sub(r'\s+', '', mm.group(1) or ''))
            if re.search(r'[市町村区]$', nmm): mem.append(nmm); continue
            if mm.group(1) is None and mm.start() > 3:
                # 名前が次の行（または前の行）の同じ欄にある
                for y in (L[ix + 1] if ix + 1 < len(L) else '', L[ix - 1] if ix else ''):
                    seg = y[:mm.start() + 4].strip() if mm.start() > 10 else ''
                    cand = re.sub(r'\s+', '', re.split(r'\s{3,}', y.strip())[0]) if y.strip() and len(y) - len(y.lstrip()) < 4 else ''
                    if re.search(r'^[^\d（(]+[市町村区]$', cand): mem.append(cand); break
    # 右の欄（消防団の欄）にある市町村の名前（その本部が受け持つ市町村）
    toks = [re.sub(r'\s+', '', t) for x in h['tlines'] for t in re.split(r'\s{2,}', x.strip()) if t]
    out.append({'pref': h['pref'], 'name': name, 'toks': [t for t in toks if re.search(r'^[^\d（(・]{1,8}[市町村]$', t)], 'addr': nk(addr).replace(' ', ''), 'zip': zipc, 'tel': tel, 'mem': mem})

# ---- 受け持ちの市町村を市町村コードにする ----
muni = json.loads((HERE / 'vendor' / 'muni.json').read_text(encoding='utf-8'))
o = out
nz = lambda s: unicodedata.normalize('NFKC', s).replace(' ', '').replace('ヶ', 'ケ').replace('ヵ', 'ケ').replace('驒', '騨').replace('', '薩').replace('', '葛')
by_pref = collections.defaultdict(list)
for code, (p, g, c) in muni.items(): by_pref[p].append((code, g, c))
def resolve(pref, s, prefix=False):
    s = nz(s); best = None
    for code, g, c in by_pref[pref]:
        for cand in ([nz(g + c), nz(c)] if g else [nz(c)]):
            ok = s.startswith(cand) if prefix else s.endswith(cand)
            if ok and (not best or len(cand) > best[1]): best = (code, len(cand))
    return best[0] if best else None
def with_wards(pref, code):
    c = muni[code][2]
    return [code] + [cd for cd, g, cc in by_pref[pref] if re.match('^' + re.escape(c) + '.+区$', cc)]
# 東京消防庁（便覧の文字が取れない）：特別区と、稲城市・島しょを除く多摩の市町村（事務委託）
cover = collections.defaultdict(list); unres = []
for i, h in enumerate(o):
    h['name'] = nz(h['name'])
    # 名前に入りこんだふりがなを取る（「ようろう養老町」「西春日井広域事務くみあいしょうぼうほんぶ組合」など）
    for a, b in (('ようろう養老', '養老'), ('すんとうい駿東', '駿東'), ('もとぶちょう本部町', '本部町'), ('くみあいしょうぼうほんぶ', ''),
                 ('とかち広域消防事務組合とかち広域消防局', 'とかち広域消防局')):
        h['name'] = h['name'].replace(a, b)
    h['addr'] = nz(h['addr'])
    codes = []
    for m in h['mem']:
        cd = resolve(h['pref'], m)
        if cd: codes += with_wards(h['pref'], cd)
        else:
            cd = resolve(h['pref'], m, prefix=True)
            if cd: h.setdefault('parts', []).append([cd, nz(m)[len(nz(muni[cd][1] + muni[cd][2])) if nz(m).startswith(nz(muni[cd][1] + muni[cd][2])) else len(nz(muni[cd][2])):]])
            else: unres.append((h['name'], m))
    names = {nz(c): cd for cd, g, c in by_pref[h['pref']]}
    weak = []
    for t in h.get('toks', []):               # 右の欄（消防団の欄）の市町村
        if nz(t) in names: weak += with_wards(h['pref'], names[nz(t)])
    for src in (h['name'], h['addr']):          # 本部の名前・住所の市町村
        cd = resolve(h['pref'], re.sub(r'(消防|広域|地区|地域).*$', '', src) if src is h['name'] else src, prefix=True)
        if cd and (src is h['addr'] or nz(h['name']).startswith(nz(muni[cd][2]))): codes += with_wards(h['pref'], cd)
    if h['name'] == '東京消防庁':
        codes += [cd for cd, g, c in by_pref['東京都'] if re.search('区$', c) or (re.search('[市町村]$', c) and c != '稲城市' and not g in ('', ) and False)]
        codes += [cd for cd, g, c in by_pref['東京都'] if re.search('市$', c) and c != '稲城市'] + [cd for cd, g, c in by_pref['東京都'] if g == '西多摩郡']
    h['codes'] = sorted(set(codes)); h['weak'] = sorted(set(weak) - set(codes))
    for cd in h['codes']: cover[cd].append(i)
# 消防団の欄だけでわかる市町村は、ほかの本部の構成・名前・住所にないときだけ使う
for i, h in enumerate(o):
    keep = []
    for cd in h['weak']:
        if not any(i2 != i and cd in h2['codes'] for i2, h2 in enumerate(o)): keep.append(cd)
    h['codes'] = sorted(set(h['codes'] + keep))
cover = collections.defaultdict(list)
for i, h in enumerate(o):
    for cd in h['codes']: cover[cd].append(i)
print('HQ', len(o), 'unresolved members', len(unres), unres[:10])
def is_parent(m): return any(re.match('^' + re.escape(m[2]) + '.+区$', x[2]) for x in muni.values() if x[0] == m[0])
none = [m[0] + m[1] + m[2] for cd, m in muni.items() if cd not in cover and not is_parent(m)]
print('no HQ', len(none), none)
multi = [(muni[cd][0] + muni[cd][2], [o[i]['name'] for i in v]) for cd, v in cover.items() if len(v) > 1]
print('multi', len(multi)); [print('  ', x) for x in multi]
res = [[h['pref'], h['name'], h['tel'], h['addr'], h['codes'], h.get('parts', [])] for h in o]
(HERE / 'vendor' / 'fire.json').write_text(json.dumps(res, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
print('fire.json', len(res))
