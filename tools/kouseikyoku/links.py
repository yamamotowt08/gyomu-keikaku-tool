import sys, re, html
from html.parser import HTMLParser
class P(HTMLParser):
    def __init__(s):
        super().__init__(); s.links=[]; s.cur=None; s.text=''
    def handle_starttag(s,t,a):
        if t=='a':
            s.cur=dict(a).get('href'); s.text=''
    def handle_data(s,d):
        if s.cur is not None: s.text+=d
    def handle_endtag(s,t):
        if t=='a' and s.cur is not None:
            s.links.append((s.cur, re.sub(r'\s+',' ',s.text).strip())); s.cur=None
p=P(); p.feed(open(sys.argv[1],encoding='utf-8',errors='replace').read())
pat = sys.argv[2] if len(sys.argv)>2 else ''
for h,t in p.links:
    if re.search(pat, (h or '')+' '+t): print(h,'|',t)
