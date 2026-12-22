import pickle,collections,csv,re
allrecs,fileinfo,diag,stats=pickle.load(open('parsed.pkl','rb'))
PREFS='北海道 青森県 岩手県 宮城県 秋田県 山形県 福島県 茨城県 栃木県 群馬県 埼玉県 千葉県 東京都 神奈川県 新潟県 富山県 石川県 福井県 山梨県 長野県 岐阜県 静岡県 愛知県 三重県 滋賀県 京都府 大阪府 兵庫県 奈良県 和歌山県 鳥取県 島根県 岡山県 広島県 山口県 徳島県 香川県 愛媛県 高知県 福岡県 佐賀県 長崎県 熊本県 大分県 宮崎県 鹿児島県 沖縄県'.split()
BUREAU={'hokkaido':'北海道厚生局','tohoku':'東北厚生局','kantoshinetsu':'関東信越厚生局','tokaihokuriku':'東海北陸厚生局','kinki':'近畿厚生局','chugokushikoku':'中国四国厚生局','shikoku':'四国厚生支局','kyushu':'九州厚生局'}
H={'病院','総合病院','特定機能','地域支援'}
kept=[]; excl=collections.Counter()
for c in allrecs:
    name=c['name2']; flags=set(c['c9'])
    hosp = c['beds']>=20 or ('病院' in name and c['beds']==0 and '診療所' not in flags) or (bool(flags&H) and '病院' in name)
    if not hosp: continue
    if c['status']!='現存': excl[c['status']]+=1; continue
    kept.append(c)
seen=collections.Counter((c['pref'],c['code']) for c in kept)
print('dup codes',[k for k,v in seen.items() if v>1][:5])
PUA={'\ue0a1':'葛','\ue18d':'榊','\ue38b':'\U00020BB7','\ue1b1':'芦','\ue3cd':'祇','\ue382':'廣','\ue0a9':'巽'}
fix=lambda t:''.join(PUA.get(ch,ch) for ch in t)
for c in kept: c['name2']=fix(c['name2']); c['address']=fix(c['address'])
kept.sort(key=lambda c:(PREFS.index(c['pref']),int(c['no'])))
with open('hospitals.csv','w',newline='',encoding='utf-8') as f:
    w=csv.writer(f); w.writerow(['pref','name','zip','address','tel','beds'])
    for c in kept: w.writerow([c['pref'],c['name2'],c['zip'],c['address'],c['tel2'],c['beds']])
cnt=collections.Counter(c['pref'] for c in kept)
with open('sources.csv','w',newline='',encoding='utf-8') as f:
    w=csv.writer(f); w.writerow(['pref','bureau','file_url','data_date','rows_kept'])
    for p in PREFS:
        fi=fileinfo[p]; url=fi['url']
        w.writerow([p,BUREAU[fi['bureau']],url,fi['date'],cnt[p]])
print('total',len(kept),'excluded status',dict(excl))
print(' '.join(f'{p}:{cnt[p]}' for p in PREFS))
et=sum(1 for c in kept if not c['tel2']); print('empty tel',et,f'{et/len(kept):.2%}')
ez=sum(1 for c in kept if not c['zip']); print('empty zip',ez)
pua=[c for c in kept if re.search(r'[-]',c['name2']+c['address'])]; print('PUA chars in name/address',len(pua),[c['name2'] for c in pua[:5]])
lowb=[c for c in kept if c['beds']<20]; print('kept with beds<20',[(c['pref'],c['name2'],c['beds']) for c in lowb])
