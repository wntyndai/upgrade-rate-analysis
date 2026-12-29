-- 示例 SQL，使用前请映射 demo_dw 数据源及字段。

SET odps.sql.decimal.odps2 = true
;

SET odps.sql.type.system.odps2 = TRUE
;

SET odps.sql.hive.compatible = TRUE
;

SELECT  a.executed_week
        ,channel_l1
        ,channel_l2
        ,COUNT(DISTINCT visit_id) AS 核销人次
        ,SUM(line_revenue) AS 收入
        ,ROUND(SUM(line_revenue) * 1.0 / NULLIF(COUNT(DISTINCT visit_id),0),4) AS 客单价
        ,COUNT(DISTINCT IF(is_up = 1,visit_id,NULL)) AS 升单人次
        ,ROUND(COUNT(DISTINCT IF(is_up = 1,visit_id,NULL)) * 1.0 / NULLIF(COUNT(DISTINCT visit_id),0),4) AS 升单率
        ,SUM(up_income) AS 升单收入
        ,ROUND(SUM(up_income) * 1.0 / NULLIF(COUNT(DISTINCT IF(is_up = 1,visit_id,NULL)),0),4) AS 升单客单价
FROM    demo_dw.visit_lines a
WHERE   dp = '${dp}'
AND     is_valid = 1
AND     executed_date >= '${start_date}'
GROUP BY a.executed_week
         ,channel_l1
         ,channel_l2
;

SELECT  时间段
        ,NVL(CASE    WHEN 原单订单量 > 0 THEN '有原单'
                WHEN 原单订单量 = 0 THEN '无原单'
                ELSE '其他'
        END,'汇总') AS 换购类型
        ,COUNT(DISTINCT visit_id) AS 人次
        ,SUM(收入) AS 收入
        ,ROUND(SUM(收入) * 1.0 / NULLIF(COUNT(DISTINCT visit_id),0),4) AS 客单价
        ,COUNT(DISTINCT IF(is_up_user = 1,visit_id,NULL)) AS 升单人次
        ,ROUND(COUNT(DISTINCT IF(is_up_user = 1,visit_id,NULL)) * 1.0 / NULLIF(COUNT(DISTINCT visit_id),0),4) AS 升单率
        ,SUM(升单收入) AS 升单收入
        ,ROUND(SUM(升单收入) * 1.0 / NULLIF(COUNT(DISTINCT IF(is_up_user = 1,visit_id,NULL)),0),4) AS 升单客单价
FROM    (
            SELECT  executed_week AS 时间段
                    ,is_up_user
                    ,visit_id
                    ,COUNT(DISTINCT
                          IF(line_type = '原单' OR (exchange_type IN ('高价换购升单','低价换购升单','平价换购升单') AND line_type = '升单'),order_id,NULL)
                    ) AS 原单订单量
                    ,SUM(line_revenue) AS 收入
                    ,SUM(up_income) AS 升单收入
            FROM    demo_dw.visit_lines
            WHERE   dp = '${dp}'
            AND     is_valid = 1
            AND     executed_date >= '${start_date}'
            GROUP BY executed_week
                     ,is_up_user
                     ,visit_id
        ) t
GROUP BY 时间段
         ,ROLLUP(CASE   WHEN 原单订单量 > 0 THEN '有原单'
                 WHEN 原单订单量 = 0 THEN '无原单'
                 ELSE '其他'
         END)
;

SELECT  时间段
        ,大区
        ,store_name
        ,COUNT(DISTINCT visit_id) AS 人次
        ,SUM(收入) AS 收入
        ,ROUND(SUM(收入) * 1.0 / NULLIF(COUNT(DISTINCT visit_id),0),4) AS 客单价
        ,COUNT(DISTINCT IF(is_up_user = 1,visit_id,NULL)) AS 升单人次
        ,ROUND(COUNT(DISTINCT IF(is_up_user = 1,visit_id,NULL)) * 1.0 / NULLIF(COUNT(DISTINCT visit_id),0),4) AS 升单率
        ,SUM(升单收入) AS 升单收入
        ,ROUND(SUM(升单收入) * 1.0 / NULLIF(COUNT(DISTINCT IF(is_up_user = 1,visit_id,NULL)),0),4) AS 升单客单价
FROM    (
            SELECT  executed_week AS 时间段
                    ,area_name AS 大区
                    ,store_name
                    ,is_up_user
                    ,visit_id
                    ,SUM(line_revenue) AS 收入
                    ,SUM(up_income) AS 升单收入
            FROM    demo_dw.visit_lines
            WHERE   dp = '${dp}'
            AND     is_valid = 1
            AND     executed_date >= '${start_date}'
            GROUP BY executed_week
                     ,area_name
                     ,store_name
                     ,is_up_user
                     ,visit_id
        ) t
GROUP BY 时间段
         ,大区
         ,store_name
;

SELECT  时间段
        ,大区
        ,COUNT(DISTINCT visit_id) AS 人次
        ,SUM(收入) AS 收入
        ,ROUND(SUM(收入) * 1.0 / NULLIF(COUNT(DISTINCT visit_id),0),4) AS 客单价
        ,COUNT(DISTINCT IF(is_up_user = 1,visit_id,NULL)) AS 升单人次
        ,ROUND(COUNT(DISTINCT IF(is_up_user = 1,visit_id,NULL)) * 1.0 / NULLIF(COUNT(DISTINCT visit_id),0),4) AS 升单率
        ,SUM(升单收入) AS 升单收入
        ,ROUND(SUM(升单收入) * 1.0 / NULLIF(COUNT(DISTINCT IF(is_up_user = 1,visit_id,NULL)),0),4) AS 升单客单价
FROM    (
            SELECT  executed_week AS 时间段
                    ,area_name AS 大区
                    ,is_up_user
                    ,visit_id
                    ,SUM(line_revenue) AS 收入
                    ,SUM(up_income) AS 升单收入
            FROM    demo_dw.visit_lines
            WHERE   dp = '${dp}'
            AND     is_valid = 1
            AND     executed_date >= '${start_date}'
            GROUP BY executed_week
                     ,area_name
                     ,is_up_user
                     ,visit_id
        ) t
GROUP BY 时间段
         ,大区
;

SELECT  a.executed_week
        ,o.orig_items AS 原单品项list
        ,COUNT(DISTINCT o.visit_id) AS 原单人次
        ,SUM(o.原单收入) AS 原单收入
        ,COUNT(DISTINCT u.visit_id) AS 升单人次
        ,ROUND(COUNT(DISTINCT u.visit_id) * 1.0 / NULLIF(COUNT(DISTINCT o.visit_id),0),4) AS 品项升单率
        ,SUM(u.升单收入) AS 升单收入
        ,ROUND(SUM(u.升单收入) * 1.0 / NULLIF(COUNT(DISTINCT u.visit_id),0),4) AS 升单客单价
FROM    (
            SELECT  visit_id
                    ,CONCAT_WS(',',SORT_ARRAY(COLLECT_SET(item_name))) AS orig_items
                    ,SUM(line_revenue) AS 原单收入
            FROM    demo_dw.item_lines
            WHERE   dp = '${dp}'
            AND     line_type = '原单'
            GROUP BY visit_id
        ) o
LEFT JOIN   (
                SELECT  visit_id
                        ,SUM(line_revenue) AS 升单收入
                FROM    demo_dw.item_lines
                WHERE   dp = '${dp}'
                AND     line_type = '升单'
                GROUP BY visit_id
            ) u
ON      o.visit_id = u.visit_id
JOIN    (
            SELECT  DISTINCT visit_id
                    ,executed_week
            FROM    demo_dw.visit_lines
            WHERE   dp = '${dp}'
            AND     is_valid = 1
            AND     executed_date >= '${start_date}'
        ) a
ON      o.visit_id = a.visit_id
GROUP BY a.executed_week
         ,o.orig_items
;

WITH orig AS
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
,wk AS
(
    SELECT  DISTINCT visit_id
            ,executed_week
    FROM    demo_dw.visit_lines
    WHERE   dp = '${dp}'
    AND     is_valid = 1
    AND     executed_date >= '${start_date}'
)
,denom AS
(
    SELECT  w.executed_week
            ,o.orig_items
            ,COUNT(DISTINCT o.visit_id) AS 原单人次
            ,SUM(o.原单收入) AS 原单收入
    FROM    orig o
    JOIN    wk w
    ON      o.visit_id = w.visit_id
    GROUP BY w.executed_week
             ,o.orig_items
)
,num AS
(
    SELECT  w.executed_week
            ,o.orig_items
            ,u.up_item
            ,COUNT(DISTINCT o.visit_id) AS 升单人次
            ,SUM(u.升单收入) AS 升单收入
    FROM    orig o
    JOIN    wk w
    ON      o.visit_id = w.visit_id
    JOIN    up_detail u
    ON      o.visit_id = u.visit_id
    GROUP BY w.executed_week
             ,o.orig_items
             ,u.up_item
)
SELECT  d.executed_week AS 时间段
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
ON      d.executed_week = n.executed_week
AND     d.orig_items = n.orig_items
;

SELECT  t_up.时间段
        ,t_up.升单品项
        ,t_up.升单人次
        ,t_up.升单收入
        ,t_all.人次
        ,ROUND(t_up.升单人次 * 1.0 / NULLIF(t_all.人次,0),4) AS 升单品项渗透率
FROM    (
            SELECT  executed_week AS 时间段
                    ,item_name AS 升单品项
                    ,COUNT(DISTINCT visit_id) AS 升单人次
                    ,SUM(up_income) AS 升单收入
            FROM    demo_dw.visit_lines
            WHERE   dp = '${dp}'
            AND     is_valid = 1
            AND     is_up = 1
            AND     executed_date >= '${start_date}'
            GROUP BY executed_week
                     ,item_name
        ) t_up
LEFT JOIN   (
                SELECT  executed_week AS 时间段
                        ,COUNT(DISTINCT visit_id) AS 人次
                FROM    demo_dw.visit_lines
                WHERE   dp = '${dp}'
                AND     is_valid = 1
                AND     executed_date >= '${start_date}'
                GROUP BY executed_week
            ) t_all
ON      t_up.时间段 = t_all.时间段
;

SELECT  t_up.时间段
        ,t_up.大区
        ,t_up.升单品项
        ,t_up.升单人次
        ,t_up.升单收入
        ,t_all.人次
        ,ROUND(t_up.升单人次 * 1.0 / NULLIF(t_all.人次,0),4) AS 升单品项渗透率
FROM    (
            SELECT  executed_week AS 时间段
                    ,area_name AS 大区
                    ,item_name AS 升单品项
                    ,COUNT(DISTINCT visit_id) AS 升单人次
                    ,SUM(up_income) AS 升单收入
            FROM    demo_dw.visit_lines
            WHERE   dp = '${dp}'
            AND     is_valid = 1
            AND     is_up = 1
            AND     executed_date >= '${start_date}'
            GROUP BY executed_week
                     ,area_name
                     ,item_name
        ) t_up
LEFT JOIN   (
                SELECT  executed_week AS 时间段
                        ,area_name AS 大区
                        ,COUNT(DISTINCT visit_id) AS 人次
                FROM    demo_dw.visit_lines
                WHERE   dp = '${dp}'
                AND     is_valid = 1
                AND     executed_date >= '${start_date}'
                GROUP BY executed_week
                         ,area_name
            ) t_all
ON      t_up.时间段 = t_all.时间段
AND     t_up.大区 = t_all.大区
;

SELECT  t_up.时间段
        ,t_up.大区
        ,t_up.门店
        ,t_up.升单品项
        ,t_up.升单人次
        ,t_up.升单收入
        ,t_all.人次
        ,ROUND(t_up.升单人次 * 1.0 / NULLIF(t_all.人次,0),4) AS 升单品项渗透率
FROM    (
            SELECT  executed_week AS 时间段
                    ,area_name AS 大区
                    ,store_name AS 门店
                    ,item_name AS 升单品项
                    ,COUNT(DISTINCT visit_id) AS 升单人次
                    ,SUM(up_income) AS 升单收入
            FROM    demo_dw.visit_lines
            WHERE   dp = '${dp}'
            AND     is_valid = 1
            AND     is_up = 1
            AND     executed_date >= '${start_date}'
            GROUP BY executed_week
                     ,area_name
                     ,store_name
                     ,item_name
        ) t_up
LEFT JOIN   (
                SELECT  executed_week AS 时间段
                        ,area_name AS 大区
                        ,store_name AS 门店
                        ,COUNT(DISTINCT visit_id) AS 人次
                FROM    demo_dw.visit_lines
                WHERE   dp = '${dp}'
                AND     is_valid = 1
                AND     executed_date >= '${start_date}'
                GROUP BY executed_week
                         ,area_name
                         ,store_name
            ) t_all
ON      t_up.时间段 = t_all.时间段
AND     t_up.大区 = t_all.大区
AND     t_up.门店 = t_all.门店
;

WITH orig AS
(
    SELECT  visit_id
            ,area_name AS 大区
            ,CONCAT_WS(',',SORT_ARRAY(COLLECT_SET(item_name))) AS orig_items
            ,SUM(line_revenue) AS 原单收入
    FROM    demo_dw.item_lines
    WHERE   dp = '${dp}'
    AND     line_type = '原单'
    GROUP BY visit_id
             ,area_name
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
,wk AS
(
    SELECT  DISTINCT visit_id
            ,executed_week
    FROM    demo_dw.visit_lines
    WHERE   dp = '${dp}'
    AND     is_valid = 1
    AND     executed_date >= '${start_date}'
)
,denom AS
(
    SELECT  w.executed_week
            ,o.大区
            ,o.orig_items
            ,COUNT(DISTINCT o.visit_id) AS 原单人次
            ,SUM(o.原单收入) AS 原单收入
    FROM    orig o
    JOIN    wk w
    ON      o.visit_id = w.visit_id
    GROUP BY w.executed_week
             ,o.大区
             ,o.orig_items
)
,num AS
(
    SELECT  w.executed_week
            ,o.大区
            ,o.orig_items
            ,u.up_item
            ,COUNT(DISTINCT o.visit_id) AS 升单人次
            ,SUM(u.升单收入) AS 升单收入
    FROM    orig o
    JOIN    wk w
    ON      o.visit_id = w.visit_id
    JOIN    up_detail u
    ON      o.visit_id = u.visit_id
    GROUP BY w.executed_week
             ,o.大区
             ,o.orig_items
             ,u.up_item
)
SELECT  d.executed_week AS 时间段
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
ON      d.executed_week = n.executed_week
AND     d.大区 = n.大区
AND     d.orig_items = n.orig_items
;

SELECT  a.executed_week
        ,o.大区
        ,o.orig_items AS 原单品项list
        ,COUNT(DISTINCT o.visit_id) AS 原单人次
        ,SUM(o.原单收入) AS 原单收入
        ,COUNT(DISTINCT u.visit_id) AS 升单人次
        ,ROUND(COUNT(DISTINCT u.visit_id) * 1.0 / NULLIF(COUNT(DISTINCT o.visit_id),0),4) AS 品项升单率
        ,SUM(u.升单收入) AS 升单收入
        ,ROUND(SUM(u.升单收入) * 1.0 / NULLIF(COUNT(DISTINCT u.visit_id),0),4) AS 升单客单价
FROM    (
            SELECT  visit_id
                    ,area_name AS 大区
                    ,CONCAT_WS(',',SORT_ARRAY(COLLECT_SET(item_name))) AS orig_items
                    ,SUM(line_revenue) AS 原单收入
            FROM    demo_dw.item_lines
            WHERE   dp = '${dp}'
            AND     line_type = '原单'
            GROUP BY visit_id
                     ,area_name
        ) o
LEFT JOIN   (
                SELECT  visit_id
                        ,SUM(line_revenue) AS 升单收入
                FROM    demo_dw.item_lines
                WHERE   dp = '${dp}'
                AND     line_type = '升单'
                GROUP BY visit_id
            ) u
ON      o.visit_id = u.visit_id
JOIN    (
            SELECT  DISTINCT visit_id
                    ,executed_week
            FROM    demo_dw.visit_lines
            WHERE   dp = '${dp}'
            AND     is_valid = 1
            AND     executed_date >= '${start_date}'
        ) a
ON      o.visit_id = a.visit_id
GROUP BY a.executed_week
         ,o.大区
         ,o.orig_items
;
