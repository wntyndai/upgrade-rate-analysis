#!/usr/bin/env python3
"""Build the dashboard model consumed by render_dashboard.py.

Primary input is one dashboard-grain CSV:
week, area, cohort, channel1, channel2, bucket,
visits, up_visits, income, up_income

Each row must be an additive slice. area/cohort/channel2 may be blank or *.
Bucket is 有原单 / 无原单. The builder expands every row to all ancestor keys
used by the dashboard and derives the 16-node contribution tree with the same
centered two-week formula as the page.

Item rankings are optional. Provide either --items-json (already in
mx-item-data shape) or the three item CSVs documented in
references/dashboard-contract.md.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import re
import sys
from collections import defaultdict
from pathlib import Path

WEEK_KEYS = ("week", "周次", "executed_week")
AREA_KEYS = ("area", "大区", "area_name")
COHORT_KEYS = ("cohort", "新老客", "user_type")
CHANNEL1_KEYS = ("channel1", "一级渠道", "first_channel")
CHANNEL2_KEYS = ("channel2", "二级渠道", "second_channel")
CHANNEL_KEYS = ("channel", "渠道")
BUCKET_KEYS = ("bucket", "分桶", "原单分桶", "orig_bucket")
VISIT_KEYS = ("visits", "人次", "核销人次")
UP_VISIT_KEYS = ("up_visits", "升单人次")
INCOME_KEYS = ("income", "收入", "核销收入")
UP_INCOME_KEYS = ("up_income", "升单收入")

DEFAULT_REGIONS = ["一区", "二区", "三区", "四区"]
DEFAULT_COHORTS = ["新客", "老客"]
DEFAULT_CHILDREN = {
    "公域": ["渠道A", "渠道B", "渠道C", "渠道D", "公域-其他"],
    "私域": ["私域"],
    "老带新": ["老带新"],
    "其他": [],
}
DEFAULT_PALETTE = ["#14685e", "#476586", "#457f70", "#637f94", "#807844"]


def die(message: str) -> None:
    print("ERROR: " + message, file=sys.stderr)
    raise SystemExit(2)


def pick(row: dict, keys: tuple[str, ...], default: str = "") -> str:
    for key in keys:
        if key in row and str(row[key]).strip() != "":
            return str(row[key]).strip()
    return default


def number(value: str | None) -> float:
    if value is None:
        return 0.0
    text = str(value).strip().replace(",", "").replace("，", "")
    if text in ("", "-", "—", "null", "NULL", "None"):
        return 0.0
    if text.endswith("%"):
        text = text[:-1]
    try:
        return float(text)
    except ValueError:
        die(f"not a number: {value!r}")


def clean_dim(value: str, total_aliases=("*", "", "全部", "总计", "合计")):
    value = (value or "").strip()
    return "*" if value in total_aliases else value


def clean_channel1(value: str) -> str:
    value = clean_dim(value)
    return {"公域渠道": "公域", "私域渠道": "私域"}.get(value, value)


def clean_channel2(value: str) -> str:
    value = clean_dim(value)
    if value == "其他":
        return "公域-其他"
    return value


def natural_key(value: str):
    return [int(part) if part.isdigit() else part for part in re.split(r"(\d+)", value)]


def channel_parts(row: dict, channel1: str, channel2: str) -> tuple[str, str]:
    """Return (first channel, full channel key)."""
    raw = pick(row, CHANNEL_KEYS)
    if raw and not channel1:
        if "/" in raw:
            channel1, rest = raw.split("/", 1)
            channel2 = channel2 or rest
        else:
            channel1 = raw
    channel1 = clean_channel1(channel1)
    if channel1 in ("*", ""):
        return "*", "*"
    if channel1 == "其他":
        return "其他", "其他"
    channel2 = clean_channel2(channel2)
    if channel2 in ("*", ""):
        return channel1, channel1
    if channel1 == "公域" and channel2 == "其他":
        channel2 = "公域-其他"
    return channel1, f"{channel1}/{channel2}"


def scope_keys(area: str, cohort: str, first: str, full: str) -> set[str]:
    keys = set()
    area_values = ["*"] if area == "*" else [area, "*"]
    cohort_values = ["*"] if cohort == "*" else [cohort, "*"]
    channel_values = ["*"] if full == "*" else list(dict.fromkeys([full, first, "*"]))
    for area_value in area_values:
        for cohort_value in cohort_values:
            for channel_value in channel_values:
                keys.add(f"{area_value}|{cohort_value}|{channel_value}")
    return keys


def read_weekly(path: Path) -> tuple[list[str], dict]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            die(f"{path} has no header")
        fieldnames = [name.strip() for name in reader.fieldnames]
        rows = []
        for line_no, row in enumerate(reader, start=2):
            if None in row:
                die(f"{path}:{line_no} has more fields than the header")
            row = {(key or "").strip(): (value or "").strip() for key, value in row.items()}
            if not any(row.values()):
                continue
            week = pick(row, WEEK_KEYS)
            bucket = pick(row, BUCKET_KEYS)
            if not week:
                die(f"{path}:{line_no} missing week")
            if not bucket:
                die(f"{path}:{line_no} missing bucket; use 有原单 / 无原单")
            rows.append((line_no, row))
        if not rows:
            die(f"{path} has no data rows")
    return fieldnames, dict(rows=list(rows), path=path)


def bucket_index(value: str) -> int:
    text = value.strip().lower().replace(" ", "")
    if text in ("有原单", "原单", "原单客群", "original", "with_original", "yes", "1", "true"):
        return 1
    if text in ("无原单", "无原单客群", "no_original", "without_original", "no", "0", "false"):
        return 0
    die(f"unknown bucket value: {value!r}")


def build_from_weekly(csv_path: Path, weeks_limit: int) -> tuple[list[str], dict]:
    _, payload = read_weekly(csv_path)
    weeks_seen = set()
    parsed = []
    grains = {}
    for line_no, row in payload["rows"]:
        week = pick(row, WEEK_KEYS)
        area = clean_dim(pick(row, AREA_KEYS))
        cohort = clean_dim(pick(row, COHORT_KEYS))
        first, full = channel_parts(row, pick(row, CHANNEL1_KEYS), pick(row, CHANNEL2_KEYS))
        bucket = bucket_index(pick(row, BUCKET_KEYS))
        metrics = [
            number(pick(row, VISIT_KEYS)),
            number(pick(row, UP_VISIT_KEYS)),
            number(pick(row, INCOME_KEYS)),
            number(pick(row, UP_INCOME_KEYS)),
        ]
        if any(value < 0 for value in metrics):
            die(f"{csv_path}:{line_no} has a negative metric")
        if metrics[0] < metrics[1]:
            die(f"{csv_path}:{line_no} visits < up_visits")
        grain = (week, area, cohort, first, full, bucket)
        if grain in grains:
            die(
                f"{csv_path}:{line_no} duplicates the grain at line {grains[grain]}: "
                f"{'|'.join(grain)}"
            )
        grains[grain] = line_no
        weeks_seen.add(week)
        parsed.append((week, area, cohort, first, full, bucket, metrics))

    weeks = sorted(weeks_seen, key=natural_key)
    if len(weeks) < 2:
        die("weekly CSV must contain at least two weeks")
    if weeks_limit and len(weeks) > weeks_limit:
        weeks = weeks[-weeks_limit:]
    weeks_set = set(weeks)
    index = {week: position for position, week in enumerate(weeks)}

    values = defaultdict(
        lambda: [
            [[0.0, 0.0, 0.0, 0.0], [0.0, 0.0, 0.0, 0.0]] for _ in weeks
        ]
    )
    for week, area, cohort, first, full, bucket, metrics in parsed:
        if week not in weeks_set:
            continue
        for key in scope_keys(area, cohort, first, full):
            target = values[key][index[week]][bucket]
            for metric_index, value in enumerate(metrics):
                target[metric_index] += value

    return weeks, {key: series for key, series in values.items()}


def total(series_week: list) -> list[float]:
    return [series_week[0][i] + series_week[1][i] for i in range(4)]


def rate(row: list[float]) -> float | None:
    return 100.0 * row[1] / row[0] if row and row[0] else None


def aov(row: list[float]) -> float | None:
    return row[3] / row[1] if row and row[1] else None


def effect(
    node_series: list, parent_series: list
) -> tuple[float | None, float | None, float | None]:
    if len(node_series) < 2 or len(parent_series) < 2:
        return None, None, None
    old, now = total(node_series[-2]), total(node_series[-1])
    prev, cur = total(parent_series[-2]), total(parent_series[-1])
    if not (old[0] and now[0] and prev[0] and cur[0]):
        return None, None, None
    weight0 = old[0] / prev[0]
    weight1 = now[0] / cur[0]
    value0 = old[1] / old[0] * 100
    value1 = now[1] / now[0] * 100
    base0 = prev[1] / prev[0] * 100
    base1 = cur[1] / cur[0] * 100
    baseline = (base0 + base1) / 2
    mix = (weight1 - weight0) * ((value0 + value1) / 2 - baseline)
    within = ((weight0 + weight1) / 2) * (value1 - value0)
    return mix, within, mix + within


def level_of(prev_rate: float | None, cur_rate: float | None, prev_rev: float, cur_rev: float) -> str:
    if prev_rate in (None, 0) or cur_rate is None:
        return "L1"
    relative = abs(cur_rate - prev_rate) / abs(prev_rate)
    if relative <= 0.05:
        return "L1"
    if prev_rev:
        income_change = abs(cur_rev - prev_rev) / abs(prev_rev)
        if income_change > 0.03:
            return "L3"
    return "L2"


def history_of(series: list) -> str:
    rates = [rate(total(week)) for week in series]
    valid = [(i, value) for i, value in enumerate(rates) if value is not None]
    if len(valid) < 2:
        return "1周"
    latest_i, latest = valid[-1]
    previous_i, previous = valid[-2]
    direction = latest - previous
    if abs(direction) < 1e-12:
        return "1周"
    sign = 1 if direction > 0 else -1
    count = 1
    cursor = len(valid) - 2
    while cursor > 0:
        a = valid[cursor - 1][1]
        b = valid[cursor][1]
        if (b - a) * sign > 1e-12:
            count += 1
            cursor -= 1
        else:
            break
    return f"{count}周"


def band_of(series: list) -> str:
    rates = [rate(total(week)) for week in series]
    current = rates[-1]
    prior = [value for value in rates[-9:-1] if value is not None]
    if current is None or not prior:
        return "区间内"
    if current < min(prior) - 1e-9:
        return "低于基线"
    if current > max(prior) + 1e-9:
        return "高于基线"
    return "区间内"


def node_definition(regions: list[str], cohorts: list[str], children: dict):
    paths = {}

    def add(path, key, parent, label, children_paths=None):
        paths[path] = {
            "key": key,
            "parent": parent,
            "label": label,
            "children": children_paths if children_paths is not None else [],
        }

    root = "全国"
    add(root, "*|*|*", None, "全国", list(cohorts))
    for cohort in cohorts:
        cohort_path = cohort
        cohort_key = f"*|{cohort}|*"
        cohort_children = []
        add(cohort_path, cohort_key, root, cohort)
        if cohort == "新客":
            for first, subs in children.items():
                first_path = f"{cohort}／{first}"
                first_key = f"*|{cohort}|{first}"
                first_children = []
                add(first_path, first_key, cohort_path, f"{cohort}-{first}", first_children)
                for sub in subs:
                    if sub == first:
                        continue
                    path_sub = "其他" if sub == "公域-其他" else sub
                    sub_path = f"{first_path}／{path_sub}"
                    sub_key = f"*|{cohort}|{first}/{sub}"
                    label = f"{cohort}-{sub.replace('-', '')}" if sub.startswith(first) else f"{cohort}-{sub}"
                    add(sub_path, sub_key, first_path, label)
                    first_children.append(sub_path)
                cohort_children.append(first_path)
        else:
            for region in regions:
                path = f"{cohort}／{region}大区"
                key = f"{region}|{cohort}|*"
                add(path, key, cohort_path, f"{cohort}-{region}")
                cohort_children.append(path)
        paths[cohort_path]["children"] = cohort_children
    return paths


def build_tree(values: dict, weeks: list[str], regions: list[str], cohorts: list[str], children: dict) -> dict:
    definitions = node_definition(regions, cohorts, children)
    tree = {}
    for path, definition in definitions.items():
        key = definition["key"]
        series = values.get(key)
        if series is None:
            series = [[[0.0, 0.0, 0.0, 0.0], [0.0, 0.0, 0.0, 0.0]] for _ in weeks]
            values[key] = series
        prev_row, cur_row = total(series[-2]), total(series[-1])
        prev_rate, cur_rate = rate(prev_row), rate(cur_row)
        prev_rev, cur_rev = prev_row[3], cur_row[3]
        delta = (cur_rate - prev_rate) if prev_rate is not None and cur_rate is not None else None
        if definition["parent"] is None:
            structure = 0.0
            within = delta if delta is not None else 0.0
            con = delta if delta is not None else 0.0
        else:
            # Tree contributions are all expressed against the national pool,
            # matching the layer table's "对全国净贡献" column.
            structure, within, con = effect(series, values["*|*|*"])
            structure = 0.0 if structure is None else structure
            within = 0.0 if within is None else within
            con = 0.0 if con is None else con
        tree[path] = {
            "prev": prev_rate,
            "cur": cur_rate,
            "delta": delta,
            "con": con,
            "level": level_of(prev_rate, cur_rate, prev_row[2], cur_row[2]),
            "history": history_of(series),
            "band": band_of(series),
            "curN": cur_row[0],
            "prevN": prev_row[0],
            "curU": cur_row[1],
            "prevU": prev_row[1],
            "curUpRevenue": cur_rev,
            "curAov": aov(cur_row),
            "prevUpRevenue": prev_rev,
            "prevAov": aov(prev_row),
            "label": definition["label"],
            "children": definition["children"],
            "anchor": key,
            "structure": structure,
            "within": within,
        }
    return tree


def ensure_tree_keys(values: dict, tree: dict, weeks: list[str]) -> None:
    for node in tree.values():
        if node["anchor"] not in values:
            values[node["anchor"]] = [
                [[0.0, 0.0, 0.0, 0.0], [0.0, 0.0, 0.0, 0.0]] for _ in weeks
            ]


def centered_contribution(
    scope_n0: float,
    scope_u0: float,
    scope_n1: float,
    scope_u1: float,
    child_n0: float,
    child_u0: float,
    child_n1: float,
    child_u1: float,
) -> float:
    """Centered two-week contribution, aligned with the dashboard effect()."""
    def percent(ups: float, visits: float):
        return 100.0 * ups / visits if visits > 0 else None

    scope_rate0 = percent(scope_u0, scope_n0)
    scope_rate1 = percent(scope_u1, scope_n1)
    scope_rates = [value for value in (scope_rate0, scope_rate1) if value is not None]
    baseline = sum(scope_rates) / len(scope_rates) if scope_rates else 0.0

    weight0 = child_n0 / scope_n0 if scope_n0 > 0 else 0.0
    weight1 = child_n1 / scope_n1 if scope_n1 > 0 else 0.0
    child_rate0 = percent(child_u0, child_n0)
    child_rate1 = percent(child_u1, child_n1)
    if child_rate0 is None:
        child_rate0 = child_rate1 if child_rate1 is not None else 0.0
    if child_rate1 is None:
        child_rate1 = child_rate0

    mix = (weight1 - weight0) * ((child_rate0 + child_rate1) / 2 - baseline)
    within = ((weight0 + weight1) / 2) * (child_rate1 - child_rate0)
    return mix + within


def normalize_items(items: dict) -> dict:
    """Recompute precomputed item nets with the centered two-week formula."""
    for payload in items.values():
        if not isinstance(payload, dict):
            continue
        counts = payload.get("n")
        ups = payload.get("u")
        if (
            not isinstance(counts, list)
            or not isinstance(ups, list)
            or len(counts) != 2
            or len(ups) != 2
            or not all(isinstance(value, (int, float)) for value in counts + ups)
        ):
            continue
        rows = payload.get("original")
        if not isinstance(rows, list) or len(rows) != 2:
            continue
        merged = {}
        for bucket in rows:
            if not isinstance(bucket, list):
                continue
            for row in bucket:
                if (
                    not isinstance(row, list)
                    or len(row) != 6
                    or not isinstance(row[0], str)
                    or not all(isinstance(value, (int, float)) for value in row[1:])
                ):
                    continue
                row[5] = round(
                    centered_contribution(
                        counts[0], ups[0], counts[1], ups[1],
                        row[1], row[3], row[2], row[4],
                    ),
                    10,
                )
                merged[row[0]] = row
        all_rows = list(merged.values())
        payload["original"] = [
            sorted((row for row in all_rows if row[5] < -1e-12), key=lambda row: row[5])[:10],
            sorted((row for row in all_rows if row[5] > 1e-12), key=lambda row: -row[5])[:10],
        ]
    return items


def read_item_csv(
    path: Path,
    label_keys: tuple[str, ...],
    value_keys: tuple[str, ...],
    item_keys: tuple[str, ...] | None = None,
) -> list[dict]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            die(f"{path} has no header")
        rows = []
        for line_no, row in enumerate(reader, start=2):
            if None in row:
                die(f"{path}:{line_no} has more fields than the header")
            row = {(key or "").strip(): (value or "").strip() for key, value in row.items()}
            if not any(row.values()):
                continue
            week = pick(row, WEEK_KEYS)
            if not week:
                die(f"{path}:{line_no} missing week")
            area = clean_dim(pick(row, AREA_KEYS))
            cohort = clean_dim(pick(row, COHORT_KEYS))
            first, full = channel_parts(row, pick(row, CHANNEL1_KEYS), pick(row, CHANNEL2_KEYS))
            record = {
                "week": week,
                "area": area,
                "cohort": cohort,
                "first": first,
                "full": full,
                "line": line_no,
                "label": pick(row, label_keys),
            }
            if not record["label"]:
                die(f"{path}:{line_no} missing one of {label_keys}")
            if item_keys:
                record["item"] = pick(row, item_keys)
                if not record["item"]:
                    die(f"{path}:{line_no} missing one of {item_keys}")
            for key in value_keys:
                record[key] = number(pick(row, (key, "人次", "命中人次")))
            rows.append(record)
        return rows


def build_items(
    weeks: list[str],
    origin_path: Path,
    destination_path: Path,
    routes_path: Path,
    *, values: dict,
) -> dict:
    origin_rows = read_item_csv(
        origin_path,
        ("original_combo", "原单组合", "combo"),
        ("visits", "up_visits"),
    )
    destination_rows = read_item_csv(
        destination_path,
        ("destination_item", "升单品项", "item"),
        ("hit_visits",),
    )
    route_rows = read_item_csv(
        routes_path,
        ("original_combo", "原单组合", "combo"),
        ("hit_visits",),
        item_keys=("destination_item", "升单品项", "item"),
    )

    weeks = list(weeks)
    prev_week, cur_week = weeks[-2], weeks[-1]

    origin = defaultdict(lambda: defaultdict(lambda: defaultdict(lambda: [0.0, 0.0])))
    destination = defaultdict(lambda: defaultdict(lambda: defaultdict(float)))
    routes = defaultdict(lambda: defaultdict(lambda: defaultdict(lambda: defaultdict(float))))

    for record in origin_rows:
        if record["week"] not in (prev_week, cur_week):
            continue
        combo = record["label"]
        for key in scope_keys(record["area"], record["cohort"], record["first"], record["full"]):
            slot = origin[key][record["week"]][combo]
            slot[0] += record["visits"]
            slot[1] += record["up_visits"]

    for record in destination_rows:
        if record["week"] not in (prev_week, cur_week):
            continue
        item = record["label"]
        for key in scope_keys(record["area"], record["cohort"], record["first"], record["full"]):
            destination[key][record["week"]][item] += record["hit_visits"]

    for record in route_rows:
        if record["week"] not in (prev_week, cur_week):
            continue
        combo, item = record["label"], record["item"]
        for key in scope_keys(record["area"], record["cohort"], record["first"], record["full"]):
            routes[key][record["week"]][combo][item] += record["hit_visits"]

    scopes = set(origin) | set(destination)
    result = {}
    for key in sorted(scopes):
        def totals_for(week: str) -> tuple[float, float]:
            entries = origin[key].get(week, {})
            visits = sum(slot[0] for slot in entries.values())
            ups = sum(slot[1] for slot in entries.values())
            return visits, ups

        n0, u0 = totals_for(prev_week)
        n1, u1 = totals_for(cur_week)
        if n0 <= 0 and n1 <= 0:
            continue

        combos = set(origin[key].get(prev_week, {})) | set(origin[key].get(cur_week, {}))
        origin_rows_out = []
        (N,U,*_), (M,V,*_) = map(total,values[key][-2:])
        for combo in combos:
            c0 = origin[key].get(prev_week, {}).get(combo, [0.0, 0.0])
            c1 = origin[key].get(cur_week, {}).get(combo, [0.0, 0.0])
            net = centered_contribution(
                N, U, M, V,
                c0[0], c0[1], c1[0], c1[1],
            )
            origin_rows_out.append(
                [combo, int(round(c0[0])), int(round(c1[0])), int(round(c0[1])), int(round(c1[1])), round(net, 10)]
            )
        if N and M:
            missing= centered_contribution(N,U,M,V,N-n0,U-u0,M-n1,V-u1)
            if abs(sum(r[-1] for r in origin_rows_out)+missing-100*(V/M-U/N))>=1e-6:
                raise ValueError(f"{key}: original contributions do not reconcile")
        else:
            origin_rows_out=[]
        down = sorted([r for r in origin_rows_out if r[-1] <= -.005], key=lambda r: (r[-1],r[0]))[:10]
        up = sorted([r for r in origin_rows_out if r[-1] >= .005], key=lambda r: (r[-1],r[0]),reverse=True)[:10]

        items = set(destination[key].get(prev_week, {})) | set(destination[key].get(cur_week, {}))
        destination_rows_out = []
        for item in items:
            h0 = destination[key].get(prev_week, {}).get(item, 0.0)
            h1 = destination[key].get(cur_week, {}).get(item, 0.0)
            if n0 <= 0 or n1 <= 0:
                continue
            delta = (h1 / n1 - h0 / n0) * 100
            destination_rows_out.append([item, int(round(h0)), int(round(h1)), round(delta, 10)])
        dest_down = sorted([row for row in destination_rows_out if row[-1] < -1e-12], key=lambda row: (row[-1],row[0]))[:10]
        dest_up = sorted([row for row in destination_rows_out if row[-1] > 1e-12], key=lambda row: (-row[-1],row[0]))[:10]

        top_routes = {}
        for combo in [row[0] for row in down + up]:
            top_routes[combo] = []
            for week in (prev_week, cur_week):
                ranked = sorted(routes[key].get(week, {}).get(combo, {}).items(), key=lambda pair: -pair[1])[:3]
                top_routes[combo].append([[item, int(round(hits))] for item, hits in ranked])

        result[key] = {
            "n": [int(round(n0)), int(round(n1))],
            "u": [int(round(u0)), int(round(u1))],
            "scopeN": [N,M], "scopeU": [U,V],
            "original": [down, up],
            "destination": [dest_down, dest_up],
            "topRoutes": top_routes,
        }
    return result


def build_meta(
    config: dict,
    weeks: list[str],
    values: dict,
    args,
) -> dict:
    meta = {}
    if isinstance(config.get("meta"), dict):
        meta.update(config["meta"])
    meta.update({key: value for key, value in config.items() if key != "meta"})
    if args.title:
        meta["title"] = args.title
    if args.page_title:
        meta["pageTitle"] = args.page_title
    if args.subtitle:
        meta["subtitle"] = args.subtitle
    before = args.before or meta.get("beforeLabel") or weeks[-2]
    after = args.after or meta.get("afterLabel") or weeks[-1]
    meta.setdefault("beforeLabel", before)
    meta.setdefault("afterLabel", after)
    meta.setdefault("title", f"{after} 全国升单率周播报")
    meta.setdefault("pageTitle", f"{after} 升单率周播报看板")
    meta.setdefault("subtitle", meta.get("dateRange") or f"{before} → {after}")
    meta.setdefault("period", "周")
    meta.setdefault("weekly", True)
    meta.setdefault("regions", DEFAULT_REGIONS)
    meta.setdefault("cohorts", DEFAULT_COHORTS)
    meta.setdefault("children", DEFAULT_CHILDREN)
    meta.setdefault("palette", DEFAULT_PALETTE)
    notes = meta.get("sourceNotes")
    if not isinstance(notes, list) or not notes:
        national = total(values["*|*|*"][-1])
        notes = [
            "按核销日统计，周一至周日为一个完整周；本页由模型文件自动渲染，未手工改动。",
            f"本页展示 {len(weeks)} 个完整周（{weeks[0]}–{weeks[-1]}），全国最新一周核销 {national[0]:.0f} 人次、升单 {national[1]:.0f} 人次。",
            "基线取本期之前 8 个完整周的升单率范围；持续周数按本页趋势回溯。L1 表示升单率相对变化不超过 5%；超过 5% 时，核销收入绝对变化幅度超过 3% 记为 L3，其余记为 L2。",
        ]
    meta["sourceNotes"] = notes
    return meta


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--weekly-csv", type=Path, help="dashboard-grain weekly CSV")
    parser.add_argument("--values-json", type=Path, help="migration mode: existing mx-data JSON")
    parser.add_argument("--tree-json", type=Path, help="optional precomputed tree override")
    parser.add_argument("--items-json", type=Path, help="existing mx-item-data JSON")
    parser.add_argument("--item-origin-csv", type=Path)
    parser.add_argument("--item-destination-csv", type=Path)
    parser.add_argument("--item-routes-csv", type=Path)
    parser.add_argument("--config", type=Path, help="meta/config JSON")
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--weeks", type=int, default=12)
    parser.add_argument("--before")
    parser.add_argument("--after")
    parser.add_argument("--title")
    parser.add_argument("--page-title")
    parser.add_argument("--subtitle")
    args = parser.parse_args()

    if not args.weekly_csv and not args.values_json:
        die("provide --weekly-csv or --values-json")
    config = {}
    if args.config:
        config = json.loads(args.config.read_text(encoding="utf-8"))

    if args.values_json:
        payload = json.loads(args.values_json.read_text(encoding="utf-8"))
        weeks = payload.get("months")
        values = payload.get("values")
        if not isinstance(weeks, list) or not isinstance(values, dict):
            die("--values-json must contain months and values")
        if len(weeks) < 2:
            die("--values-json must contain at least two months")
    else:
        weeks, values = build_from_weekly(args.weekly_csv, args.weeks)

    tree = {}
    if args.tree_json:
        tree = json.loads(args.tree_json.read_text(encoding="utf-8"))
    if not tree:
        regions = config.get("regions") or DEFAULT_REGIONS
        cohorts = config.get("cohorts") or DEFAULT_COHORTS
        children = config.get("children") or DEFAULT_CHILDREN
        tree = build_tree(values, weeks, regions, cohorts, children)
    ensure_tree_keys(values, tree, weeks)

    if args.items_json:
        items = normalize_items(json.loads(args.items_json.read_text(encoding="utf-8")))
    elif args.item_origin_csv and args.item_destination_csv and args.item_routes_csv:
        items = build_items(
            weeks,
            args.item_origin_csv,
            args.item_destination_csv,
            args.item_routes_csv,
            values=values,
        )
    elif any((args.item_origin_csv, args.item_destination_csv, args.item_routes_csv)):
        die("item rankings need all three: --item-origin-csv, --item-destination-csv, --item-routes-csv")
    else:
        items = {}

    meta = build_meta(config, weeks, values, args)
    model = {
        "schemaVersion": 1,
        "meta": meta,
        "months": weeks,
        "values": values,
        "tree": tree,
        "items": items,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(model, ensure_ascii=False, indent=1), encoding="utf-8")
    national = total(values["*|*|*"][-1])
    print(
        f"wrote {args.out} ({args.out.stat().st_size} bytes); "
        f"weeks={len(weeks)} keys={len(values)} tree={len(tree)} items={len(items)}; "
        f"national visits={national[0]:.0f} up_visits={national[1]:.0f}"
    )


if __name__ == "__main__":
    main()
