import openpyxl,glob,re,csv,collections,os,unicodedata
B='https://kouseikyoku.mhlw.go.jp'
PREFS='北海道 青森県 岩手県 宮城県 秋田県 山形県 福島県 茨城県 栃木県 群馬県 埼玉県 千葉県 東京都 神奈川県 新潟県 富山県 石川県 福井県 山梨県 長野県 岐阜県 静岡県 愛知県 三重県 滋賀県 京都府 大阪府 兵庫県 奈良県 和歌山県 鳥取県 島根県 岡山県 広島県 山口県 徳島県 香川県 愛媛県 高知県 福岡県 佐賀県 長崎県 熊本県 大分県 宮崎県 鹿児島県 沖縄県'.split()
ROMA={'fukui':'福井県','hyogo':'兵庫県','kyoto':'京都府','nara':'奈良県','osaka':'大阪府','shiga':'滋賀県','wakayama':'和歌山県',
 'fukuoka':'福岡県','saga':'佐賀県','nagasaki':'長崎県','kumamoto':'熊本県','ooita':'大分県','miyazaki':'宮崎県','kagoshima':'鹿児島県','okinawa':'沖縄県'}
BUREAU={'hokkaido':'北海道厚生局','tohoku':'東北厚生局','kantoshinetsu':'関東信越厚生局','tokaihokuriku':'東海北陸厚生局','kinki':'近畿厚生局','chugokushikoku':'中国四国厚生局','shikoku':'四国厚生支局','kyushu':'九州厚生局'}
def short2pref(name):
    for p in PREFS:
        if p.rstrip('都府県')==name or p==name: return p
    return None
def file_pref(fn, sheet):
    base=os.path.basename(fn)
    if base.startswith('tohoku__'): return sheet
    if base.startswith('hokkaido__'): return '北海道'
    for k,v in ROMA.items():
        if re.search(r'[_]'+k+r'[_.]',base): return v
    for p in PREFS:
        sp=p if p=='北海道' else p[:-1]
        if sp in base.split('__')[-1]: return p
    return None
def srcurl(fn):
    parts=os.path.basename(fn).split('__')
    bureau=parts[0]
    if len(parts)==3: return bureau, f'{B}/{bureau}/{parts[1]}.zip', parts[2]
    return bureau, f'{B}/{bureau}/{parts[1]}', ''
def s(v): return '' if v is None else str(v).strip()
def ws_(t): return re.sub(r'[\s　]+',' ',t).strip()
BEDLAB=r'(?:一般|療養|精神|結核|感染|介護|その他|特定|感Ⅰ|感Ⅱ|感染症)(?:[（(][^）)]*[）)])?'
BEDRE=re.compile(r'^(%s)?\s*([0-9,]*)$'%BEDLAB)
HOSPFLAG={'病院','総合病院','特定機能','地域支援','療養病床'}
def wareki(t):
    m=re.search(r'(令和|平成)\s*(\d+|元)年\s*(\d+)月\s*(\d+)日現在',t)
    if not m: return ''
    y=1 if m.group(2)=='元' else int(m.group(2))
    y+= 2018 if m.group(1)=='令和' else 1988
    return f'{y:04d}-{int(m.group(3)):02d}-{int(m.group(4)):02d}'
files=[f for f in sorted(glob.glob('x/*.xlsx')) if not re.search(r'shika|yakkyoku|歯科併設|heisetu|heisetsu|医科併設',f)]
allrecs=[]; fileinfo={}
for f in files:
    wb=openpyxl.load_workbook(f,read_only=True,data_only=True)
    for sn in wb.sheetnames:
        pref=file_pref(f,sn)
        bureau,url,member=srcurl(f)
        date=''; hdrpref=set()
        cur=None
        def close():
            if cur: allrecs.append(cur)
        for r in wb[sn].iter_rows(values_only=True):
            r=[s(v) for v in r]+['']*12
            if re.fullmatch(r'\d+',r[0]) and r[2]:
                close()
                cur=dict(pref=pref,bureau=bureau,url=url,member=member,sheet=sn,no=r[0],code=r[1],name=r[2],addr=r[3],tel=r[4],c8=[r[8]] if r[8] else [],c9=[r[9]] if r[9] else [])
                continue
            if r[0] or r[1].startswith('令和'):
                t=' '.join(x for x in r if x)
                if not date: date=wareki(t)
                m=re.search(r'\[([^\]]+[都道府県])\]',t)
                if m: hdrpref.add(m.group(1))
                continue
            if cur is None: continue
            if r[8]: cur['c8'].append(r[8])
            if r[9]: cur['c9'].append(r[9])
        close()
        fileinfo[(pref)]=dict(bureau=bureau,url=url,member=member,sheet=sn,date=date,hdrpref=hdrpref)
out=[]; stats=collections.Counter(); kept_by=collections.Counter(); diag=[]
for c in allrecs:
    # beds
    beds=0; nbedlines=0; bedlabels=0
    for line in c['c8']:
        t=unicodedata.normalize('NFKC',ws_(line)).replace(' ','') if False else ws_(line)
        t2=re.sub(r'[０-９]',lambda m:chr(ord(m.group())-0xFEE0),t)
        m=BEDRE.match(t2.replace(' ',' '))
        if not m or (not m.group(1) and not m.group(2)): break
        nbedlines+=1
        if m.group(1): bedlabels+=1
        if m.group(2): beds+=int(m.group(2).replace(',',''))
    c['beds']=beds; c['bedreadable']= beds>0
    flags=set(c['c9'])
    c['hospflag']=bool(flags & HOSPFLAG); c['clinicflag']='診療所' in flags
    c['status']='休止' if '休止' in flags else ('辞退' if '辞退' in flags else ('現存' if '現存' in flags else ''))
    name=ws_(c['name'])
    if beds>=20: keep=True; why='beds'
    elif beds==0 and ('病院' in name or c['hospflag']) and not c['clinicflag']: keep=True; why='name/flag'
    else: keep=False; why=''
    c['keep']=keep; c['why']=why
    if c['hospflag'] and not keep: diag.append(('hospflag_not_kept',c))
    if keep and c['clinicflag']: diag.append(('kept_but_clinicflag',c))
    if not keep and '病院' in name and beds>0: diag.append(('byoin_name_lowbeds',c))
    if keep: kept_by[why]+=1
    # address
    a=ws_(c['addr']); z=''
    m=re.match(r'^〒?\s*([0-9０-９]{3})\s*[－\-‐−ー―]\s*([0-9０-９]{4})\s*(.*)$',a)
    if m:
        z=unicodedata.normalize('NFKC',m.group(1)+'-'+m.group(2)); a=m.group(3).strip()
    elif a.startswith('〒'): stats['zip_unparsed']+=1
    if a and not a.startswith(c['pref']): a=c['pref']+a
    c['zip']=z; c['address']=a
    tel=ws_(c['tel'])
    if tel and not re.fullmatch(r'[0-9０-９\-－()（） ]+',tel): stats['tel_weird']+=1; diag.append(('tel_weird',c)); tel=''
    c['tel2']=tel; c['name2']=name
import pickle; pickle.dump((allrecs,fileinfo,diag,stats),open('parsed.pkl','wb'))
print('records',len(allrecs),'kept',sum(c['keep'] for c in allrecs),dict(kept_by),dict(stats))
print('diag',collections.Counter(d[0] for d in diag))
for k,v in sorted(fileinfo.items(), key=lambda kv: PREFS.index(kv[0]) if kv[0] in PREFS else 99): print(k,v['date'],v['hdrpref'],v['member'][:30])
print('missing prefs',[p for p in PREFS if p not in fileinfo])
