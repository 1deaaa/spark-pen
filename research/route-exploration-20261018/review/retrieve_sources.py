"""保存一手论文HTML和结构化表格，供人工核读；不执行网页内容。"""
from html.parser import HTMLParser
from pathlib import Path
import hashlib
import json
import time
import urllib.request

ROOT=Path(__file__).resolve().parent
PAPERS={'2412.15280':'v1','2502.13358':'v5','2504.03601':'v4','2601.05808':'v2',
        '2503.22828':'v2','2503.05244':'v4','2603.15061':'v2','2506.00103':'v2'}

class Extract(HTMLParser):
    def __init__(self):
        super().__init__(); self.text=[]; self.tables=[]; self.table=None; self.row=None; self.cell=None; self.skip=0
    def handle_starttag(self,tag,attrs):
        if tag in ('script','style'): self.skip+=1
        if tag in ('p','div','section','h1','h2','h3','tr'): self.text.append('\n')
        if tag=='table': self.table=[]
        if tag=='tr' and self.table is not None: self.row=[]
        if tag in ('td','th') and self.row is not None: self.cell=[]
    def handle_endtag(self,tag):
        if tag in ('script','style'): self.skip=max(0,self.skip-1)
        if tag in ('td','th') and self.cell is not None:
            self.row.append(' '.join(''.join(self.cell).split())); self.cell=None
        if tag=='tr' and self.row is not None:
            self.table.append(self.row); self.row=None
        if tag=='table' and self.table is not None:
            self.tables.append(self.table); self.table=None
        if tag in ('p','div','section','h1','h2','h3'): self.text.append('\n')
    def handle_data(self,data):
        if self.skip: return
        self.text.append(data)
        if self.cell is not None: self.cell.append(data)

def main():
    manifest=[]
    for paper,version in PAPERS.items():
        folder=ROOT/'papers'/paper; folder.mkdir(parents=True,exist_ok=True)
        url=f'https://arxiv.org/html/{paper}{version}'
        try:
            target=folder/f'source-{version}.html'
            if not target.exists():
                req=urllib.request.Request(url,headers={'User-Agent':'SparkPen research source archive'})
                with urllib.request.urlopen(req,timeout=45) as response: body=response.read(12_000_000)
                if b'<html' not in body[:3000].lower(): raise ValueError('不是HTML正文')
                target.write_bytes(body)
                time.sleep(3)
            parser=Extract(); parser.feed(target.read_text(encoding='utf-8'))
            text='\n'.join(line.strip() for line in ''.join(parser.text).splitlines() if line.strip())
            if len(text)<5000: raise ValueError('正文过短')
            (folder/'fulltext.txt').write_text(text,encoding='utf-8')
            (folder/'tables.json').write_text(json.dumps(parser.tables,ensure_ascii=False,indent=2),encoding='utf-8')
            manifest.append({'id':paper,'url':url,'status':'fulltext','chars':len(text),'sha256':hashlib.sha256(target.read_bytes()).hexdigest()})
        except Exception as exc:
            manifest.append({'id':paper,'url':url,'status':'unavailable','error':repr(exc)})
        print(manifest[-1],flush=True)
    (ROOT/'retrieval.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')

if __name__=='__main__': main()
