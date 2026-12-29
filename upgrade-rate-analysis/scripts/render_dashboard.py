#!/usr/bin/env python3
"""Render a self-contained upsale-rate dashboard from a model JSON.

The template is a frozen HTML/CSS/JS shell. This script only injects the
dashboard model; never edit the generated HTML by hand.
"""
from __future__ import annotations

import argparse
import html
import json
from pathlib import Path


def script_json(value) -> str:
    text = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    return text.replace("</", "<\\/")


def note_html(notes: list[str]) -> str:
    return "".join(f"<p>{html.escape(str(note))}</p>" for note in notes if str(note).strip())


def load_model(path: Path) -> dict:
    model = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(model, dict):
        raise SystemExit("model must be a JSON object")
    meta = model.get("meta")
    months = model.get("months")
    values = model.get("values")
    tree = model.get("tree")
    if not isinstance(meta, dict):
        raise SystemExit("model.meta is required")
    if not isinstance(months, list) or len(months) < 2:
        raise SystemExit("model.months must contain at least two periods")
    if not isinstance(values, dict) or "*|*|*" not in values:
        raise SystemExit("model.values must contain the national key *|*|*")
    if not isinstance(tree, dict) or "全国" not in tree:
        raise SystemExit("model.tree must contain 全国")
    if len(values["*|*|*"]) != len(months):
        raise SystemExit("national series length must match months")
    items = model.setdefault("items", {})
    if not isinstance(items, dict):
        raise SystemExit("model.items must be an object when present")
    return model


def meta_with_defaults(meta: dict) -> dict:
    result = dict(meta)
    after = result.get("afterLabel") or "本期"
    before = result.get("beforeLabel") or "上期"
    result.setdefault("title", f"{after} 全国升单率周播报")
    result.setdefault("pageTitle", f"{after} 升单率周播报看板")
    result.setdefault("subtitle", f"{before} → {after}")
    result.setdefault("beforeLabel", before)
    result.setdefault("afterLabel", after)
    result.setdefault("period", "周")
    result.setdefault("weekly", True)
    result.setdefault(
        "sourceNotes",
        [
            "按核销日统计，周一至周日为一个完整周；本页由模型文件自动渲染。",
            "基线取本期之前 8 个完整周的升单率范围；持续周数按本页趋势回溯。",
            "L1 表示升单率相对变化不超过 5%；超过 5% 时，核销收入绝对变化幅度超过 3% 记为 L3，其余记为 L2。",
        ],
    )
    return result


def render(model: dict, template: Path) -> str:
    text = template.read_text(encoding="utf-8")
    meta = meta_with_defaults(model["meta"])
    payloads = {
        "__DASHBOARD_META__": script_json(meta),
        "__TREE_DATA__": script_json(model["tree"]),
        "__MX_DATA__": script_json({"months": model["months"], "values": model["values"]}),
        "__MX_ITEM_DATA__": script_json(model.get("items", {})),
        "__PAGE_TITLE__": html.escape(str(meta["pageTitle"])),
        "__TITLE__": html.escape(str(meta["title"])),
        "__SUBTITLE__": html.escape(str(meta["subtitle"])),
        "__SOURCE_NOTES__": note_html(meta["sourceNotes"]),
    }
    if "__PERIOD_PACK__" in text:
        labels = model.get("periodLabels", {})
        pack = model.get("periodPack", {})
        default = meta["afterLabel"]
        weeks = [k for k in labels if k.startswith("W")]
        monthly = [k for k in labels if not k.startswith("W")]
        if len(weeks) != 12 or len(monthly) != 12 or weeks[-1] != default or set(pack) != set(labels) - {default}:
            raise SystemExit("Final dashboard requires 12 weeks and 12 months. Run build_periods.py with --as-of and --data first.")
        payloads.update({"__PERIOD_LABELS__": script_json(labels), "__PERIOD_PACK__": script_json(pack),
                         "__DEFAULT_WEEK__": script_json(default), "__DEFAULT_MONTH__": script_json(monthly[-1])})
    for token, value in payloads.items():
        if token not in text:
            raise SystemExit(f"template is missing token {token}")
        text = text.replace(token, value)
    leftover = [token for token in payloads if token in text]
    if leftover:
        raise SystemExit("unreplaced template tokens: " + ", ".join(leftover))
    return text


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument(
        "--template",
        type=Path,
        default=Path(__file__).resolve().parent.parent / "assets" / "dashboard-template.html",
    )
    args = parser.parse_args()
    model = load_model(args.model)
    text = render(model, args.template)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(text, encoding="utf-8")
    print(f"wrote {args.out} ({args.out.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
