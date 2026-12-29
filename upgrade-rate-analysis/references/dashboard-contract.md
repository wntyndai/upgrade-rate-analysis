> 正式入口为 SKILL.md「看板交付」及本文 §11.7。前文单期接口仅用于诊断，不直接渲染正式版。

# 升单率看板数据契约

本文件约定「周表 CSV → `model.json` → 单文件 HTML」这条交付链路的输入、口径和验收标准。分析结论以 `framework.md` 为准；本文件只负责把同一批数据稳定渲染成 **W51 定稿最终交付模板**（两屏看板 + 全量 PNG 导出能力，见 §11），本 Skill 不生成 Markdown 周报。

## 1. 产物与链路

```text
ODPS / BI 导出
  └─ dashboard-weekly.csv          # 周 × 大区 × 新老客 × 一级渠道 × 二级渠道 × 分桶
       └─ scripts/build_dashboard_model.py
            └─ model.json          # meta + months + values + tree + items
                 └─ scripts/render_dashboard.py
                      └─ Wxx-dashboard.html         # 单文件、离线、可直接发飞书
                           └─ scripts/validate_dashboard.py
```

- **最终交付物是 HTML**；不生成 Markdown 周报。可另附简短文字摘要，但不作为独立周报交付。
- HTML 模板是冻结资产：`assets/dashboard-template.html`。不要手工改渲染后的 HTML，也不要把新一期数据写回模板。
- 输出 HTML 不依赖任何外部脚本、字体、图片或网络请求。

## 2. 输入 A：周表 CSV

### 2.1 必需字段

| 列 | 必填 | 说明 |
|---|---|---|
| `week` | 是 | 周标签，如 `W49`；按自然顺序取最近 12 周。也接受 `周次` / `executed_week` |
| `area` | 否 | 大区，如 `一区`；空白或 `*` / `全部` 表示全国汇总。也接受 `大区` |
| `cohort` | 否 | `新客` / `老客`；空白或 `*` 表示合计。也接受 `新老客` |
| `channel1` | 否 | 一级渠道：`公域` / `私域` / `老带新` / `其他`。也接受 `一级渠道` |
| `channel2` | 否 | 二级渠道：`渠道A` / `渠道B` / `渠道C` / `渠道D` / `公域-其他` 等 |
| `channel` | 否 | 合并渠道，如 `公域/渠道A`；没有拆列时可用 |
| `bucket` | 是 | `有原单` / `无原单`。也接受 `分桶` / `orig_bucket` |
| `visits` | 是 | 核销人次；也接受 `人次` / `核销人次` |
| `up_visits` | 是 | 升单人次 |
| `income` | 是 | 核销收入 |
| `up_income` | 是 | 升单收入 |

### 2.2 粒度与可加性

- **一行必须是一个最细粒度切片**：`week × area × cohort × channel1 × channel2 × bucket`。
- **不要导出小计 / 合计行**。builder 会为每个切片自动展开全国、客群、大区、一级渠道等所有祖先口径；混入合计会重复计数。
- 粒度可以比要求更粗：
  - 只有大区总量：把 `cohort`、`channel1`、`channel2` 留空；
  - 只有一级渠道：把 `channel2` 留空；
  - 只有合并渠道：只填 `channel`。
- 同一粒度重复出现会直接报错，不做自动合并。导出前先确认没有重跑导致的重复行。
- 同一周内，所有切片的人次、收入相加必须等于全国总量；builder 不做跨行兜底。

### 2.3 示例

```csv
week,area,cohort,channel1,channel2,bucket,visits,up_visits,income,up_income
W49,一区,新客,公域,渠道A,有原单,120,55,360000,165000
W49,一区,新客,公域,渠道A,无原单,80,12,24000,24000
W49,一区,老客,私域,私域,有原单,90,40,270000,120000
W49,,,,,有原单,300,107,654000,309000
```

最后一行是错误示例：合计行不应出现在输入里，除非整份 CSV 就只有全国总量这一种粒度。

### 2.4 范围展开规则

对每个切片，builder 生成以下所有 `values` 键：

```text
大区|新老客|渠道
```

- 大区为空 → 同时写入 `*|...` 和目标大区；
- 新老客为空 → 同时写入 `*|...` 和 `新客` / `老客`；
- 二级渠道 → 同时写入 `公域/渠道A`、`公域`、`*` 三级；
- 全国总量 → `*|*|*`。

因此**只导出最细切片**即可，页面需要的父级合计会自动生成。

### 2.5 周窗口

- 默认取自然排序后的最近 12 周，`--weeks` 可改。
- `months` 使用 CSV 中的周标签原样，顺序即横轴顺序。
- 第 11、12 周分别作为 `上期` 和 `本期`；`meta.beforeLabel` / `afterLabel` 默认取这两个标签。
- 历史周不足 12 周也能出图，但基线带（前 8 周）和持续周数会相应变短。

### 2.6 分桶口径

- 整体升单率＝当前范围两桶升单人次合计 ÷ 两桶核销人次合计。
- 有原单、无原单组内率各用本组分子分母，不可替代整体率。
- 分桶标记必须与 SQL 的换购类型口径一致；页面上的「原单拆解」直接依赖这两个桶。
- 每个桶的 4 个指标顺序固定为：`[visits, up_visits, income, up_income]`。

## 3. 输入 B：品项三表（可选）

品项级内容不是出看板的必要条件。缺省时页面在「原单品项 / 升单品项」位置显示明确提示，不会伪造榜单。

三份 CSV 都使用与周表相同的前五列（`week, area, cohort, channel1, channel2`），只取最近两周的数据，其余周会被忽略。

### 3.1 `item_origin.csv` — 原单组合

```csv
week,area,cohort,channel1,channel2,original_combo,visits,up_visits
W49,一区,新客,公域,渠道A,基础项目A,120,55
```

- `original_combo`：原单组合名称，也接受 `原单组合` / `combo`。
- `visits`：该组合的**有原单核销人次**。
- `up_visits`：该组合的**有原单升单人次**。
- 同一范围下，各组合的 `visits` 相加应等于该范围的有原单人次；该总数仅供有原单对账，组合占比除以当前范围全部核销人次。

### 3.2 `item_destination.csv` — 升单去向

```csv
week,area,cohort,channel1,channel2,destination_item,hit_visits
W49,一区,新客,公域,渠道A,附加项目B,32
```

- `destination_item`：升单命中的品项，也接受 `升单品项` / `item`。
- `hit_visits`：命中去向人次，也接受 `人次` / `命中人次`。
- 一个升单人次可以命中多个品项，因此各品项 `hit_visits` 相加**不要求**等于升单人次。
- 页面用「命中人次 ÷ 该范围有原单人次」计算品项渗透率和环比 pp 变化。

### 3.3 `item_routes.csv` — 组合 → 去向

```csv
week,area,cohort,channel1,channel2,original_combo,destination_item,hit_visits
W49,一区,新客,公域,渠道A,基础项目A,附加项目B,18
```

- 同时需要 `original_combo` 和 `destination_item`。
- `hit_visits` 是该「原单组合 → 升单品项」路径的命中人次。
- 页面为净贡献下降 / 上升 TOP10 的原单组合各取前 3 条路径。

### 3.4 品项榜单口径

- 原单组合净贡献（pp）与看板贡献表使用同一套居中两周公式，父级为当前范围全部核销人次（含无原单）：

```text
w0 = 上期组合人次 / 上期范围有原单人次
w1 = 本期组合人次 / 本期范围有原单人次
r0 = 上期组合升单率（%）
r1 = 本期组合升单率（%）
baseline = (上期范围整体升单率 + 本期范围整体升单率) / 2

结构 = (w1 - w0) × ((r0 + r1) / 2 - baseline)
自身率 = ((w0 + w1) / 2) × (r1 - r0)
净贡献 = 结构 + 自身率
```

- 单周未出现的组合：缺失周的占比记 0，升单率用另一周补齐；全部组合的净贡献合计等于该范围有原单整体升单率变化。
- 去向 pp 变化：`本期命中率 − 上期命中率`，分母固定为该范围有原单人次。
- 每条榜单最多 10 行，按净贡献或 pp 变化排序；不改动原始数值。

## 4. 配置 JSON

`--config` 可传一个 JSON，页面文案、维度枚举和配色都从这里覆盖。

```json
{
  "title": "W49 全国升单率周播报",
  "pageTitle": "2026 年 W49 升单率周播报看板",
  "subtitle": "演示周期 W49 对比 W48",
  "beforeLabel": "W48",
  "afterLabel": "W49",
  "period": "周",
  "weekly": true,
  "regions": ["一区", "二区", "三区", "四区"],
  "cohorts": ["新客", "老客"],
  "children": {
    "公域": ["渠道A", "渠道B", "渠道C", "渠道D", "公域-其他"],
    "私域": ["私域"],
    "老带新": ["老带新"],
    "其他": []
  },
  "palette": ["#14685e", "#476586", "#457f70", "#637f94", "#807844"],
  "sourceNotes": [
    "按核销日统计，周一至周日为一个完整周。",
    "基线取本期之前 8 个完整周的升单率范围。",
    "L1/L2/L3 按升单率相对变化与核销收入变化定级。"
  ]
}
```

- `regions` / `cohorts` / `children` 同时决定树节点和筛选项；默认值即 W49 结构。
- `children` 只对 `新客` 展开一级渠道；`老客` 默认按大区展开。
- `公域-其他` 在建树时会映射为路径末段 `其他`，`values` 键仍保留 `公域/公域-其他`。
- 换配色时保持 5 个颜色、低饱和、深浅可区分；不要改成高饱和红绿。
- `sourceNotes` 写入口径和基线定义，页面原样展示，不解析 Markdown。

## 5. `model.json` 结构

```json
{
  "schemaVersion": 1,
  "meta": {},
  "months": ["W48", "W49"],
  "values": {
    "*|*|*": [
      [[0, 0, 0, 0], [1000, 300, 500000, 90000]],
      [[0, 0, 0, 0], [1200, 384, 660000, 115200]]
    ]
  },
  "tree": {
    "全国": {
      "label": "全国",
      "anchor": "*|*|*",
      "children": ["新客", "老客"],
      "prev": 30,
      "cur": 32,
      "delta": 2,
      "level": "L1",
      "history": "2周",
      "band": "区间内",
      "prevN": 1000,
      "curN": 1200,
      "prevU": 300,
      "curU": 384,
      "prevAov": 500,
      "curAov": 550,
      "structure": 0.0,
      "within": 2,
      "con": 2
    }
  },
  "items": {}
}
```

### 5.1 `values`

- 键：`大区|新老客|渠道`；`*` 表示合计。
- 值：长度等于 `months` 的数组；每周固定两个桶；每桶固定 4 个指标。
- 页面用 `anchor` 把树节点映射回 `values` 键；`anchor` 必须存在（builder 会补零）。

### 5.2 `tree`

默认 16 个节点：

```text
全国
├─ 新客
│  ├─ 新客／公域
│  │  ├─ 新客／公域／渠道A
│  │  ├─ 新客／公域／渠道B
│  │  ├─ 新客／公域／渠道C
│  │  ├─ 新客／公域／渠道D
│  │  └─ 新客／公域／其他
│  ├─ 新客／私域
│  ├─ 新客／老带新
│  └─ 新客／其他
└─ 老客
   ├─ 老客／一区大区
   ├─ 老客／二区大区
   ├─ 老客／三区大区
   └─ 老客／四区大区
```

- 路径分隔符必须是全角 `／`，页面按它拆层级展示。
- `children` 存完整路径，不是短标签。
- 叶子节点没有子节点；不要为 `私域` / `老带新` 再补同名子节点。
- prev 和 cur 按百分数存储，例如 32 表示 32%。delta 为百分点差。
- `level`、`history`、`band` 的算法见 §6；浏览器会用 `values` 重算，模型里写错会报错。
- `structure` / `within` / `con` 保留给逐层明细；页面贡献条和净贡献列以运行时重算的「相对上级」结果为准。

### 5.3 `items`

```json
{
  "*|*|*": {
    "n": [1000, 1200],
    "u": [300, 384],
    "original": [
      [["组合A", 120, 118, 55, 52, -0.31]],
      [["组合B", 90, 95, 40, 44, 0.18]]
    ],
    "destination": [
      [["品项A", 32, 30, -0.12]],
      [["品项B", 18, 22, 0.20]]
    ],
    "topRoutes": {
      "组合A": [
        [["品项B", 12], ["品项C", 8]],
        [["品项B", 15], ["品项C", 7]]
      ]
    }
  }
}
```

- `n`、`u` 保存有原单核销及升单人次；`scopeN`、`scopeU` 保存相同筛选下两期全部核销及升单人次。
- `original`：`[净贡献下降 TOP10, 净贡献上升 TOP10]`，行格式 `[组合, 上期人次, 本期人次, 上期升单, 本期升单, 净贡献 pp]`；净贡献按 §3.4 的居中两周公式计算，迁移旧 `items` 时 builder 会重算并重排。
- `destination`：`[下降 TOP10, 上升 TOP10]`，行格式 `[品项, 上期命中, 本期命中, pp 变化]`。
- `topRoutes`：每个上榜组合两条路径榜，顺序与 `original` 一致；每条最多 3 个 `[品项, 命中人次]`。

## 6. 计算口径

### 6.1 双效分解（居中两周）

```text
w0 = 上期节点人次 / 上期上级人次
w1 = 本期节点人次 / 本期上级人次
r0 = 上期节点升单率（%）
r1 = 本期节点升单率（%）
baseline = (上期上级升单率 + 本期上级升单率) / 2

结构 = (w1 - w0) × ((r0 + r1) / 2 - baseline)
自身率 = ((w0 + w1) / 2) × (r1 - r0)
净贡献 = 结构 + 自身率
```

- 「对上级的贡献」以直接父级为分母；「对全国的净贡献」以 `*|*|*` 为分母。
- 品项榜的原单组合净贡献也使用同一公式：父级为当前范围全部核销人次（含无原单），子级为原单组合。
- 父级贡献不等于子级贡献相加；父子层级不可重复相加。
- 页面里的渠道/区域贡献表使用同一公式在运行时重算；`tree` 中的贡献字段不是唯一来源。

### 6.2 定级

```text
相对变化 = |本期率 - 上期率| / |上期率|
相对变化 ≤ 5%                       → L1
相对变化 > 5% 且核销收入变化 > 3%   → L3
其余                               → L2
```

收入变化使用 `income`（核销收入），不是 `up_income`。

### 6.3 持续周数与基线带

- `history`：从最近一周开始，向前数连续同向变化的周数；首周固定为 `1周`。
- `band`：本期率对比之前 8 周（不含本期）的最小/最大值；低于最小值 `低于基线`，高于最大值 `高于基线`，否则 `区间内`。

## 7. 命令

### 7.1 从周表构建

```bash
python scripts/build_dashboard_model.py \
  --weekly-csv data/dashboard-weekly.csv \
  --config data/dashboard-config.json \
  --out build/model.json
```

### 7.2 带品项三表

```bash
python scripts/build_dashboard_model.py \
  --weekly-csv data/dashboard-weekly.csv \
  --item-origin-csv data/item_origin.csv \
  --item-destination-csv data/item_destination.csv \
  --item-routes-csv data/item_routes.csv \
  --config data/dashboard-config.json \
  --out build/model.json
```

### 7.3 迁移既有看板

已有 `mx-data` JSON（含 `months` / `values`）时，可跳过周表直接复用：

```bash
python scripts/build_dashboard_model.py \
  --values-json old-mx-data.json \
  --items-json old-mx-item-data.json \
  --out build/model.json \
  --before W48 --after W49
```

已有 `tree-data` 需要原样保留时加 `--tree-json old-tree.json`；否则按默认结构重算。

### 7.4 渲染与验收

```bash
python scripts/render_dashboard.py --model build/model.json --out out/W50-dashboard.html
python scripts/validate_dashboard.py --html out/W50-dashboard.html
python scripts/validate_dashboard.py --html out/W50-dashboard.html --browser --screenshot-dir out/screens
```

`--browser` 需要 Python Playwright 与 Chromium；未安装时只用静态校验，不阻塞交付。静态校验同时覆盖 §11 的**最终交付模板能力检查**（下载按钮、导出函数、筛选、表头对齐读取），能力缺失会直接报 `ERROR`，不静默降级。

## 8. 验收清单

### 8.1 数据

- [ ] 全国本期核销人次 > 0；与源表 / 上周播报对得上。
- [ ] 各周人次、升单人次、收入相加后等于全国总量（误差 < 0.5%）。
- [ ] 树 16 个节点齐全；`prev` / `cur` / `delta` 与 `values` 重算一致。
- [ ] `level` / `history` / `band` 通过校验器；定级与人工判断一致。
- [ ] 整体率与两桶合并的 SQL 结果一致；分组率各自对账。
- [ ] 品项榜单方向正确：净贡献按居中枢中公式重算，为负才进下降榜，正才进上升榜。
- [ ] 小样本节点在正文中标注「参考区 / 样本不足」，不进入结论。

### 8.2 HTML

- [ ] 无 `__TREE_DATA__` 等未替换占位符；浏览器正文无 `${...}` 模板占位符残留。
- [ ] 无外链脚本、样式、字体或图片；断网可打开。
- [ ] 两屏（全国解读 / 组合细察）可切换，无 03 区域；大区筛选下拉与清除筛选按钮可用；历史 `screen=region` 链接自动落到组合细察。
- [ ] 折线图 / 柱图数据标签可见，未被裁切或互相遮挡；混合轴折线悬浮柱形上方。
- [ ] 正负值统一正绿负红、加粗（自身变化 pp、对全国净贡献、客单环比、结构 pp / 自身率 pp）；下钻表与一级渠道明细格式一致。
- [ ] 每个图表、分层指标表、大区 / 一级渠道 / 二级渠道下钻表、4 个品项榜都有无边框云端下载图标（主题绿、20×20）。
- [ ] 图表导出 PNG 含标题、副标题（单位 / 环比）与图例，配色 / 标签描边与页面一致。
- [ ] 表格导出 PNG 与页面表格原样一致（只少下载按钮）：表头对齐按页面 `text-align`、`thead` 浅灰背景、净贡献进度条、合计徽章、表头小字、多行 TOP3 完整。
- [ ] 表格在窄屏内横向滚动，不撑破页面。
- [ ] 来源与取数对账卡展示 `sourceNotes`。
- [ ] 标题、周期标签、对比周与实际交付周一致。

### 8.3 口径与文案

- [ ] 首段结论与页面数字一致，方向词（上升 / 下降）与 `delta` 符号一致。
- [ ] 「对上级贡献」与「对全国净贡献」分开表述，不混用分母。
- [ ] 页面上的「净贡献」单位是 pp，不是百分比变化率。
- [ ] 周报正文不引用未展示的品项 / 门店结论。

## 9. 周表导出 SQL 骨架

按最细粒度导出，**不要** `GROUPING SETS` 生成合计：

```sql
SELECT
  executed_week AS week,
  area_name AS area,
  is_new AS cohort,
  channel1,
  channel2,
  CASE WHEN is_original = 1 THEN '有原单' ELSE '无原单' END AS bucket,
  COUNT(DISTINCT visit_id) AS visits,
  COUNT(DISTINCT CASE WHEN is_up = 1 THEN visit_id END) AS up_visits,
  SUM(line_revenue) AS income,
  SUM(CASE WHEN is_up = 1 THEN line_revenue ELSE 0 END) AS up_income
FROM your_verify_table
WHERE dp = 'T-1'
  AND executed_week BETWEEN 'W38' AND 'W49'
GROUP BY executed_week, area_name, is_new, channel1, channel2, is_original
```

如果源表只能导出「新老客 × 渠道」或「大区 × 新老客」其中一种交叉，按实际粒度导出即可；缺失维度留空，builder 会向上展开。不要为了凑 16 个节点复制行。

品项三表在 `sql-extraction.md` 的品项段基础上，把 `week / area / cohort / channel1 / channel2` 一并 `GROUP BY` 即可；字段名按 §3 映射。

## 10. 常见错误

| 现象 | 原因 | 处理 |
|---|---|---|
| 全国人次翻倍 | 输入同时含明细行和合计行 | 只保留最细切片，删掉合计 |
| 树节点报 anchor 缺失 | 渠道映射不一致 | 检查 `公域-其他` 与 `values` 键 `公域/公域-其他` |
| 页面层级错乱 | 树路径用了半角 `/` | 统一改成全角 `／` |
| 私域下多出同名子节点 | 没有跳过 `sub == first` | 用 builder 默认结构，不手写 tree |
| 定级为 L2 但应为 L3 | 用了 `up_income` 判断 | 改用 `income` 核销收入 |
| 趋势图横轴缺周 | 周标签排序按字符串 | 用 `W38…W49` 自然序，builder 已按数字排序 |
| 品项榜为空 | 只给了周表，没给三表 | 补三表，或接受「未提供品项级导出」提示 |
| 页面打开空白 | JSON 含未转义 `</script>` | 让 `render_dashboard.py` 注入，不手改 HTML |
| 发飞书后样式丢失 | 把 HTML 当文档正文粘贴 | 以 HTML 文件附件交付；如需摘要只写简短文字，不另生成 Markdown 周报 |
| 校验器报 `final delivery template lost capability` | 模板被替换成旧版 / 手工删了导出函数 | 恢复 `assets/dashboard-template.html` 的 W51 定稿版本后重渲染 |
| 表格导出一片空白或文字错位 | 表头对齐写死、或改用了 DOM 快照导出 | 按 §11.4 读页面 `text-align`，保持自绘 SVG 路径 |
| 点击表格下载无反应 | SVG 里字体族含双引号提前闭合 style 属性，或 CSS 带 `url()` 导致 canvas 污染 | 转义字体族字符串、导出前剥离 `url()` 引用 |

## 11. 最终交付模板规范（2026-12-21 正式版）

### 11.1 冻结资产与地位

- `assets/dashboard-template.html` 是**唯一版式来源，也是最终交付模板**；含 8 个占位符（`__DASHBOARD_META__` / `__TREE_DATA__` / `__MX_DATA__` / `__MX_ITEM_DATA__` / `__PAGE_TITLE__` / `__TITLE__` / `__SUBTITLE__` / `__SOURCE_NOTES__`），由 `render_dashboard.py` 注入，不手改成品 HTML。
- 新一期用 §11.7 重新构建包含全部周期的模型，重渲染即得同款看板；不要重新设计版式、不要补写交互、不要回退到 W49 版式。
- 改版式必须走「改冻结模板 → 重渲染 → 更新本节与 `validate_dashboard.py` 能力检查 → 校验 + 浏览器实测导出」，改文案不动版式。

### 11.2 冻结能力清单

| 类别 | 规范 |
|---|---|
| 屏结构 | 两屏：全国解读 / 组合细察；无 03 区域；历史 `screen=region` 自动落回组合细察 |
| 筛选 | 组合细察含大区下拉（全国 / 一区 / 二区 / 三区 / 四区，`tri-area`）＋ 清除筛选按钮（`data-clear` / `clearKey()`） |
| 图表 | 折线 / 柱 / 桥 / 混合轴；混合图左轴按 `value / share * 100` 自适应并向上取整到 500 倍数，折线悬浮柱形上方；KPI 卡片弹层近 12 周趋势 |
| 数字格式 | `signedTd()` 统一正绿负红、字重 700；覆盖自身变化 pp、对全国净贡献、客单环比、展开后的结构 pp / 自身率 pp |
| 下钻表 | 二级渠道下钻复用一级渠道明细的表头 / 行 / 净贡献单元格格式 |
| 下载按钮 | `.mx-dl`：无边框（`border:0`）、透明底、云端下载 SVG 图标（云朵＋向下箭头）、主题绿 `var(--accent)` = `#0E7C63`、20×20、纯图标无文字、悬停浅绿底＋轻微上浮 |
| 覆盖对象 | 8 个图表（`addChartDownloadButtons`）、分层指标表（`addLayerDownloadButton`）、大区 / 一级渠道贡献明细、二级渠道下钻、原单品项与升单去向 4 个榜单（`addTableDownloadButtons`）；KPI 弹层趋势图也有 |

### 11.3 导出规范

- **图表导出** `exportChartPng()`：把图表 SVG、标题、副标题（单位 / 环比）、图例合成一张 SVG 再转 PNG；用 `inlineSvgStyles()` / `collectExportCss()` 读取页面计算样式，分层区域的图表按当前实际样式导出，所见即所得。
- **表格导出** `tableToSvg()` → `saveSvgPng()`（`exportTablePng` / `exportLayerTablePng`）：按页面当前表格状态导出，切换标签页、展开末级分组 / 贡献分项后，导出的行列随之变化；点击按钮不得误触发展开 / 收起（`stopPropagation`）。
- 文件名取标题，非法字符 `[\\/:*?"<>|]` 替换为下划线。

### 11.4 表格导出的样式还原规则（不可简化）

下载的 PNG 必须与页面表格**一致，只少下载按钮**：

1. 对齐按页面真实 `getComputedStyle(th).textAlign` / `getComputedStyle(td).textAlign` 决定：居中用 `text-anchor=middle`、右对齐 `end`、左对齐 `start`；禁止把「除首列外一律右对齐」写死（品项榜「排名」居中、「升单去向 TOP3」左对齐）。
2. 表头背景从 `thead` 取计算样式（`#F3F6F9` 浅灰），画成整块背景＋淡灰分隔线，不要给每个表头格画四边框。
3. 表头主文字＋`small` 副标题（如 `W49 → W50`）按同一对齐方式绘制。
4. 净贡献列还原 `.net-meter` 进度条（轨道色 / 填充色 / 宽度 / 数值色与字重）、`.net-total` 合计徽章、行斑马纹与首列层级缩进。
5. 单元格颜色 / 字重取 `getComputedStyle`，保留红绿正负值加粗；多行「升单去向 TOP3」逐行绘制，不截断、不重复文本。

### 11.5 技术约束（踩过的坑）

- **不能改用 `foreignObject` / DOM 快照导出**：Chrome 对含 DOM 的 SVG 强制污染 canvas，`toBlob` 失败；模板里遗留的 `domToPng()` 不得被调用，校验器会检查。
- 字体族字符串含双引号时会把 SVG `style` 属性提前闭合，导致图片空白；需转义后再写入。
- CSS 里的 `url()`（data 背景图）会触发画布污染，导出前从收集到的样式里剥离。
- 预览环境可能注入 `data-page-node-id` 等属性，交付前清除，不改动版式与数据。

### 11.6 能力校验

`validate_dashboard.py::validate_delivery_template()` 静态检查以下标记，缺失即 `ERROR`（不允许静默回退）：`makeDownloadButton`、`exportChartPng`、`saveSvgPng`、`tableToSvg`、`exportTablePng`、`exportLayerTablePng`、`addChartDownloadButtons`、`addTableDownloadButtons`、`addLayerDownloadButton`、`collectExportCss`、`inlineSvgStyles`、`clearKey`、`signedTd`、`data-clear`、`tri-area`、`net-total`、`alignPos(`、`getComputedStyle(th).textAlign`、`--accent:#0E7C63`；并校验 `.mx-dl` 保持无边框、`domToPng` 未被调用。

浏览器实测导出为可选但推荐的验收：用本机 Chrome headless（CDP）真实点击按钮，检查下载 PNG 含标题 / 图例 / 表头对齐 / 进度条，并确认无控制台异常。

### 11.7 正式交付流程（覆盖前文单周演示命令）

- 执行 SKILL.md 四条命令。取最近 13 个完整周和 13 个自然月（含当前月），首期只供环比，展示 12 周、12 月。跨年按实际日期排序。每期目录含 base.csv、origin.csv、destination.csv、routes.csv。固定 DP 与核销截止日，按人次核验分桶及品项。以同级 query-adapter 配置只读访问，不打包凭据。--check-only 只检查日期与查询，不联网。
- 输出 model.json：默认最新完整周 + periodLabels + periodPack（其他 23 期 gzip/base64）。每期取截至该期最多 12 期趋势。未满月对比上月整月、标截止日，不折算天数。默认标题全国升单率播报，不带版本字样。右侧切换及筛选、页内缓存、短年月轴及防遮挡、升单率趋势与变化等高。
- 周月统一：结构＝占比差 ×（本组两期平均升单率－对照范围两期平均升单率）；自身＝两期平均占比 × 组内率差；净贡献＝两者之和。对两期做简单平均。新增、退出组沿用可用期率，缺席期占比为零。一级、二级按当前筛选口径，只有选中公域才以公域为分母；不能重复相加。
- 异动总结为单段无跳转，仅写首要影响；五维标题下薄荷底提示先结论后证据。渠道补公域内绝对影响最大的二级渠道；区域与品项小样本保留排名并提示。原单提示与 TOP10 同用当前全范围，升单去向命中率仍按有原单核销人次计算。
- 各期从 values 两桶合并取 scopeN、scopeU。对完整原单组合计算两期简单平均居中贡献，保留十位小数排序，绝对值不足 0.005pp 不上榜；并列按名称稳定排序。上下拉提示分别与对应榜首名称和贡献一致。TOP10 只加上榜项；全部原单组合加无原单组贡献才等于整体变化。
- 摘要首项用带符号两位小数 pp，正绿负红。原单拆解写单组净贡献，比较该组结构与自身率贡献绝对值择主因。原单品项只写品项名称和带符号贡献；其余维度沿用原短句，不列补回。
- 交付前校验 24 期，实测周月切换、筛选、上下拉、导出。仅明确授权才单独发布，不把业务数据或分享链接固化到技能。旧单期脚本可用于口径诊断，不得绕过多期构建。
