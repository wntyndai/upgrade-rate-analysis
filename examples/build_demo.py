# -*- coding: utf-8 -*-
"""Rebuild the W50 demonstration without credentials, network or input files."""
from pathlib import Path
import base64,csv,gzip,json,math,random,sys
from collections import Counter
from datetime import date,timedelta
from tempfile import TemporaryDirectory
sys.dont_write_bytecode=True
here=Path(__file__).resolve().parent
skill=here.parent/'upgrade-rate-analysis'
sys.path.insert(0,str(skill/'scripts'))
from build_periods import build,windows
from render_dashboard import render,script_json
cutoff=date(2026,12,13)
cfg=json.loads((skill/'assets/period-config.json').read_text('utf8'))
cfg['sourceNotes']=['演示数据由固定随机种子生成，所有数值、渠道、分区与品项均为虚构。']
dims='week area cohort channel1 channel2 '
headers={'base':'bucket visits up_visits income up_income','origin':'original_combo visits up_visits','destination':'destination_item hit_visits','routes':'original_combo destination_item hit_visits'}
spans=sum(windows(cutoff),[])
tables={k:{t:Counter() for t in headers} for k,_,_ in spans}
rng=random.Random(379)
channels=[(c,d) for c,children in cfg['children'].items() for d in (children or [''])]
def simulate():
    day=min(a for _,a,_ in spans)
    while day<=cutoff:
        ix=(day-cutoff).days
        periods=[tables[k] for k,a,b in spans if a<=day<=b]
        for a,area in enumerate(cfg['regions']):
            for g,group in enumerate(cfg['cohorts']):
                for c,(parent,ch) in enumerate(channels):
                    scope=(area,group,parent,ch)
                    count=rng.randint(6,16)+(day.weekday()>4)*4+(c<2)*6
                    for _ in range(count):
                        i=rng.randrange(12)
                        origin='基础项目'+chr(65+i) if i<9 else '组合方案'+str(i-8)
                        has=rng.random()>.10-.02*g
                        rate=.19+.09*g+.014*a+.012*i+.035*math.sin(ix/13+c)+(.13 if ix>=-6 and c<3 else 0)
                        if ix>=-6 and i in (1,4,6,8):
                            rate-=.155
                        up=int(not has or rng.random()<rate)
                        dest='附加项目'+chr(65+(i+rng.randrange(5))%11)
                        extra=up*(160+40*((i+c)%8))
                        cost=extra+has*(280+50*i)
                        for tab in periods:
                            key=scope+('有原单' if has else '无原单',)
                            row=tab['base'].setdefault(key,[0]*4)
                            row[0]+=1;row[1]+=up;row[2]+=cost;row[3]+=extra
                            if has:
                                r=tab['origin'].setdefault(scope+(origin,),[0,0])
                                r[0]+=1;r[1]+=up
                                if up:
                                    tab['destination'][scope+(dest,)]+=1
                                    tab['routes'][scope+(origin,dest)]+=1
        day+=timedelta(days=1)
def label(model):
    m=model['meta']
    m['title']=m['pageTitle']='全国升单率播报 · 模拟数据'
    m['sourceNotes'][2]='按模拟核销日期汇总，全部核销人次为全国升单率分母。'
if __name__=='__main__':
    simulate()
    with TemporaryDirectory(dir=here) as tmp:
        root=Path(tmp)
        for k,tab in tables.items():
            (root/k).mkdir()
            for t,rows in tab.items():
                with (root/k/(t+'.csv')).open('w',encoding='utf8',newline='') as f:
                    w=csv.writer(f);w.writerow((dims+headers[t]).split())
                    for key,z in sorted(rows.items()):
                        w.writerow([k,*key,*(z if isinstance(z,list) else [z])])
        model=build(root,cutoff,cfg,cutoff,root)
    label(model)
    for k,data in model['periodPack'].items():
        m=json.loads(gzip.decompress(base64.b64decode(data)))
        label(m)
        model['periodPack'][k]=base64.b64encode(gzip.compress(script_json(m).encode(),compresslevel=3,mtime=0)).decode()
    output=here/'W50-demo.html'
    output.write_text(render(model,skill/'assets/dashboard-template.html'),encoding='utf8')
    print(output,output.stat().st_size)
