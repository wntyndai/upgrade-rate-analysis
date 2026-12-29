"""Build the dual-period dashboard from period-level extracts. No network calls."""
import argparse, base64, csv, gzip, json
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import build_dashboard_model as b
from render_dashboard import script_json


def windows(cutoff):
    end = cutoff - timedelta(days=(cutoff.weekday()+1)%7)
    weeks, months = [], []
    for i in range(12,-1,-1):
        sun = end - timedelta(weeks=i)
        weeks.append((f'W{sun.isocalendar().week}',sun-timedelta(days=6),sun))
        year, month = divmod(cutoff.year*12+cutoff.month-1-i,12)
        first = date(year,month+1,1)
        last = (first+timedelta(days=32)).replace(day=1)-timedelta(days=1)
        months.append((first.strftime('%Y-%m'),first,min(last,cutoff)))
    return weeks,months


def combine(root,tmp,keys,name):
    dest = tmp/(name+'.csv')
    with dest.open('w',encoding='utf-8-sig',newline='') as f:
        writer = csv.writer(f)
        for i,key in enumerate(keys):
            with (root/key/dest.name).open(encoding='utf-8-sig',newline='') as h:
                rows=csv.reader(h);head=next(rows)
                if not i:
                    header=head;writer.writerow(head)
                if header!=head:raise ValueError(f'{key}: inconsistent {name} header')
                for row in rows:
                    if row[0]!=key:raise ValueError(f'{key}: unexpected label {row[0]}')
                    writer.writerow(row)
    return dest


def add_leaders(keys,path,values,items):
    grains=defaultdict(lambda:defaultdict(lambda:[[0,0],[0,0]]))
    for rec in b.read_item_csv(path,('original_combo',),('visits','up_visits')):
        j=int(rec['week']==keys[-1])
        for scope in b.scope_keys(rec['area'],rec['cohort'],rec['first'],rec['full']):
            x=grains[scope][rec['label']][j];x[0]+=rec['visits'];x[1]+=rec['up_visits']
    for scope,combos in grains.items():
        if scope not in items or scope not in values:continue
        data=values[scope][-2:]
        if items[scope]['n']!=[x[1][0] for x in data] or items[scope]['u']!=[x[1][1] for x in data]:
            raise ValueError(f'{keys[-1]}: original reconciliation failed for {scope}')
        (N,U,*_),(M,V,*_)=map(b.total,data);scores=[]
        if min(N,M)>0:
            for name,((n,u),(q,v)) in combos.items():
                if not (n or q):continue
                w0,w1=n/N,q/M;r0=100*u/n if n else 100*v/q;r1=100*v/q if q else r0
                mix=(w1-w0)*(r0+r1-100*U/N-100*V/M)/2
                own=(w0+w1)/2*(r1-r0)
                scores.append([name,round(mix+own,10),own,mix,n,q])
        scores.sort(key=lambda a:(a[1],a[0]))
        items[scope]['scopeLeaders']=[scores[-1] if scores and scores[-1][1]>=.005 else None,scores[0] if scores and scores[0][1]<=-.005 else None]


def build(root,cutoff,cfg,dp,tmp):
    pack={};labels={};default=None
    for monthly,spans in enumerate(windows(cutoff)):
        ids=[x[0] for x in spans]
        seen,raw=b.build_from_weekly(combine(root,tmp,ids,'base'),0)
        if set(seen)!=set(ids):raise ValueError('Missing period: '+str(set(ids)-set(seen)))
        order=[seen.index(x) for x in ids]
        for i,(k,start,end) in enumerate(spans[1:],1):
            sl=slice(max(i-11,0),i+1);keys=ids[sl];prev=keys[-2]
            values={key:[series[j] for j in order[sl]] for key,series in raw.items() if any(b.total(series[j])[0] for j in order[sl])}
            tree=b.build_tree(values,keys,cfg['regions'],cfg['cohorts'],cfg['children']);b.ensure_tree_keys(values,tree,keys)
            paths=[combine(root,tmp,keys[-2:],n) for n in ('origin','destination','routes')]
            items=b.build_items(keys,*paths,values=values)
            if '*|*|*' not in items:raise ValueError(f'{k}: missing national items')
            add_leaders(keys,paths[0],values,items)
            note=f'{k} 对比 {prev}'
            if monthly:
                partial=(end+timedelta(days=1)).day!=1
                labels[k]=k+(f'（截至 {end:%m/%d}）' if partial else '')
                if partial:
                    _,a,z=spans[i-1];note=f'本期 {start:%m/%d}–{end:%m/%d}（未满月） · 对比 {a:%m/%d}–{z:%m/%d} 整月；人次与收入均为实际累计，未按天数折算。'
                for node in tree.values():node['history']=node['history'].replace('周','月')
            else:labels[k]=f'{k}（{start:%m/%d}–{end:%m/%d}）'
            notes=[note,'净贡献＝结构＋自身。两期简单平均，不按核销人次或天数加权。某组仅一期有核销时，另一期占比为零、升单率按有核销期补齐。',f'分区 dp={dp}，按实际核销日期统计；全国升单率分母为全部核销人次。','基线使用已展示的前序周期，最多 8 期。',*cfg.get('sourceNotes',[])]
            meta={**cfg,'beforeLabel':prev,'afterLabel':k,'title':'全国升单率播报','pageTitle':'全国升单率播报','subtitle':note,'weekly':not monthly,'period':'月' if monthly else '周','sourceNotes':notes}
            model=dict(meta=meta,months=keys,values=values,tree=tree,items=items)
            if not monthly and i==12:default=model
            else:pack[k]=base64.b64encode(gzip.compress(script_json(model).encode(),compresslevel=3,mtime=0)).decode()
    return dict(default,periodLabels=labels,periodPack=pack)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for arg,kind in [('data',Path),('as-of',date.fromisoformat),('dp',date.fromisoformat),('out',Path)]:parser.add_argument('--'+arg,type=kind,required=True)
    parser.add_argument('--config',type=Path,default=Path(__file__).resolve().parents[1]/'assets/period-config.json')
    args=parser.parse_args()
    if args.dp<args.as_of:parser.error('dp must cover as-of')
    manifest=args.data/'manifest.json'
    if manifest.exists() and json.loads(manifest.read_text(encoding='utf8'))!={'dp':str(args.dp),'as_of':str(args.as_of)}:parser.error('partition manifest mismatch')
    with TemporaryDirectory() as folder:
        result=build(args.data,args.as_of,json.loads(args.config.read_text(encoding='utf8')),args.dp,Path(folder))
    args.out.parent.mkdir(exist_ok=True,parents=True);args.out.write_text(script_json(result),encoding='utf8')
    print('Built 24 periods:',args.out)
