"""病院の一覧 vendor/hosp.json を作る。

    python3 tools/make_hosp.py 01-1_hospital_facility_info_YYYYMMDD.csv hospitals.csv

- 1 つめ：厚生労働省「医療情報ネットのオープンデータ」病院（施設票）（CC BY）… 名称・所在地・緯度経度・病床数・市町村コード
- 2 つめ：地方厚生局「コード内容別医療機関一覧表」（保険医療機関の指定一覧）から病院だけを集めたもの
  （列：pref,name,zip,address,tel,beds）… 電話番号
同じ県で、名前（法人名などを除く）と住所が合うものの電話番号を使う。
hosp.json：[[県, 名称, 住所（県を除く）, 電話, 緯度, 経度, 一般病床, 市町村コード], ...]（一般病床のない病院は入れない）
"""
import csv, io, json, re, sys, unicodedata, pathlib, collections

HERE = pathlib.Path(__file__).resolve().parent.parent
PREFS = '北海道 青森県 岩手県 宮城県 秋田県 山形県 福島県 茨城県 栃木県 群馬県 埼玉県 千葉県 東京都 神奈川県 新潟県 富山県 石川県 福井県 山梨県 長野県 岐阜県 静岡県 愛知県 三重県 滋賀県 京都府 大阪府 兵庫県 奈良県 和歌山県 鳥取県 島根県 岡山県 広島県 山口県 徳島県 香川県 愛媛県 高知県 福岡県 佐賀県 長崎県 熊本県 大分県 宮崎県 鹿児島県 沖縄県'.split()
nk = lambda s: unicodedata.normalize('NFKC', s or '').strip()
KAN = {c: str(i + 1) for i, c in enumerate('一二三四五六七八九')}


def kan2num(s):
    # 「十六丁目」「二十一」→ 数字（住所のくらべ用）
    def f(m):
        t = m.group(0)
        if '十' in t:
            a, _, b = t.partition('十')
            return str((int(KAN.get(a, '1')) if a else 1) * 10 + (int(KAN[b]) if b else 0))
        return ''.join(KAN.get(c, c) for c in t)
    return re.sub(r'[一二三四五六七八九十]+(?=丁目|番|号|条|線|$)', f, s)


def name_key(s):
    return re.sub(r'\s+', '', nk(s)).replace('ヶ', 'ケ').replace('ヵ', 'ケ')


def addr_key(s):
    s = re.sub(r'\s+', '', nk(s))
    for p in PREFS:
        if s.startswith(p): s = s[len(p):]; break
    s = kan2num(re.sub(r'[ー－−‐―]', '-', s)).replace('ヶ', 'ケ')
    s = re.sub(r'(大字|字)', '', s)
    s = re.sub(r'(番地の?|番|丁目|号|の(?=\d))', '-', s)
    return re.sub(r'-+', '-', s).strip('-')


def short_name(s):
    # 業務計画書に入れる名前：法人の種類と法人名を除く（「社会福祉法人恩賜財団岩手県済生会岩泉病院」→「岩手県済生会岩泉病院」）
    s = nk(s)
    s = re.sub(r'^((社会福祉法人|恩賜財団|独立行政法人|地方独立行政法人|医療法人(社団|財団)?|社会医療法人(社団|財団)?|(一般|公益)(社団|財団)法人|'
               r'学校法人|国立大学法人|公立大学法人|特定医療法人|宗教法人|医療生活協同組合)\s*)+', '', s)
    parts = s.split()
    if len(parts) > 1 and re.search(r'(会|団)$', parts[0]) and not re.search(r'病院|センター', parts[0]): parts = parts[1:]
    return ''.join(parts)


def read_csv(path):
    b = open(path, 'rb').read()
    for enc in ('utf-8-sig', 'cp932'):
        try: return list(csv.DictReader(io.StringIO(b.decode(enc))))
        except UnicodeDecodeError: pass


mh = read_csv(sys.argv[1])
ks = [r for r in read_csv(sys.argv[2]) if r.get('tel')]
by_pref = collections.defaultdict(list)
for r in ks:
    r['nk'], r['ak'] = name_key(r['name']), addr_key(r['address'])
    by_pref[r['pref']].append(r)


def common(a, b):
    n = 0
    while n < min(len(a), len(b)) and a[n] == b[n]: n += 1
    return n


def find_tel(pref, name, addr):
    nk_, ak = name_key(name), addr_key(addr)
    rows = by_pref[pref]
    # 1) 名前が同じ　2) 名前の後ろが同じ（法人名の付け方のちがい）　どちらも、2 つ以上あれば住所の近いもの
    for test in (lambda r: r['nk'] == nk_, lambda r: min(len(r['nk']), len(nk_)) >= 4 and (r['nk'].endswith(nk_) or nk_.endswith(r['nk']))):
        c = [r for r in rows if test(r)]
        if c: return max(c, key=lambda r: common(r['ak'], ak))
    # 3) 住所が同じ（番地まで）
    c = [r for r in rows if r['ak'] == ak or (common(r['ak'], ak) >= max(8, min(len(r['ak']), len(ak)) - 1) and re.search(r'\d', ak))]
    return c[0] if len(c) == 1 else None


out, hit = [], 0
for r in mh:
    beds = int(r['一般病床'] or 0)
    if beds <= 0: continue
    pc, mc = r['都道府県コード'], r['市区町村コード']
    pref = PREFS[int(pc) - 1]
    addr = nk(r['所在地'])
    if addr.startswith(pref): addr = addr[len(pref):]
    k = find_tel(pref, r['正式名称'], r['所在地'])
    t = k['tel'] if k else ''
    m = re.match(r'^\(?(0\d{1,4})\)?[-\s]?\(?(\d{1,4})\)?[-\s]?(\d{3,4})$', nk(t))   # 「054(278)3939」→「054-278-3939」
    if m: t = '-'.join(m.groups())
    hit += bool(t)
    lat, lon = r['所在地座標（緯度）'], r['所在地座標（経度）']
    if not lat or not lon: continue
    out.append([pref, short_name(r['正式名称']), addr, t, round(float(lat), 5), round(float(lon), 5), beds, str(int(pc) * 1000 + int(mc))])
(HERE / 'vendor' / 'hosp.json').write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
print(f'{len(out)} hospitals, tel {hit} ({hit * 100 // max(1, len(out))}%)')
