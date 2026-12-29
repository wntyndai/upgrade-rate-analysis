# 升单率异动分析

按周或月查看升单率，并把变化拆成客群、渠道、区域的占比变化和各组自身升单率变化。看板支持从全国概览下钻到原单组合与升单去向，并可导出 PNG。

[下载 Skill](https://github.com/wntyndai/upgrade-rate-analysis/raw/refs/heads/main/upgrade-rate-analysis.skill) · [下载离线看板](https://github.com/wntyndai/upgrade-rate-analysis/raw/refs/heads/main/examples/W50-demo.html) · [阅读使用说明](upgrade-rate-analysis/SKILL.md)

![W50 合成数据看板预览](examples/preview.png)

## 试用看板

将 HTML 下载到本地，使用近期版本的 Chrome 或 Edge 打开。默认展示 W50 对比 W49，可切换 12 周与 12 个月。末月只统计至示例截止日，比较对象为上月整月。

演示使用固定随机种子生成的模拟核销记录。所有人次、收入、升单率、渠道和品项均为虚构。周与月从同一批模拟日记录汇总，不能据此推断实际经营表现。

在仓库根目录使用 Python 3.9 或更高版本即可离线重建演示。以下步骤只使用标准库。

```bash
python examples/build_demo.py
python upgrade-rate-analysis/scripts/validate_dashboard.py --html examples/W50-demo.html
```

## 使用 Skill

将 `.skill` 文件导入支持该格式的客户端，或把 [upgrade-rate-analysis](upgrade-rate-analysis) 文件夹完整放入客户端的技能目录。入口为 `SKILL.md`。

- 看板的整体升单率为升单人次除以全部核销人次。不同维度分别解释同一变化，各维度的贡献不能相加。
- 如已有分期 CSV，按[看板数据契约第 11.7 节](upgrade-rate-analysis/references/dashboard-contract.md)准备每期四张表，再运行构建、渲染和校验脚本。
- 在线取数需自行映射示例库表、字段和渠道，并通过 `--runner` 指向已授权的只读适配器目录。该目录需提供 `query_runner.py`，实现 `load_env(directory)` 与 `run_query(sql, limit)`，后者返回按字段名索引的记录列表。仓库不含连接配置或凭据。
- 生成的 HTML 内嵌所有周期的数据。接入自己的数据后，请在授权范围内保存和分享。
