"""Read-only ODPS extraction. Use --check-only to inspect the requested windows offline."""
import argparse,csv,json,sys,tempfile,shutil
from pathlib import Path
from datetime import date,timedelta
from build_periods import windows
MAIN="demo_dw.visit_lines"

def sql(key,START,END,DP):
    ORIG_ORDER = (
        "line_type = '原单' OR "
        "(exchange_type IN ('高价换购升单','低价换购升单','平价换购升单') "
        "AND line_type = '升单')"
    )
    
    SQL = f"""
    SELECT  week, area, cohort, channel1, channel2, bucket,
            COUNT(DISTINCT visit_id)                       AS visits,
            SUM(up_flag)                                        AS up_visits,
            SUM(income)                                         AS income,
            SUM(up_income)                                      AS up_income
    FROM (
        SELECT  '{key}'                      AS week,
                visit_id,
                MAX(REPLACE(NVL(area_name, '未知'), '大区', ''))    AS area,
                MAX(CASE WHEN is_new = 1 THEN '新客' ELSE '老客' END) AS cohort,
                MAX(NVL(channel_l1, '未知'))               AS channel1,
                MAX(CASE WHEN channel_l2 = '来源D' THEN '渠道D'
                         ELSE NVL(channel_l2, '未知') END) AS channel2,
                CASE WHEN COUNT(DISTINCT IF({ORIG_ORDER}, order_id, NULL)) > 0
                     THEN '有原单' ELSE '无原单' END             AS bucket,
                MAX(IF(is_up = 1, 1, 0))                        AS up_flag,
                SUM(line_revenue)                                  AS income,
                SUM(up_income)                                   AS up_income
        FROM    {MAIN}
        WHERE   dp = '{DP}' AND is_valid = 1
          AND   executed_date BETWEEN '{START}' AND '{END}'
        GROUP BY visit_id
    ) t
    GROUP BY week, area, cohort, channel1, channel2, bucket
    ORDER BY week, area, cohort, channel1, channel2, bucket
    LIMIT 100000
    """
    
    BASE_COLS = ["week", "area", "cohort", "channel1", "channel2", "bucket",
            "visits", "up_visits", "income", "up_income"]
    
    # 分区自检：显式确认所用具体分区存在且业务日期覆盖到本期最后一天
    PARTITION_SQL = f"""
    SELECT  dp, COUNT(*) AS rows_cnt, MAX(executed_date) AS max_d
    FROM    {MAIN}
    WHERE   dp = '{DP}'
    GROUP BY dp
    LIMIT 10
    """
    
    # 独立口径对账：不按维度切分，直接按周算全国总计，与切片加总逐周核对
    RECONCILE_SQL = f"""
    SELECT  '{key}'                          AS week,
            COUNT(DISTINCT visit_id)                      AS visits,
            COUNT(DISTINCT IF(is_up = 1, visit_id, NULL)) AS up_visits,
            SUM(line_revenue)                                     AS income,
            SUM(up_income)                                      AS up_income
    FROM    {MAIN}
    WHERE   dp = '{DP}' AND is_valid = 1
      AND   executed_date BETWEEN '{START}' AND '{END}'
    
    ORDER BY week
    LIMIT 100
    """
    
    
    WHERE = f"dp = '{DP}' AND is_valid = 1 AND executed_date BETWEEN '{START}' AND '{END}'"
    
    CTE = f"""
    WITH p AS (
        SELECT  executed_date AS wk, visit_id,
                MAX(REPLACE(NVL(area_name, '未知'), '大区', ''))  AS area,
                MAX(CASE WHEN is_new = 1 THEN '新客' ELSE '老客' END) AS cohort,
                MAX(NVL(channel_l1, '未知'))               AS channel1,
                MAX(CASE WHEN channel_l2 = '来源D' THEN '渠道D'
                         ELSE NVL(channel_l2, '未知') END) AS channel2,
                MAX(IF(is_up = 1, 1, 0))                        AS up_flag,
                COUNT(DISTINCT IF({ORIG_ORDER}, order_id, NULL)) AS orig_orders
        FROM    {MAIN}
        WHERE   {WHERE} __BATCH__
        GROUP BY executed_date, visit_id
    ),
    combo AS (
        SELECT  executed_date AS wk, visit_id,
                CONCAT_WS(',', SORT_ARRAY(COLLECT_SET(item_name))) AS original_combo
        FROM    {MAIN}
        WHERE   {WHERE} __BATCH__ AND ({ORIG_ORDER})
        GROUP BY executed_date, visit_id
    ),
    dest AS (
        SELECT  executed_date AS wk, visit_id,
                NVL(item_name, '未知') AS destination_item
        FROM    {MAIN}
        WHERE   {WHERE} __BATCH__ AND line_type = '升单'
        GROUP BY executed_date, visit_id, NVL(item_name, '未知')
    ),
    base AS (
        SELECT  '{key}' AS week, p.wk AS wk, p.visit_id,
                p.area, p.cohort, p.channel1, p.channel2, p.up_flag,
                combo.original_combo
        FROM    p
        JOIN    combo ON p.wk = combo.wk AND p.visit_id = combo.visit_id
        WHERE   p.orig_orders > 0
    )
    """
    
    TAILS = {
        "origin": """
    SELECT  week, area, cohort, channel1, channel2, original_combo,
            COUNT(DISTINCT visit_id) AS visits,
            SUM(up_flag)                  AS up_visits
    FROM    base
    GROUP BY week, area, cohort, channel1, channel2, original_combo
    ORDER BY week, area, cohort, channel1, channel2, original_combo
    LIMIT 100000
    """,
        "destination": """
    SELECT  b.week, b.area, b.cohort, b.channel1, b.channel2,
            d.destination_item,
            COUNT(DISTINCT b.visit_id) AS hit_visits
    FROM    base b
    JOIN    dest d ON b.wk = d.wk AND b.visit_id = d.visit_id
    GROUP BY b.week, b.area, b.cohort, b.channel1, b.channel2, d.destination_item
    ORDER BY b.week, b.area, b.cohort, b.channel1, b.channel2, d.destination_item
    LIMIT 100000
    """,
        "routes": """
    SELECT  b.week, b.area, b.cohort, b.channel1, b.channel2,
            b.original_combo, d.destination_item,
            COUNT(DISTINCT b.visit_id) AS hit_visits
    FROM    base b
    JOIN    dest d ON b.wk = d.wk AND b.visit_id = d.visit_id
    GROUP BY b.week, b.area, b.cohort, b.channel1, b.channel2,
             b.original_combo, d.destination_item
    ORDER BY b.week, b.area, b.cohort, b.channel1, b.channel2,
             b.original_combo, d.destination_item
    LIMIT 100000
    """,
    }
    
    DIMS = ["week", "area", "cohort", "channel1", "channel2"]
    COLS = {
        "origin": DIMS + ["original_combo", "visits", "up_visits"],
        "destination": DIMS + ["destination_item", "hit_visits"],
        "routes": DIMS + ["original_combo", "destination_item", "hit_visits"],
    }
    FILES = {
        "origin": "item_origin.csv",
        "destination": "item_destination.csv",
        "routes": "item_routes.csv",
    }
    
    
    return SQL,RECONCILE_SQL,PARTITION_SQL,BASE_COLS,{t:(CTE.replace('__BATCH__','')+tail,COLS[t]) for t,tail in TAILS.items()}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--as-of',required=True,type=date.fromisoformat)
    parser.add_argument('--dp',required=True,type=date.fromisoformat)
    parser.add_argument('--data',required=True,type=Path)
    parser.add_argument('--runner',type=Path,default=Path(__file__).resolve().parents[2]/'query-adapter'/'scripts')
    parser.add_argument('--check-only',action='store_true')
    args=parser.parse_args();dp=args.dp
    if dp<args.as_of:parser.error('dp must cover as-of')
    spans=sum(windows(args.as_of),[])
    if args.check_only:
        for key,a,b in spans:
            base,rec,_,_,items=sql(key,a,b,dp)
            for query in [base,rec,*[val[0] for val in items.values()]]:
                assert str(a) in query and str(b) in query and str(dp) in query and '__BATCH__' not in query and 'is_valid = 1' in query
        print('26 windows checked',spans[0],spans[12],spans[13],spans[-1]);return
    if args.data.exists():parser.error('Use a new extraction directory; never merge old snapshots.')
    sys.path.insert(0,str(args.runner));import query_runner as qr
    qr.load_env(args.runner)
    def run(q):return qr.run_query(q,10000)
    part=run(sql(*spans[-1],dp)[2])
    if not part or str(part[0]['max_d'])[:10]<str(args.as_of):raise ValueError('Incomplete partition')
    args.data.parent.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=args.data.parent) as tmp:
        root=Path(tmp)/'periods';root.mkdir()
        for key,a,b in spans:
            folder=root/key;folder.mkdir();base,rec,_,fields,_=sql(key,a,b,dp)
            def save(name,rows,cols):
                with (folder/(name+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
                    writer=csv.DictWriter(f,cols,extrasaction='ignore');writer.writeheader();writer.writerows(rows)
            rows=run(base);checks=run(rec)
            if not rows or len(rows)>=10000 or len(checks)!=1:raise ValueError(key+' empty or truncated')
            for field in fields[-4:]:
                if abs(sum(float(r[field] or 0) for r in rows)-float(checks[0][field] or 0))>.05:raise ValueError(key+' '+field)
            save('base',rows,fields)
            def fetch(name,start,end):
                query,cols=sql(key,start,end,dp)[4][name];result=run(query)
                if len(result)<10000:return result
                if start==end:raise ValueError('Daily limit reached: '+str(start))
                mid=start+(end-start)//2
                return fetch(name,start,mid)+fetch(name,mid+timedelta(days=1),end)
            for name,(_,cols) in sql(key,a,b,dp)[4].items():
                result=fetch(name,a,b)
                if name=='origin' and sum(int(x['visits']) for x in result)!=sum(int(x['visits']) for x in rows if x['bucket']=='有原单'):raise ValueError(key+' origin mismatch')
                save(name,result,cols)
            print(key,'reconciled',flush=True)
        (root/'manifest.json').write_text(json.dumps({'dp':str(dp),'as_of':str(args.as_of)}),encoding='utf8');shutil.move(str(root),args.data)

if __name__=='__main__':main()
