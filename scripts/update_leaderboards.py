#!/usr/bin/env python3
"""Build the static site's leaderboard JSON from public benchmark datasets."""
from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from io import BytesIO
from math import isfinite
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

import pyarrow.parquet as parquet

ARENA_DATASET = "lmarena-ai/leaderboard-dataset"
ARENA_DATASET_API = f"https://huggingface.co/api/datasets/{ARENA_DATASET}"
ARENA_SOURCE_PAGE = "https://arena.ai/leaderboard"
USER_AGENT = "model-field-guide/1.0 (GitHub Pages scheduled leaderboard updater)"

ARENA_CARDS = [
    {
        "id": "daily",
        "title": "日常对话与写作",
        "subtitle": "盲测偏好与自然表达",
        "config": "text",
        "category": "overall",
        "metric": "rating",
        "metric_label": "Elo",
        "group": "language",
        "source_label": "Text Arena",
        "source_url": f"{ARENA_SOURCE_PAGE}/chat/text",
        "note": "Arena 盲测偏好分数。高分表示该榜单的用户比较偏好，不代表事实正确率。",
    },
    {
        "id": "reasoning",
        "title": "专家与高难问题",
        "subtitle": "专业知识、困难提示与复杂问答",
        "config": "text",
        "category": "expert",
        "metric": "rating",
        "metric_label": "Elo",
        "group": "language",
        "source_label": "Text Arena · Expert",
        "source_url": f"{ARENA_SOURCE_PAGE}/chat/text",
        "note": "取 Text Arena 的 expert 分类。它反映该分类下的投票结果，不是单独的推理基准总分。",
    },
    {
        "id": "coding",
        "title": "编程代理与代码任务",
        "subtitle": "软件工程代理任务完成表现",
        "config": "agent_capability",
        "category": "code",
        "metric": "index_score",
        "metric_label": "Arena Index",
        "group": "language",
        "source_label": "Agent Capability · Code",
        "source_url": f"{ARENA_SOURCE_PAGE}/agent/code",
        "note": "使用 Arena 的 code 能力分类。不同评测机构的 coding 分数不可直接横向换算。",
    },
    {
        "id": "work",
        "title": "办公与知识工作代理",
        "subtitle": "多步骤工作流与知识工作任务",
        "config": "agent_capability",
        "category": "work",
        "metric": "index_score",
        "metric_label": "Arena Index",
        "group": "language",
        "source_label": "Agent Capability · Work",
        "source_url": f"{ARENA_SOURCE_PAGE}/agent/work",
        "note": "使用 Arena 的 work 能力分类，名次与分数会随官方榜单更新。",
    },
    {
        "id": "research",
        "title": "联网搜索与研究",
        "subtitle": "搜索代理的信息整理与回答偏好",
        "config": "search",
        "category": "overall",
        "metric": "rating",
        "metric_label": "Elo",
        "group": "language",
        "source_label": "Search Arena",
        "source_url": f"{ARENA_SOURCE_PAGE}/chat/search",
        "note": "Search Arena 将联网搜索代理和模型方案放在同一场景进行偏好比较。",
    },
    {
        "id": "chinese",
        "title": "中文对话",
        "subtitle": "中文用户偏好投票",
        "config": "text",
        "category": "chinese",
        "metric": "rating",
        "metric_label": "Elo",
        "group": "language",
        "source_label": "Text Arena · Chinese",
        "source_url": f"{ARENA_SOURCE_PAGE}/chat/text/chinese",
        "note": "中文分类来自 Arena 文字榜，反映中文对话偏好。",
    },
    {
        "id": "vision",
        "title": "图片理解与视觉问答",
        "subtitle": "图像、截图与视觉问答偏好",
        "config": "vision",
        "category": "overall",
        "metric": "rating",
        "metric_label": "Elo",
        "group": "multimodal",
        "source_label": "Vision Arena",
        "source_url": f"{ARENA_SOURCE_PAGE}/chat/vision",
        "note": "人类盲测偏好榜。不同图像类型和任务难度可能影响模型表现。",
    },
    {
        "id": "documents",
        "title": "PDF 与长文档分析",
        "subtitle": "基于文档的问答与信息提取",
        "config": "document",
        "category": "overall",
        "metric": "rating",
        "metric_label": "Elo",
        "group": "multimodal",
        "source_label": "Document Arena",
        "source_url": f"{ARENA_SOURCE_PAGE}/chat/document",
        "note": "文档专项榜只覆盖已进入该 Arena 的模型。",
    },
    {
        "id": "imagegen",
        "title": "图片生成",
        "subtitle": "文生图成品的偏好比较",
        "config": "text_to_image",
        "category": "overall",
        "metric": "rating",
        "metric_label": "Elo",
        "group": "multimodal",
        "source_label": "Text-to-Image Arena",
        "source_url": f"{ARENA_SOURCE_PAGE}/image/text-to-image",
        "note": "榜单分数来自盲测图像偏好投票。",
    },
    {
        "id": "video",
        "title": "视频生成",
        "subtitle": "文生视频成片的偏好比较",
        "config": "text_to_video",
        "category": "overall",
        "metric": "rating",
        "metric_label": "Elo",
        "group": "multimodal",
        "source_label": "Text-to-Video Arena",
        "source_url": f"{ARENA_SOURCE_PAGE}/video/text-to-video",
        "note": "榜单分数来自盲测视频偏好投票。",
    },
    {
        "id": "webdev",
        "title": "网页开发与前端生成",
        "subtitle": "从需求到网页成品的代理任务",
        "config": "webdev",
        "category": "overall",
        "metric": "rating",
        "metric_label": "Elo",
        "group": "language",
        "source_label": "WebDev Arena",
        "source_url": f"{ARENA_SOURCE_PAGE}/code/webdev",
        "note": "WebDev Arena 的排名反映网页成品比较结果，适合作为前端原型能力参考。",
    },
    {
        "id": "imageedit",
        "title": "图片编辑",
        "subtitle": "按指令编辑图片的成品偏好",
        "config": "image_edit",
        "category": "overall",
        "metric": "rating",
        "metric_label": "Elo",
        "group": "multimodal",
        "source_label": "Image Edit Arena",
        "source_url": f"{ARENA_SOURCE_PAGE}/image/edit",
        "note": "图片编辑专项盲测偏好榜。",
    },
    {
        "id": "open",
        "title": "开放权重文字模型",
        "subtitle": "按 Arena 的模型许可字段筛选",
        "config": "text",
        "category": "overall",
        "metric": "rating",
        "metric_label": "Elo",
        "group": "efficiency",
        "source_label": "Text Arena · license-filtered",
        "source_url": f"{ARENA_SOURCE_PAGE}/chat/text",
        "filter_open_weights": True,
        "note": "取 Arena 总榜中标有具体非专有许可的模型，重新编号。各模型的部署条件以发布方为准。",
    },
    {
        "id": "cost",
        "title": "代理任务成本",
        "subtitle": "Arena 记录的单任务成本中位数",
        "config": "agent",
        "category": "overall",
        "metric": "cost_per_task_p50",
        "metric_label": "USD / task",
        "group": "efficiency",
        "source_label": "Agent Arena · Cost",
        "source_url": f"{ARENA_SOURCE_PAGE}/agent/work",
        "sort_ascending": True,
        "note": "按 Arena 公布的单任务成本中位数从低到高排序。评价任务质量可参考编程和办公代理榜。",
    },
]


def request_bytes(url: str) -> bytes:
    request = Request(url, headers={"User-Agent": USER_AGENT})
    last_error: Exception | None = None
    for attempt in range(4):
        try:
            with urlopen(request, timeout=45) as response:
                return response.read()
        except (HTTPError, URLError, TimeoutError) as error:
            last_error = error
            if isinstance(error, HTTPError) and error.code < 500 and error.code != 429:
                raise
            if attempt < 3:
                time.sleep(2 ** attempt)
    raise RuntimeError(f"Request failed after retries: {url}: {last_error}")


def request_json(url: str) -> Any:
    return json.loads(request_bytes(url))


def fetch_arena_config(config: str, revision: str) -> list[dict[str, Any]]:
    entries = request_json(f"{ARENA_DATASET_API}/tree/{revision}/{quote(config)}")
    files = [
        entry["path"]
        for entry in entries
        if entry.get("type") == "file"
        and Path(entry.get("path", "")).name.startswith("latest-")
        and entry.get("path", "").endswith(".parquet")
    ]
    if not files:
        raise RuntimeError(f"No latest parquet file found for Arena config {config}")

    records: list[dict[str, Any]] = []
    for file_path in sorted(files):
        file_url = f"https://huggingface.co/datasets/{ARENA_DATASET}/resolve/{revision}/{quote(file_path, safe='/')}"
        table = parquet.read_table(BytesIO(request_bytes(file_url)))
        records.extend(table.to_pylist())
    if not records:
        raise RuntimeError(f"Arena config {config} returned no records")
    return records


def compact_row(row: dict[str, Any], rank: int, metric: str, metric_label: str) -> dict[str, Any]:
    score = row.get(metric)
    if score is None:
        raise ValueError(f"Missing {metric} in {row.get('model_name', 'unknown model')}")
    if metric == "cost_per_task_p50":
        precision = 3 if score < 0.1 else 2
        label = f"US${score:.{precision}f}"
    elif metric == "index_score":
        label = f"{score:,.0f} Index"
    else:
        label = f"{score:,.0f} {metric_label}"
    sample_count = row.get("vote_count")
    if sample_count is None:
        sample_count = row.get("session_count")
    if sample_count is None:
        sample_count = row.get("observation_count")
    if sample_count is not None:
        try:
            sample_count = int(sample_count)
        except (TypeError, ValueError):
            sample_count = None
    return {
        "rank": rank,
        "name": row.get("model_name") or "Unknown model",
        "organization": row.get("organization") or "",
        "license": row.get("license") or "",
        "score": round(float(score), 3),
        "metricLabel": label,
        "sampleCount": sample_count,
    }


def make_arena_card(definition: dict[str, Any], rows: list[dict[str, Any]]) -> dict[str, Any]:
    metric = definition["metric"]
    category_rows = [
        row for row in rows
        if row.get("category") == definition["category"]
        and row.get("model_name")
        and row.get(metric) is not None
        and isfinite(row[metric])
        and (not definition.get("sort_ascending") or row[metric] > 0)
    ]
    publish_date = max((row.get("leaderboard_publish_date") or "" for row in category_rows), default="")
    if not publish_date:
        raise RuntimeError(f"No dated rows matched {definition['id']} in {definition['config']}")
    category_rows = [row for row in category_rows if row.get("leaderboard_publish_date") == publish_date]
    if definition.get("filter_open_weights"):
        category_rows = [
            row for row in category_rows
            if (row.get("license") or "").strip().lower() not in {"", "proprietary", "unknown", "other"}
        ]
    use_source_rank = not (definition.get("sort_ascending") or definition.get("filter_open_weights"))
    if definition.get("sort_ascending"):
        category_rows.sort(key=lambda row: row[metric])
    else:
        category_rows = [row for row in category_rows if row.get("rank") and isfinite(row["rank"]) and row["rank"] > 0]
        category_rows.sort(key=lambda row: (row["rank"], -row[metric]))
    if not category_rows:
        raise RuntimeError(f"No rows matched {definition['id']} in {definition['config']}")

    return {
        "id": definition["id"],
        "title": definition["title"],
        "subtitle": definition["subtitle"],
        "group": definition["group"],
        "sourceLabel": definition["source_label"],
        "sourceUrl": definition["source_url"],
        "sourceDate": publish_date,
        "metricLabel": definition["metric_label"],
        "note": definition["note"],
        "modelCount": len(category_rows),
        "rows": [compact_row(row, int(row["rank"]) if use_source_rank else index, metric, definition["metric_label"])
                 for index, row in enumerate(category_rows[:10], 1)],
    }


def main() -> None:
    output = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("site/data/leaderboards.js")
    revision = request_json(ARENA_DATASET_API)["sha"]
    configs = sorted({card["config"] for card in ARENA_CARDS})
    with ThreadPoolExecutor(max_workers=4) as pool:
        downloads = {config: pool.submit(fetch_arena_config, config, revision) for config in configs}
        source_rows = {config: download.result() for config, download in downloads.items()}
    cards = [make_arena_card(definition, source_rows[definition["config"]]) for definition in ARENA_CARDS]

    payload = {
        "schemaVersion": 1,
        "generatedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "sourceRevision": revision,
        "cards": cards,
    }
    data = json.dumps(payload, ensure_ascii=False, allow_nan=False, indent=2)
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_suffix(".tmp")
    temporary.write_text(f"window.MODEL_RANKINGS = {data};\n", encoding="utf-8")
    temporary.replace(output)
    print(f"Updated {len(cards)} leaderboards from Arena revision {revision}.")


if __name__ == "__main__":
    main()
