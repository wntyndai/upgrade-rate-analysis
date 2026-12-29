#!/usr/bin/env python3
"""Validate a rendered upsale-rate dashboard HTML.

Static checks are standard-library only and catch the failures that make the
page unusable: unresolved placeholders, missing data blocks, broken tree
topology, stale rates/levels, malformed item tables and external dependencies.

Use --browser for an optional Playwright smoke test of the exposed screens.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from urllib.parse import quote

FULLWIDTH_SEP = "／"
REQUIRED_META = ("title", "pageTitle", "beforeLabel", "afterLabel")
PLACEHOLDERS = (
    "__DASHBOARD_META__",
    "__TREE_DATA__",
    "__MX_DATA__",
    "__MX_ITEM_DATA__",
    "__PAGE_TITLE__",
    "__TITLE__",
    "__SUBTITLE__",
    "__SOURCE_NOTES__",
)
LEVELS = {"L1", "L2", "L3"}
BANDS = {"低于基线", "高于基线", "区间内"}

# W51 定稿最终交付模板的冻结能力：这些标记缺失即视为版式/交互回退，
# 不允许新一期看板静默丢失下载、导出、筛选或原样表格渲染能力。
DELIVERY_TEMPLATE_MARKERS = (
    ("function makeDownloadButton", "download button factory"),
    ("function exportChartPng", "chart PNG export"),
    ("function saveSvgPng", "PNG writer"),
    ("function tableToSvg", "table renderer for export"),
    ("function exportTablePng", "table PNG export"),
    ("function exportLayerTablePng", "layered table PNG export"),
    ("function addChartDownloadButtons", "chart download buttons"),
    ("function addTableDownloadButtons", "table download buttons"),
    ("function addLayerDownloadButton", "layered table download button"),
    ("function collectExportCss", "computed-style CSS collector"),
    ("function inlineSvgStyles", "computed-style SVG inliner"),
    ("function clearKey", "clear-filter handler"),
    ("const signedTd=", "signed value colors"),
    ("data-clear", "clear-filter control"),
    ("tri-area", "region filter"),
    ("net-total", "item board total badge"),
    ("alignPos(", "text-align aware table export"),
    ("getComputedStyle(th).textAlign", "header alignment read from page"),
    ("--accent:#0E7C63", "theme accent color"),
)
DEFAULT_REGIONS = ["一区", "二区", "三区", "四区"]
DEFAULT_CHILDREN = {
    "公域": ["渠道A", "渠道B", "渠道C", "渠道D", "公域-其他"],
    "私域": ["私域"],
    "老带新": ["老带新"],
    "其他": [],
}


def is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def close(a, b, tolerance=1e-6) -> bool:
    if a is None or b is None:
        return a is None and b is None
    return is_number(a) and is_number(b) and math.isclose(a, b, rel_tol=0.0, abs_tol=tolerance)


def block(html: str, block_id: str, errors: list[str]):
    pattern = re.compile(
        r'<script\b[^>]*\bid=["\']%s["\'][^>]*>(.*?)</script>' % re.escape(block_id),
        re.S | re.I,
    )
    match = pattern.search(html)
    if not match:
        errors.append(f"missing script block #{block_id}")
        return None
    try:
        return json.loads(match.group(1))
    except json.JSONDecodeError as exc:
        errors.append(f"script block #{block_id} is not valid JSON: {exc}")
        return None


def week_total(week) -> list[float]:
    return [week[0][i] + week[1][i] for i in range(4)]


def node_rows(series, index: int) -> list[float]:
    return week_total(series[index])


def rate_of(row) -> float | None:
    return 100.0 * row[1] / row[0] if row and row[0] else None


def level_of(prev_rate, cur_rate, prev_rev, cur_rev) -> str:
    if prev_rate in (None, 0) or cur_rate is None:
        return "L1"
    relative = abs(cur_rate - prev_rate) / abs(prev_rate)
    if relative <= 0.05:
        return "L1"
    if prev_rev and abs(cur_rev - prev_rev) / abs(prev_rev) > 0.03:
        return "L3"
    return "L2"


def history_of(series) -> str:
    rates = [rate_of(node_rows(series, i)) for i in range(len(series))]
    valid = [(i, value) for i, value in enumerate(rates) if value is not None]
    if len(valid) < 2:
        return "1周"
    direction = valid[-1][1] - valid[-2][1]
    if abs(direction) < 1e-12:
        return "1周"
    sign = 1 if direction > 0 else -1
    count = 1
    cursor = len(valid) - 2
    while cursor > 0:
        if (valid[cursor][1] - valid[cursor - 1][1]) * sign > 1e-12:
            count += 1
            cursor -= 1
        else:
            break
    return f"{count}周"


def band_of(series) -> str:
    rates = [rate_of(node_rows(series, i)) for i in range(len(series))]
    current = rates[-1]
    prior = [value for value in rates[-9:-1] if value is not None]
    if current is None or not prior:
        return "区间内"
    if current < min(prior) - 1e-9:
        return "低于基线"
    if current > max(prior) + 1e-9:
        return "高于基线"
    return "区间内"


def expected_paths(meta: dict) -> set[str]:
    regions = meta.get("regions") or DEFAULT_REGIONS
    cohorts = meta.get("cohorts") or ["新客", "老客"]
    children = meta.get("children") or DEFAULT_CHILDREN
    paths = {"全国"}
    for cohort in cohorts:
        paths.add(cohort)
        if cohort == "新客" and isinstance(children, dict):
            for first, subs in children.items():
                first_path = f"{cohort}{FULLWIDTH_SEP}{first}"
                paths.add(first_path)
                for sub in subs or []:
                    if sub == first:
                        continue
                    path_sub = "其他" if sub == "公域-其他" else sub
                    paths.add(f"{first_path}{FULLWIDTH_SEP}{path_sub}")
        else:
            for region in regions:
                paths.add(f"{cohort}{FULLWIDTH_SEP}{region}大区")
    return paths


def validate_meta(meta, errors: list[str], warnings: list[str]) -> None:
    if not isinstance(meta, dict):
        errors.append("dashboard-meta must be an object")
        return
    for key in REQUIRED_META:
        if not isinstance(meta.get(key), str) or not meta[key].strip():
            errors.append(f"meta.{key} must be a non-empty string")
    for key in ("regions", "cohorts"):
        value = meta.get(key)
        if not isinstance(value, list) or not value or not all(isinstance(item, str) and item for item in value):
            errors.append(f"meta.{key} must be a non-empty string list")
    notes = meta.get("sourceNotes")
    if not isinstance(notes, list) or not notes or not any(str(note).strip() for note in notes):
        warnings.append("meta.sourceNotes is empty; the source card will be blank")


def validate_values(months, values, errors: list[str], warnings: list[str]) -> None:
    if not isinstance(months, list) or len(months) < 2:
        errors.append("months must be a list with at least two periods")
        return
    if not all(isinstance(month, str) and month.strip() for month in months):
        errors.append("months must contain non-empty strings")
    if len(set(months)) != len(months):
        errors.append("months contains duplicate labels")
    if not isinstance(values, dict):
        errors.append("values must be an object")
        return
    national = values.get("*|*|*")
    if not isinstance(national, list):
        errors.append("values is missing the national key *|*|*")
        return
    if len(national) != len(months):
        errors.append(f"national series has {len(national)} weeks, expected {len(months)}")
    for key, series in values.items():
        if not isinstance(series, list):
            errors.append(f"values[{key!r}] is not a week list")
            continue
        if len(series) != len(months):
            errors.append(f"values[{key!r}] has {len(series)} weeks, expected {len(months)}")
            continue
        for week_index, week in enumerate(series):
            if not isinstance(week, list) or len(week) != 2:
                errors.append(f"values[{key!r}][{week_index}] must contain two buckets")
                continue
            for bucket_index, bucket in enumerate(week):
                if not isinstance(bucket, list) or len(bucket) != 4:
                    errors.append(
                        f"values[{key!r}][{week_index}][{bucket_index}] must have 4 metrics"
                    )
                    continue
                if not all(is_number(value) for value in bucket):
                    errors.append(
                        f"values[{key!r}][{week_index}][{bucket_index}] has a non-numeric metric"
                    )
                elif bucket[0] < 0 or bucket[1] < 0 or bucket[2] < 0 or bucket[3] < 0:
                    errors.append(
                        f"values[{key!r}][{week_index}][{bucket_index}] has a negative metric"
                    )
                elif bucket[1] > bucket[0] + 1e-9:
                    warnings.append(
                        f"values[{key!r}][{week_index}][{bucket_index}] up_visits exceeds visits"
                    )
    latest = node_rows(national, len(national) - 1)
    if latest[0] <= 0:
        errors.append("national latest visits must be positive")


def validate_tree(tree, meta, values, months, errors: list[str], warnings: list[str]) -> None:
    if not isinstance(tree, dict):
        errors.append("tree must be an object")
        return
    if "全国" not in tree:
        errors.append("tree is missing 全国")
        return
    expected = expected_paths(meta if isinstance(meta, dict) else {})
    missing = sorted(expected - set(tree))
    extra = sorted(set(tree) - expected)
    if missing:
        errors.append("tree is missing nodes: " + "、".join(missing))
    if extra:
        warnings.append("tree has extra nodes: " + "、".join(extra))

    parents = {}
    for path, node in tree.items():
        if not isinstance(node, dict):
            errors.append(f"tree[{path!r}] must be an object")
            continue
        for key in ("label", "anchor", "children", "level", "history", "band"):
            if key not in node:
                errors.append(f"tree[{path!r}] is missing {key}")
        if not isinstance(node.get("children"), list):
            errors.append(f"tree[{path!r}].children must be a list")
            continue
        for child in node["children"]:
            if child not in tree:
                errors.append(f"tree[{path!r}] references missing child {child!r}")
                continue
            if child in parents:
                errors.append(f"tree child {child!r} has multiple parents")
            parents[child] = path
    if parents.get("全国"):
        errors.append("tree root 全国 must not have a parent")

    for path, parent in parents.items():
        if parent == "全国":
            continue
        if not path.startswith(parent + FULLWIDTH_SEP):
            errors.append(f"tree path {path!r} does not nest under parent {parent!r}")

    seen = set()
    stack = ["全国"]
    while stack:
        path = stack.pop()
        if path in seen:
            errors.append(f"tree contains a cycle at {path!r}")
            break
        seen.add(path)
        node = tree.get(path)
        if isinstance(node, dict) and isinstance(node.get("children"), list):
            stack.extend(child for child in node["children"] if child in tree)
    unreachable = set(tree) - seen
    if unreachable:
        errors.append("tree has unreachable nodes: " + "、".join(sorted(unreachable)))

    for path, node in tree.items():
        if not isinstance(node, dict):
            continue
        anchor = node.get("anchor")
        if not isinstance(anchor, str) or anchor not in values:
            errors.append(f"tree[{path!r}] anchor {anchor!r} is absent from values")
            continue
        series = values[anchor]
        if len(series) != len(months):
            continue
        prev_row = node_rows(series, len(series) - 2)
        cur_row = node_rows(series, len(series) - 1)
        prev_rate, cur_rate = rate_of(prev_row), rate_of(cur_row)
        if not close(node.get("prev"), prev_rate, 5e-4):
            errors.append(f"tree[{path!r}].prev {node.get('prev')} != {prev_rate}")
        if not close(node.get("cur"), cur_rate, 5e-4):
            errors.append(f"tree[{path!r}].cur {node.get('cur')} != {cur_rate}")
        expected_delta = cur_rate - prev_rate if prev_rate is not None and cur_rate is not None else None
        if not close(node.get("delta"), expected_delta, 5e-4):
            errors.append(f"tree[{path!r}].delta {node.get('delta')} != {expected_delta}")
        expected_level = level_of(prev_rate, cur_rate, prev_row[2], cur_row[2])
        if node.get("level") != expected_level:
            errors.append(f"tree[{path!r}].level {node.get('level')!r} != {expected_level!r}")
        expected_history = history_of(series)
        if node.get("history") != expected_history:
            errors.append(f"tree[{path!r}].history {node.get('history')!r} != {expected_history!r}")
        expected_band = band_of(series)
        if node.get("band") != expected_band:
            errors.append(f"tree[{path!r}].band {node.get('band')!r} != {expected_band!r}")
        if node.get("level") not in LEVELS:
            warnings.append(f"tree[{path!r}].level {node.get('level')!r} is not L1/L2/L3")
        if node.get("band") not in BANDS:
            warnings.append(f"tree[{path!r}].band {node.get('band')!r} is not a known band")
        if cur_row[0] < 25 or prev_row[0] < 25:
            warnings.append(f"tree[{path!r}] has fewer than 25 visits in one period")


def centered_item_net(n0, u0, n1, u1, c0n, c0u, c1n, c1u) -> float | None:
    def percent(ups, visits):
        return 100.0 * ups / visits if visits > 0 else None

    scope_rate0 = percent(u0, n0)
    scope_rate1 = percent(u1, n1)
    rates = [value for value in (scope_rate0, scope_rate1) if value is not None]
    if not rates:
        return None
    baseline = sum(rates) / len(rates)
    weight0 = c0n / n0 if n0 > 0 else 0.0
    weight1 = c1n / n1 if n1 > 0 else 0.0
    rate0 = percent(c0u, c0n)
    rate1 = percent(c1u, c1n)
    if rate0 is None:
        rate0 = rate1 if rate1 is not None else 0.0
    if rate1 is None:
        rate1 = rate0
    mix = (weight1 - weight0) * ((rate0 + rate1) / 2 - baseline)
    within = ((weight0 + weight1) / 2) * (rate1 - rate0)
    return mix + within


def validate_items(items, values, errors: list[str], warnings: list[str]) -> None:
    if not isinstance(items, dict):
        errors.append("items must be an object")
        return
    if not items:
        warnings.append("items is empty; the page will show the no-item fallback")
        return
    missing_keys = [key for key in items if key not in values]
    if missing_keys:
        preview = "、".join(missing_keys[:5])
        suffix = "…" if len(missing_keys) > 5 else ""
        warnings.append(
            f"items has {len(missing_keys)} scope(s) absent from values (ignored): {preview}{suffix}"
        )
    for key, payload in items.items():
        if not isinstance(payload, dict):
            errors.append(f"items[{key!r}] must be an object")
            continue
        scope_counts = {}
        for field in ("n", "u"):
            pair = payload.get(field)
            if not isinstance(pair, list) or len(pair) != 2 or not all(is_number(value) for value in pair):
                errors.append(f"items[{key!r}].{field} must be two numbers")
            else:
                scope_counts[field] = pair
        periods=values.get(key,[])[-2:]
        if len(periods)!=2 or any(payload.get(field)!=[sum(bucket[i] for bucket in period) for period in periods] for i,field in enumerate(('scopeN','scopeU'))):
            errors.append(f"items[{key!r}] scope totals must include both buckets; rebuild model")
            continue
        original = payload.get("original")
        leaders=payload.get('scopeLeaders')
        if isinstance(original,list) and len(original)==2 and isinstance(leaders,list) and len(leaders)==2:
            for rows,lead in zip(original,reversed(leaders)):
                if bool(rows)!=bool(lead) or (rows and (rows[0][0]!=lead[0] or abs(rows[0][-1]-lead[1])>1e-7)):
                    errors.append(f"items[{key!r}] scope leader differs from TOP10")
        if not isinstance(original, list) or len(original) != 2:
            errors.append(f"items[{key!r}].original must be [down, up]")
            original = [[], []]
        combo_labels = set()
        for bucket in original:
            if not isinstance(bucket, list):
                errors.append(f"items[{key!r}].original contains a non-list bucket")
                continue
            for row in bucket:
                if not isinstance(row, list) or len(row) != 6:
                    errors.append(f"items[{key!r}].original row must have 6 fields")
                    continue
                if not isinstance(row[0], str) or not row[0].strip():
                    errors.append(f"items[{key!r}].original has an empty combo label")
                else:
                    combo_labels.add(row[0])
                if not all(is_number(value) for value in row[1:]):
                    errors.append(f"items[{key!r}].original row has a non-numeric field")
                elif "n" in scope_counts and "u" in scope_counts:
                    n0, n1 = payload["scopeN"]
                    u0, u1 = payload["scopeU"]
                    expected = centered_item_net(n0, u0, n1, u1, row[1], row[3], row[2], row[4])
                    if expected is not None and abs(row[5] - expected) > 0.01:
                        errors.append(
                            f"items[{key!r}] combo {row[0]!r} net {row[5]:.4f} "
                            f"does not match centered formula {expected:.4f}"
                        )
        destination = payload.get("destination")
        if not isinstance(destination, list) or len(destination) != 2:
            errors.append(f"items[{key!r}].destination must be [down, up]")
            destination = [[], []]
        for bucket in destination:
            if not isinstance(bucket, list):
                errors.append(f"items[{key!r}].destination contains a non-list bucket")
                continue
            for row in bucket:
                if not isinstance(row, list) or len(row) != 4:
                    errors.append(f"items[{key!r}].destination row must have 4 fields")
                    continue
                if not isinstance(row[0], str) or not row[0].strip():
                    errors.append(f"items[{key!r}].destination has an empty item label")
                if not all(is_number(value) for value in row[1:]):
                    errors.append(f"items[{key!r}].destination row has a non-numeric field")
        routes = payload.get("topRoutes")
        if routes is None:
            routes = {}
        if not isinstance(routes, dict):
            errors.append(f"items[{key!r}].topRoutes must be an object")
            continue
        for combo, pair in routes.items():
            if combo not in combo_labels:
                warnings.append(f"items[{key!r}].topRoutes combo {combo!r} is absent from original rows")
            if not isinstance(pair, list) or len(pair) != 2:
                errors.append(f"items[{key!r}].topRoutes[{combo!r}] must have two periods")
                continue
            for period in pair:
                if not isinstance(period, list) or len(period) > 3:
                    errors.append(f"items[{key!r}].topRoutes[{combo!r}] must hold at most 3 routes")
                    continue
                for route in period:
                    if not isinstance(route, list) or len(route) != 2:
                        errors.append(f"items[{key!r}].topRoutes route must be [item, hits]")
                    elif not isinstance(route[0], str) or not is_number(route[1]):
                        errors.append(f"items[{key!r}].topRoutes route has an invalid type")


def validate_html(html: str, errors: list[str], warnings: list[str]) -> None:
    for token in PLACEHOLDERS:
        if token in html:
            errors.append(f"unresolved placeholder {token}")
    if not re.search(r'<main\b[^>]*\bid=["\']mx-panel["\']', html):
        errors.append("missing #mx-panel")
    screens = set(re.findall(r'data-screen=["\'](home|combo|region)["\']', html))
    if screens != {"home", "combo"}:
        errors.append("navigation must expose exactly home/combo screens")
    if not re.search(r"\.tri-table\s*\{[^}]*overflow\s*:\s*auto", html):
        errors.append("table wrapper .tri-table must keep overflow:auto")
    if "@import" in html:
        errors.append("CSS @import is not allowed in an offline dashboard")
    for tag in re.findall(r"<(?:script|link|img|iframe)\b[^>]*>", html, re.I):
        urls = re.findall(r'\b(?:src|href)\s*=\s*["\']([^"\']+)', tag, re.I)
        for url in urls:
            if url.startswith(("data:", "#")):
                continue
            errors.append(f"external resource is not allowed: {tag[:120]}")
            break
    title = re.search(r"<title>(.*?)</title>", html, re.S | re.I)
    if not title or not title.group(1).strip():
        errors.append("<title> is empty")
    if 'id="dashboard-source"' not in html:
        warnings.append("source card #dashboard-source is missing")


def validate_delivery_template(html: str, errors: list[str], warnings: list[str]) -> None:
    """Protect the W51 final delivery template from silent style/interaction regressions."""
    for marker in ('${top.name}组贡献 ${signed(top.net)}pp，主要来自${driver}', '原单品项「${esc(item[0])}」贡献 ${signed(item[1])}pp', '升单率 ${signed(delta)}pp 至', 'isDestination?entry.n:entry.scopeN', 'color:#D93025!important'):
        if html.count(marker)<2:
            errors.append(f"weekly/monthly template regression: {marker}")
    for marker, label in DELIVERY_TEMPLATE_MARKERS:
        if marker not in html:
            errors.append(f"final delivery template lost capability: {label} ({marker})")
    button_rule = re.search(r"\.mx-dl\{(.*?)\}", html, re.S)
    if not button_rule:
        errors.append("final delivery template lost .mx-dl button rule")
    elif not re.search(r"border\s*:\s*0", button_rule.group(1)):
        errors.append(".mx-dl download button must stay borderless")
    # Chrome taints the canvas for SVG with foreignObject, so the self-drawn SVG
    # export path is mandatory. The unused legacy domToPng() definition may stay.
    if html.count("domToPng(") > 1:
        errors.append(
            "table export must not call domToPng (foreignObject taints canvas in Chrome); "
            "keep the self-drawn SVG export path"
        )


def browser_check(path: Path, meta: dict, screenshot_dir: Path | None, errors: list[str], warnings: list[str]) -> None:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        errors.append("--browser requested but Python Playwright is not installed")
        return
    regions = (meta or {}).get("regions") or DEFAULT_REGIONS
    routes = [
        ("home", "#screen=home"),
        ("combo", "#analysis=%s&screen=combo" % quote("*|*|*", safe="")),
    ]
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page(viewport={"width": 1440, "height": 1000})
            page_errors = []
            page.on("pageerror", lambda exc: page_errors.append(str(exc)))
            page.on("console", lambda msg: page_errors.append(msg.text) if msg.type == "error" else None)
            for screen, fragment in routes:
                page_errors.clear()
                page.goto(path.resolve().as_uri() + fragment, wait_until="load")
                page.wait_for_timeout(350)
                state = page.evaluate(
                    """() => ({
                      active: document.querySelector('[data-screen].on')?.dataset.screen ?? '',
                      filters: document.querySelectorAll('#mx-panel .tri-filter select').length,
                      triggers: document.querySelectorAll('#mx-panel .tri-filter .tri-select-trigger').length,
                      rows: document.querySelectorAll('#mx-panel .tri-table tbody tr').length,
                      mini: document.querySelectorAll('#mx-panel .tri-mini').length,
                      stats: document.querySelectorAll('#mx-panel .mx-stat').length,
                      placeholders: (document.body.innerText.match(/\\$\\{/g) ?? []).length,
                      overflow: document.documentElement.scrollWidth >
                                document.documentElement.clientWidth + 2,
                    })"""
                )
                if state["active"] != screen:
                    errors.append(f"browser[{screen}]: nav active screen is {state['active']!r}")
                if state["overflow"]:
                    errors.append(f"browser[{screen}]: document overflows horizontally")
                if state["placeholders"]:
                    errors.append(f"browser[{screen}]: {state['placeholders']} unresolved ${{...}} placeholder(s) visible")
                if state["filters"] and state["triggers"] != state["filters"]:
                    errors.append(
                        f"browser[{screen}]: dropdown triggers {state['triggers']} != selects {state['filters']}"
                    )
                if screen == "home" and state["rows"] < 1:
                    errors.append("browser[home]: layered table is empty")
                if screen == "combo" and (state["filters"] < 2 or state["rows"] < 1):
                    errors.append("browser[combo]: filters or contribution tables are empty")
                if page_errors:
                    errors.append(f"browser[{screen}]: " + " | ".join(page_errors[:3]))
                if screenshot_dir:
                    screenshot_dir.mkdir(parents=True, exist_ok=True)
                    page.screenshot(path=str(screenshot_dir / f"{screen}.png"), full_page=True)
            browser.close()
    except Exception as exc:  # browser binary missing, launch failure, timeout
        errors.append(f"browser check failed to run: {exc}")


def validate_periods(html, meta, errors, warnings):
    import gzip, base64
    for marker in ('report-period','DecompressionStream','scopeLeaders','公域下钻：','主要下拉','dimension-note','两期平均占比',".key,'subchannels',key)",'const centered=volume===0&&factor===100'):
        if marker not in html:errors.append('missing approved dashboard behavior: '+marker)
    if 'centered=weekly&&' in html or '沿用本月报口径' in html:errors.append('old monthly formula')
    def read(name):return json.JSONDecoder().raw_decode(html.split(name,1)[1])[0]
    try:
        labels=read('id=x=>document.getElementById(x),labels=')
        pack=read('packed=');default=meta['afterLabel']
        if len(labels)!=24 or len([k for k in labels if k.startswith('W')])!=12 or set(pack)!=set(labels)-{default}:raise ValueError('expected 12 weekly + 12 monthly periods')
        for k,data in pack.items():
            model=json.loads(gzip.decompress(base64.b64decode(data,validate=True)));m=model['meta'];weeks=model['months'];values=model['values'];tree=model['tree'];items=model['items'];err=[];warn=[]
            if weeks[-2:]!=[m['beforeLabel'],k] or m['afterLabel']!=k or m['weekly']!=k.startswith('W'):raise ValueError(k+' label mismatch')
            if not m['weekly']:
                for node in tree.values():node['history']=node['history'].replace('月','周')
            validate_values(weeks,values,err,warn);validate_tree(tree,m,values,weeks,err,warn);validate_items(items,values,err,warn)
            if not items.get('*|*|*',{}).get('scopeLeaders'):err.append('missing national leaders')
            for entry in items.values():
                for row in entry.get('scopeLeaders',[]):
                    if row and abs(row[1]-row[2]-row[3])>1e-7:err.append('item contribution mismatch')
            if err:errors.append(k+': '+str(err[:2]))
        print('Period models checked: 24')
    except Exception as exc:errors.append('period validation: '+str(exc))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--html", required=True, type=Path)
    parser.add_argument("--browser", action="store_true", help="run optional Playwright smoke test")
    parser.add_argument("--screenshot-dir", type=Path)
    args = parser.parse_args()

    if not args.html.is_file():
        raise SystemExit(f"HTML not found: {args.html}")
    html = args.html.read_text(encoding="utf-8")
    errors: list[str] = []
    warnings: list[str] = []
    if args.html.stat().st_size < 50_000:
        warnings.append("HTML is smaller than 50 KB; check that the full template was used")

    validate_html(html, errors, warnings)
    validate_delivery_template(html, errors, warnings)
    meta = block(html, "dashboard-meta", errors)
    tree = block(html, "tree-data", errors)
    mx = block(html, "mx-data", errors)
    items = block(html, "mx-item-data", errors)
    block(html, "cohort-history", errors)

    months = mx.get("months") if isinstance(mx, dict) else None
    values = mx.get("values") if isinstance(mx, dict) else None
    validate_meta(meta, errors, warnings)
    if months is not None and values is not None:
        validate_values(months, values, errors, warnings)
    if (
        isinstance(tree, dict)
        and isinstance(values, dict)
        and isinstance(months, list)
        and len(months) >= 2
    ):
        validate_tree(tree, meta if isinstance(meta, dict) else {}, values, months, errors, warnings)
    if items is not None and isinstance(values, dict):
        validate_items(items, values, errors, warnings)

    validate_periods(html, meta, errors, warnings)
    if args.browser:
        browser_check(args.html, meta if isinstance(meta, dict) else {}, args.screenshot_dir, errors, warnings)

    for message in warnings:
        print("WARN: " + message)
    for message in errors:
        print("ERROR: " + message)
    if errors:
        print(f"FAILED: {len(errors)} error(s), {len(warnings)} warning(s)")
        raise SystemExit(1)
    tree_count = len(tree) if isinstance(tree, dict) else 0
    item_count = len(items) if isinstance(items, dict) else 0
    value_count = len(values) if isinstance(values, dict) else 0
    print(
        f"OK: {args.html.name} | weeks={len(months) if isinstance(months, list) else 0} "
        f"values={value_count} tree={tree_count} items={item_count} warnings={len(warnings)}"
    )


if __name__ == "__main__":
    main()
