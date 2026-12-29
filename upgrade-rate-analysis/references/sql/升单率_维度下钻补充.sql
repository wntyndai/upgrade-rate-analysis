-- 示例 SQL，使用前请映射 demo_dw 数据源及字段。

SET odps.sql.decimal.odps2 = true
;

SET odps.sql.type.system.odps2 = TRUE
;

SET odps.sql.hive.compatible = TRUE
;

SELECT  executed_week AS 时间段
        ,NVL(IF(is_new = 1,'新客','老客'),'全量') AS 用户分层
        ,COUNT(DISTINCT visit_id) AS 核销人次
        ,SUM(line_revenue) AS 收入
        ,ROUND(SUM(line_revenue) * 1.0 / NULLIF(COUNT(DISTINCT visit_id),0),4) AS 客单价
        ,COUNT(DISTINCT IF(is_up = 1,visit_id,NULL)) AS 升单人次
        ,ROUND(COUNT(DISTINCT IF(is_up = 1,visit_id,NULL)) * 1.0 / NULLIF(COUNT(DISTINCT visit_id),0),4) AS 升单率
        ,SUM(up_income) AS 升单收入
        ,ROUND(SUM(up_income) * 1.0 / NULLIF(COUNT(DISTINCT IF(is_up = 1,visit_id,NULL)),0),4) AS 升单客单价
FROM    demo_dw.visit_lines
WHERE   dp = '${dp}'
AND     is_valid = 1
AND     executed_date >= '${start_date}'
GROUP BY executed_week
         ,ROLLUP(IF(is_new = 1,'新客','老客'))
;

SELECT  executed_week AS 时间段
        ,NVL(channel_l1,'全部') AS 一级渠道
        ,NVL(channel_l2,'全部') AS 二级渠道
        ,NVL(channel_l3,'全部') AS 三级渠道
        ,COUNT(DISTINCT visit_id) AS 核销人次
        ,SUM(line_revenue) AS 收入
        ,ROUND(SUM(line_revenue) * 1.0 / NULLIF(COUNT(DISTINCT visit_id),0),4) AS 客单价
        ,COUNT(DISTINCT IF(is_up = 1,visit_id,NULL)) AS 升单人次
        ,ROUND(COUNT(DISTINCT IF(is_up = 1,visit_id,NULL)) * 1.0 / NULLIF(COUNT(DISTINCT visit_id),0),4) AS 升单率
        ,SUM(up_income) AS 升单收入
        ,ROUND(SUM(up_income) * 1.0 / NULLIF(COUNT(DISTINCT IF(is_up = 1,visit_id,NULL)),0),4) AS 升单客单价
FROM    demo_dw.visit_lines
WHERE   dp = '${dp}'
AND     is_valid = 1
AND     executed_date >= '${start_date}'
GROUP BY executed_week
         ,ROLLUP(channel_l1,channel_l2,channel_l3)
;

SELECT  executed_week AS 时间段
        ,NVL(area_name,'全部') AS 大区
        ,NVL(city_name,'全部') AS 城市
        ,NVL(store_name,'全部') AS 门店
        ,COUNT(DISTINCT visit_id) AS 核销人次
        ,SUM(line_revenue) AS 收入
        ,ROUND(SUM(line_revenue) * 1.0 / NULLIF(COUNT(DISTINCT visit_id),0),4) AS 客单价
        ,COUNT(DISTINCT IF(is_up = 1,visit_id,NULL)) AS 升单人次
        ,ROUND(COUNT(DISTINCT IF(is_up = 1,visit_id,NULL)) * 1.0 / NULLIF(COUNT(DISTINCT visit_id),0),4) AS 升单率
        ,SUM(up_income) AS 升单收入
        ,ROUND(SUM(up_income) * 1.0 / NULLIF(COUNT(DISTINCT IF(is_up = 1,visit_id,NULL)),0),4) AS 升单客单价
FROM    demo_dw.visit_lines
WHERE   dp = '${dp}'
AND     is_valid = 1
AND     executed_date >= '${start_date}'
GROUP BY executed_week
         ,ROLLUP(area_name,city_name,store_name)
;

SELECT  executed_week AS 时间段
        ,IF(is_new = 1,'新客','老客') AS 用户分层
        ,NVL(channel_l1,'全部') AS 一级渠道
        ,NVL(channel_l2,'全部') AS 二级渠道
        ,COUNT(DISTINCT visit_id) AS 核销人次
        ,SUM(line_revenue) AS 收入
        ,ROUND(SUM(line_revenue) * 1.0 / NULLIF(COUNT(DISTINCT visit_id),0),4) AS 客单价
        ,COUNT(DISTINCT IF(is_up = 1,visit_id,NULL)) AS 升单人次
        ,ROUND(COUNT(DISTINCT IF(is_up = 1,visit_id,NULL)) * 1.0 / NULLIF(COUNT(DISTINCT visit_id),0),4) AS 升单率
        ,SUM(up_income) AS 升单收入
        ,ROUND(SUM(up_income) * 1.0 / NULLIF(COUNT(DISTINCT IF(is_up = 1,visit_id,NULL)),0),4) AS 升单客单价
FROM    demo_dw.visit_lines
WHERE   dp = '${dp}'
AND     is_valid = 1
AND     executed_date >= '${start_date}'
GROUP BY executed_week
         ,IF(is_new = 1,'新客','老客')
         ,ROLLUP(channel_l1,channel_l2)
;

SELECT  executed_week AS 时间段
        ,IF(is_new = 1,'新客','老客') AS 用户分层
        ,NVL(area_name,'全部') AS 大区
        ,NVL(city_name,'全部') AS 城市
        ,COUNT(DISTINCT visit_id) AS 核销人次
        ,SUM(line_revenue) AS 收入
        ,ROUND(SUM(line_revenue) * 1.0 / NULLIF(COUNT(DISTINCT visit_id),0),4) AS 客单价
        ,COUNT(DISTINCT IF(is_up = 1,visit_id,NULL)) AS 升单人次
        ,ROUND(COUNT(DISTINCT IF(is_up = 1,visit_id,NULL)) * 1.0 / NULLIF(COUNT(DISTINCT visit_id),0),4) AS 升单率
        ,SUM(up_income) AS 升单收入
        ,ROUND(SUM(up_income) * 1.0 / NULLIF(COUNT(DISTINCT IF(is_up = 1,visit_id,NULL)),0),4) AS 升单客单价
FROM    demo_dw.visit_lines
WHERE   dp = '${dp}'
AND     is_valid = 1
AND     executed_date >= '${start_date}'
GROUP BY executed_week
         ,IF(is_new = 1,'新客','老客')
         ,ROLLUP(area_name,city_name)
;

SELECT  executed_week AS 时间段
        ,channel_l1 AS 一级渠道
        ,NVL(area_name,'全部') AS 大区
        ,NVL(city_name,'全部') AS 城市
        ,COUNT(DISTINCT visit_id) AS 核销人次
        ,SUM(line_revenue) AS 收入
        ,ROUND(SUM(line_revenue) * 1.0 / NULLIF(COUNT(DISTINCT visit_id),0),4) AS 客单价
        ,COUNT(DISTINCT IF(is_up = 1,visit_id,NULL)) AS 升单人次
        ,ROUND(COUNT(DISTINCT IF(is_up = 1,visit_id,NULL)) * 1.0 / NULLIF(COUNT(DISTINCT visit_id),0),4) AS 升单率
        ,SUM(up_income) AS 升单收入
        ,ROUND(SUM(up_income) * 1.0 / NULLIF(COUNT(DISTINCT IF(is_up = 1,visit_id,NULL)),0),4) AS 升单客单价
FROM    demo_dw.visit_lines
WHERE   dp = '${dp}'
AND     is_valid = 1
AND     executed_date >= '${start_date}'
GROUP BY executed_week
         ,channel_l1
         ,ROLLUP(area_name,city_name)
;

WITH person AS
(
    SELECT  executed_week AS 时间段
            ,visit_id
            ,IF(is_new = 1,'新客','老客') AS 用户分层
            ,channel_l1 AS 一级渠道
            ,area_name AS 大区
            ,COUNT(DISTINCT
                  IF(line_type = '原单' OR (exchange_type IN ('高价换购升单','低价换购升单','平价换购升单') AND line_type = '升单'),order_id,NULL)
            ) AS 原单订单量
            ,SUM(line_revenue) AS 收入
            ,SUM(IF(line_type = '原单',line_revenue,0)) AS 原单收入
            ,SUM(up_income) AS 升单收入
            ,MAX(is_up) AS 有升单订单
    FROM    demo_dw.visit_lines
    WHERE   dp = '${dp}'
    AND     is_valid = 1
    AND     executed_date >= '${start_date}'
    GROUP BY executed_week
             ,visit_id
             ,is_new
             ,channel_l1
             ,area_name
)
,tagged AS
(
    SELECT  时间段
            ,visit_id
            ,用户分层
            ,一级渠道
            ,大区
            ,原单订单量
            ,收入
            ,原单收入
            ,升单收入
            ,有升单订单
            ,CASE   WHEN 原单订单量 > 0 THEN '有原单'
                    WHEN 原单订单量 = 0 THEN '无原单'
                    ELSE '其他'
            END AS 换购类型
    FROM    person
)
SELECT  '全国' AS 分析层
        ,'全量' AS 用户分层
        ,'全部' AS 一级渠道
        ,'全部' AS 大区
        ,时间段
        ,NVL(换购类型,'全量') AS 换购类型
        ,COUNT(DISTINCT visit_id) AS 核销人次
        ,SUM(IF(NVL(tagged.换购类型,'全量') = '无原单',0,原单收入)) AS 原单收入
        ,CASE   WHEN NVL(tagged.换购类型,'全量') = '无原单' THEN NULL
                ELSE ROUND(SUM(原单收入) * 1.0 / NULLIF(COUNT(DISTINCT visit_id),0),4)
        END AS 原单客单价
        ,COUNT(DISTINCT IF(有升单订单 = 1,visit_id,NULL)) AS 升单人次
        ,ROUND(COUNT(DISTINCT IF(有升单订单 = 1,visit_id,NULL)) * 1.0 / NULLIF(COUNT(DISTINCT visit_id),0),4) AS 升单率
        ,SUM(升单收入) AS 升单收入
        ,ROUND(SUM(升单收入) * 1.0 / NULLIF(COUNT(DISTINCT IF(有升单订单 = 1,visit_id,NULL)),0),4) AS 升单客单价
FROM    tagged
GROUP BY 时间段
         ,ROLLUP(换购类型)
UNION ALL
SELECT  '用户分层' AS 分析层
        ,用户分层
        ,'全部' AS 一级渠道
        ,'全部' AS 大区
        ,时间段
        ,NVL(换购类型,'全量') AS 换购类型
        ,COUNT(DISTINCT visit_id) AS 核销人次
        ,SUM(IF(NVL(tagged.换购类型,'全量') = '无原单',0,原单收入)) AS 原单收入
        ,CASE   WHEN NVL(tagged.换购类型,'全量') = '无原单' THEN NULL
                ELSE ROUND(SUM(原单收入) * 1.0 / NULLIF(COUNT(DISTINCT visit_id),0),4)
        END AS 原单客单价
        ,COUNT(DISTINCT IF(有升单订单 = 1,visit_id,NULL)) AS 升单人次
        ,ROUND(COUNT(DISTINCT IF(有升单订单 = 1,visit_id,NULL)) * 1.0 / NULLIF(COUNT(DISTINCT visit_id),0),4) AS 升单率
        ,SUM(升单收入) AS 升单收入
        ,ROUND(SUM(升单收入) * 1.0 / NULLIF(COUNT(DISTINCT IF(有升单订单 = 1,visit_id,NULL)),0),4) AS 升单客单价
FROM    tagged
GROUP BY 时间段
         ,用户分层
         ,ROLLUP(换购类型)
UNION ALL
SELECT  '一级渠道' AS 分析层
        ,'全量' AS 用户分层
        ,一级渠道
        ,'全部' AS 大区
        ,时间段
        ,NVL(换购类型,'全量') AS 换购类型
        ,COUNT(DISTINCT visit_id) AS 核销人次
        ,SUM(IF(NVL(tagged.换购类型,'全量') = '无原单',0,原单收入)) AS 原单收入
        ,CASE   WHEN NVL(tagged.换购类型,'全量') = '无原单' THEN NULL
                ELSE ROUND(SUM(原单收入) * 1.0 / NULLIF(COUNT(DISTINCT visit_id),0),4)
        END AS 原单客单价
        ,COUNT(DISTINCT IF(有升单订单 = 1,visit_id,NULL)) AS 升单人次
        ,ROUND(COUNT(DISTINCT IF(有升单订单 = 1,visit_id,NULL)) * 1.0 / NULLIF(COUNT(DISTINCT visit_id),0),4) AS 升单率
        ,SUM(升单收入) AS 升单收入
        ,ROUND(SUM(升单收入) * 1.0 / NULLIF(COUNT(DISTINCT IF(有升单订单 = 1,visit_id,NULL)),0),4) AS 升单客单价
FROM    tagged
GROUP BY 时间段
         ,一级渠道
         ,ROLLUP(换购类型)
UNION ALL
SELECT  '大区' AS 分析层
        ,'全量' AS 用户分层
        ,'全部' AS 一级渠道
        ,大区
        ,时间段
        ,NVL(换购类型,'全量') AS 换购类型
        ,COUNT(DISTINCT visit_id) AS 核销人次
        ,SUM(IF(NVL(tagged.换购类型,'全量') = '无原单',0,原单收入)) AS 原单收入
        ,CASE   WHEN NVL(tagged.换购类型,'全量') = '无原单' THEN NULL
                ELSE ROUND(SUM(原单收入) * 1.0 / NULLIF(COUNT(DISTINCT visit_id),0),4)
        END AS 原单客单价
        ,COUNT(DISTINCT IF(有升单订单 = 1,visit_id,NULL)) AS 升单人次
        ,ROUND(COUNT(DISTINCT IF(有升单订单 = 1,visit_id,NULL)) * 1.0 / NULLIF(COUNT(DISTINCT visit_id),0),4) AS 升单率
        ,SUM(升单收入) AS 升单收入
        ,ROUND(SUM(升单收入) * 1.0 / NULLIF(COUNT(DISTINCT IF(有升单订单 = 1,visit_id,NULL)),0),4) AS 升单客单价
FROM    tagged
GROUP BY 时间段
         ,大区
         ,ROLLUP(换购类型)
;

WITH dim AS
(
    SELECT  visit_id
            ,executed_week AS 时间段
            ,NVL(MAX(is_new),0) AS is_new_flag
            ,NVL(MAX(channel_l1),'未知') AS 一级渠道
            ,NVL(MAX(area_name),'未知') AS 大区
    FROM    demo_dw.visit_lines
    WHERE   dp = '${dp}'
    AND     is_valid = 1
    AND     executed_date >= '${start_date}'
    GROUP BY visit_id
             ,executed_week
)
,orig AS
(
    SELECT  visit_id
            ,CONCAT_WS(',',SORT_ARRAY(COLLECT_SET(item_name))) AS orig_items
            ,SUM(line_revenue) AS 原单收入
    FROM    demo_dw.item_lines
    WHERE   dp = '${dp}'
    AND     line_type = '原单'
    GROUP BY visit_id
)
,up_detail AS
(
    SELECT  visit_id
            ,item_name AS up_item
            ,SUM(line_revenue) AS 升单收入
    FROM    demo_dw.item_lines
    WHERE   dp = '${dp}'
    AND     line_type = '升单'
    GROUP BY visit_id
             ,item_name
)
,denom AS
(
    SELECT  d.时间段
            ,IF(d.is_new_flag = 1,'新客','老客') AS 用户分层
            ,d.一级渠道
            ,d.大区
            ,o.orig_items
            ,COUNT(DISTINCT o.visit_id) AS 原单人次
            ,SUM(o.原单收入) AS 原单收入
    FROM    orig o
    JOIN    dim d
    ON      o.visit_id = d.visit_id
    GROUP BY d.时间段
             ,d.is_new_flag
             ,d.一级渠道
             ,d.大区
             ,o.orig_items
)
,num AS
(
    SELECT  d.时间段
            ,IF(d.is_new_flag = 1,'新客','老客') AS 用户分层
            ,d.一级渠道
            ,d.大区
            ,o.orig_items
            ,u.up_item
            ,COUNT(DISTINCT o.visit_id) AS 升单人次
            ,SUM(u.升单收入) AS 升单收入
    FROM    orig o
    JOIN    dim d
    ON      o.visit_id = d.visit_id
    JOIN    up_detail u
    ON      o.visit_id = u.visit_id
    GROUP BY d.时间段
             ,d.is_new_flag
             ,d.一级渠道
             ,d.大区
             ,o.orig_items
             ,u.up_item
)
SELECT  d.时间段
        ,d.用户分层
        ,d.一级渠道
        ,d.大区
        ,d.orig_items AS 原单品项list
        ,NVL(n.up_item,'未升单') AS 升单品项
        ,d.原单人次
        ,d.原单收入
        ,NVL(n.升单人次,0) AS 升单人次
        ,ROUND(NVL(n.升单人次,0) * 1.0 / NULLIF(d.原单人次,0),4) AS 品项升单率
        ,n.升单收入
        ,ROUND(n.升单收入 * 1.0 / NULLIF(n.升单人次,0),4) AS 升单客单价
FROM    denom d
LEFT JOIN num n
ON      d.时间段 = n.时间段
AND     d.用户分层 = n.用户分层
AND     d.一级渠道 = n.一级渠道
AND     d.大区 = n.大区
AND     d.orig_items = n.orig_items
;

WITH base AS
(
    SELECT  executed_week AS 时间段
            ,SUM(line_revenue) AS 收入
            ,COUNT(DISTINCT visit_id) AS 人次
            ,SUM(IF(is_new = 1,line_revenue,0)) AS 新客收入
            ,COUNT(DISTINCT IF(is_new = 1,visit_id,NULL)) AS 新客人次
            ,SUM(IF(is_new = 0,line_revenue,0)) AS 老客收入
            ,COUNT(DISTINCT IF(is_new = 0,visit_id,NULL)) AS 老客人次
            ,SUM(up_income) AS 升单收入
            ,COUNT(DISTINCT IF(is_up = 1,visit_id,NULL)) AS 升单人次
            ,SUM(line_revenue) - SUM(up_income) AS 原单收入
            ,SUM(IF(line_type = '原单',line_revenue,0)) AS 原单收入_明细行
    FROM    demo_dw.visit_lines
    WHERE   dp = '${dp}'
    AND     is_valid = 1
    AND     executed_date >= '${start_date}'
    GROUP BY executed_week
)
SELECT  时间段
        ,收入
        ,人次
        ,ROUND(收入 * 1.0 / NULLIF(人次,0),4) AS 客单
        ,新客收入
        ,新客人次
        ,ROUND(新客收入 * 1.0 / NULLIF(新客人次,0),4) AS 新客客单
        ,老客收入
        ,老客人次
        ,ROUND(老客收入 * 1.0 / NULLIF(老客人次,0),4) AS 老客客单
        ,原单收入
        ,ROUND(原单收入 * 1.0 / NULLIF(人次,0),4) AS 原单客单
        ,原单收入_明细行
        ,ROUND(原单收入_明细行 - 原单收入,4) AS 原单收入口径差异
        ,升单收入
        ,升单人次
        ,ROUND(升单收入 * 1.0 / NULLIF(升单人次,0),4) AS 升单客单
        ,ROUND(收入 - (原单收入_明细行 + 升单收入),4) AS 收入拆分差异_明细行
FROM    base
ORDER BY 时间段
LIMIT   10000
;
