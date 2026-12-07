"""DataForSEO 扩展能力（通用）：域名 SEO 概览、外链摘要、LLM Mentions。

本模块不绑定任何业务工作台；调用方自行组合。
"""

from __future__ import annotations

from urllib.parse import urlparse

import dfs


def _norm_domain(host: str) -> str:
    return dfs._norm_domain(host)


def _domain_from_url(url: str) -> str:
    try:
        host = urlparse(url or "").hostname or ""
        return _norm_domain(host)
    except Exception:
        return ""


def _organic_row(it: dict) -> dict:
    # 与 dfs.serp_google 同一套 organic 规范化（含 breadcrumb 域名回退）
    return dfs._organic_row(it)


def _ai_overview_from_items(items: list) -> dict | None:
    for it in items or []:
        if it.get("type") != "ai_overview":
            continue
        refs = []
        for r in it.get("references") or it.get("items") or []:
            if not isinstance(r, dict):
                continue
            if r.get("type") and r.get("type") not in ("ai_overview_reference", "ai_overview_element", "link"):
                # 仍尽量抽 url/domain
                pass
            refs.append({
                "url": r.get("url") or r.get("source") or "",
                "domain": _norm_domain(r.get("domain") or _domain_from_url(r.get("url") or "")),
                "title": r.get("title") or r.get("source") or "",
                "text": (r.get("text") or r.get("description") or "")[:240],
            })
        markdown = it.get("markdown") or ""
        text = it.get("text") or it.get("description") or ""
        if not text and markdown:
            text = markdown[:2000]
        return {
            "present": True,
            "text": (text or "")[:2000],
            "markdown": (markdown or "")[:4000],
            "references": [x for x in refs if x.get("url") or x.get("domain") or x.get("title")][:20],
            "asynchronous": bool(it.get("asynchronous_ai_overview")),
        }
    return None


def serp_google_ex(
    keyword: str,
    location: str = "United States",
    language: str = "en",
    device: str = "desktop",
    depth: int = 20,
    include_ai_overview: bool = True,
) -> dict:
    """Google 自然 SERP（增强）：结构化 organic + AI Overview（若有）。"""
    payload = {
        "keyword": keyword,
        "location_name": location,
        "language_code": language,
        "device": device,
        "depth": int(depth),
    }
    if include_ai_overview:
        payload["load_async_ai_overview"] = True
    data = dfs.post("/v3/serp/google/organic/live/advanced", [payload])
    item = dfs._first(data)
    items = item.get("items") or []
    organic, features, paa = [], {}, []
    for it in items:
        t = it.get("type")
        if t == "organic":
            organic.append(_organic_row(it))
        elif t == "people_also_ask":
            features[t] = features.get(t, 0) + 1
            for q in it.get("items") or []:
                if isinstance(q, dict) and q.get("title"):
                    paa.append(str(q["title"]).strip())
        elif t:
            features[t] = features.get(t, 0) + 1
    ai = _ai_overview_from_items(items) if include_ai_overview else None
    return {
        "keyword": keyword,
        "location": location,
        "language": language,
        "device": device,
        "organic": organic,
        "serp_features": features,
        "people_also_ask": paa[:20],
        "ai_overview": ai,
        "total_results": item.get("se_results_count"),
        "cost": data.get("cost"),
    }


def domain_rank_overview(
    domain: str,
    location: str = "United States",
    language: str = "en",
) -> dict:
    """域名自然/付费排名分布与预估流量（SEO 诊断通用）。"""
    target = _norm_domain(domain)
    data = dfs.post("/v3/dataforseo_labs/google/domain_rank_overview/live", [{
        "target": target,
        "location_name": location,
        "language_code": language,
    }])
    first = dfs._first(data)
    rows = []
    for it in first.get("items") or []:
        metrics = it.get("metrics") or {}
        organic = metrics.get("organic") or {}
        paid = metrics.get("paid") or {}
        rows.append({
            "location_code": it.get("location_code"),
            "language_code": it.get("language_code"),
            "organic": {
                "count": organic.get("count"),
                "etv": organic.get("etv"),
                "pos_1": organic.get("pos_1"),
                "pos_2_3": organic.get("pos_2_3"),
                "pos_4_10": organic.get("pos_4_10"),
                "pos_11_20": organic.get("pos_11_20"),
                "is_up": organic.get("is_up"),
                "is_down": organic.get("is_down"),
                "is_new": organic.get("is_new"),
                "is_lost": organic.get("is_lost"),
            },
            "paid": {
                "count": paid.get("count"),
                "etv": paid.get("etv"),
                "pos_1": paid.get("pos_1"),
            },
        })
    return {"domain": target, "location": location, "language": language, "rows": rows, "cost": data.get("cost")}


def backlinks_summary(domain: str) -> dict:
    """外链摘要（引用域、反链数、垃圾分等）——通用 SEO 信号。"""
    target = _norm_domain(domain)
    data = dfs.post("/v3/backlinks/summary/live", [{"target": target}])
    item = dfs._first(data)
    return {
        "domain": target,
        "rank": item.get("rank"),
        "backlinks": item.get("backlinks"),
        "referring_domains": item.get("referring_domains"),
        "referring_main_domains": item.get("referring_main_domains"),
        "referring_pages": item.get("referring_pages"),
        "broken_backlinks": item.get("broken_backlinks"),
        "broken_pages": item.get("broken_pages"),
        "referring_links_types": item.get("referring_links_types"),
        "referring_links_attributes": item.get("referring_links_attributes"),
        "cost": data.get("cost"),
    }


def _normalize_targets(targets=None, domain: str = "", keyword: str = "") -> list[dict]:
    out: list[dict] = []
    if isinstance(targets, list):
        for t in targets:
            if isinstance(t, str):
                s = t.strip()
                if not s:
                    continue
                if " " not in s and "." in s:
                    out.append({"domain": _norm_domain(s), "search_filter": "include"})
                else:
                    out.append({"keyword": s, "search_scope": ["any"]})
            elif isinstance(t, dict):
                row = dict(t)
                if row.get("domain"):
                    row["domain"] = _norm_domain(str(row["domain"]))
                    row.setdefault("search_filter", "include")
                if row.get("keyword"):
                    row.setdefault("search_scope", ["any"])
                out.append(row)
    if domain:
        out.append({"domain": _norm_domain(domain), "search_filter": "include"})
    if keyword:
        out.append({"keyword": str(keyword).strip(), "search_scope": ["any"]})
    # 去重
    seen = set()
    uniq = []
    for t in out:
        key = ("d", t.get("domain")) if t.get("domain") else ("k", t.get("keyword"))
        if key in seen or not key[1]:
            continue
        seen.add(key)
        uniq.append(t)
    return uniq[:10]


def llm_mentions_search(
    targets: list | None = None,
    domain: str = "",
    keyword: str = "",
    platform: str = "google",
    location_code: int = 2840,
    language_name: str = "English",
    limit: int = 20,
) -> dict:
    """LLM Mentions：检索目标域名/关键词在 Google AI Overview 或 ChatGPT 中的提及明细。

    platform: google | chat_gpt
    """
    target_list = _normalize_targets(targets, domain, keyword)
    if not target_list:
        raise dfs.DataForSeoError("llm_mentions_search 需要 targets / domain / keyword 至少一个")
    data = dfs.post("/v3/ai_optimization/llm_mentions/search_mentions/live", [{
        "language_name": language_name,
        "location_code": int(location_code),
        "platform": platform,
        "target": target_list,
        "limit": min(int(limit), 100),
        "offset": 0,
    }])
    first = dfs._first(data)
    rows = []
    for it in first.get("items") or []:
        sources = []
        for s in it.get("sources") or []:
            sources.append({
                "url": s.get("url") or "",
                "domain": _norm_domain(s.get("domain") or _domain_from_url(s.get("url") or "")),
                "title": s.get("title") or "",
            })
        rows.append({
            "platform": it.get("platform") or platform,
            "question": it.get("question") or it.get("keyword") or "",
            "answer": (it.get("answer") or it.get("snippet") or "")[:2500],
            "ai_search_volume": it.get("ai_search_volume"),
            "sources": sources[:15],
            "location_code": it.get("location_code"),
            "language_code": it.get("language_code"),
        })
    return {
        "platform": platform,
        "location_code": int(location_code),
        "language_name": language_name,
        "targets": target_list,
        "total_count": first.get("total_count"),
        "rows": rows,
        "cost": data.get("cost"),
    }


def llm_mentions_metrics(
    targets: list | None = None,
    domain: str = "",
    keyword: str = "",
    platform: str = "google",
    location_code: int = 2840,
    language_name: str = "English",
) -> dict:
    """LLM Mentions：目标的聚合提及指标（总量、AI 搜索量、常见引用域）。"""
    target_list = _normalize_targets(targets, domain, keyword)
    if not target_list:
        raise dfs.DataForSeoError("llm_mentions_metrics 需要 targets / domain / keyword 至少一个")
    data = dfs.post("/v3/ai_optimization/llm_mentions/aggregated_metrics/live", [{
        "language_name": language_name,
        "location_code": int(location_code),
        "platform": platform,
        "target": target_list,
    }])
    first = dfs._first(data)
    agg = first.get("aggregated_metrics") or first.get("metrics") or {}
    items = first.get("items") or []
    return {
        "platform": platform,
        "location_code": int(location_code),
        "language_name": language_name,
        "targets": target_list,
        "aggregated_metrics": agg,
        "items": items[:50],
        "cost": data.get("cost"),
    }
