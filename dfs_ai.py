"""DataForSEO AI Optimization API 扩展（零依赖）。

提供四类 AI 搜索优化数据能力：
1. AI Keyword Data：AI 搜索热度与月度趋势；
2. LLM Mentions Top Domains / Top Pages：AI 答案高频引用域名与页面；
3. LLM Responses Live：ChatGPT / Claude / Gemini / Perplexity 联网回答、引用与后台检索词；
4. LLM Scraper Live：ChatGPT / Gemini 消费者端真实界面抓取结果。
"""

from __future__ import annotations

import re
from urllib.parse import urlparse

import dfs
import dfs_ext

_URL_RE = re.compile(r"https?://[^\s)\]<>\"']+", re.IGNORECASE)

_DEFAULT_MODELS = {
    "chat_gpt": "gpt-4o-mini",
    "claude": "claude-3-5-haiku-latest",
    "gemini": "gemini-2.5-flash",
    "perplexity": "sonar",
}

_SUPPORTED_RESPONSE_PLATFORMS = ("chat_gpt", "claude", "gemini", "perplexity")
_SUPPORTED_SCRAPER_PLATFORMS = ("chat_gpt", "gemini")


def _extract_urls(text: str) -> list[str]:
    if not text:
        return []
    seen = set()
    out: list[str] = []
    for raw in _URL_RE.findall(str(text)):
        url = raw.rstrip(".,;:!?")
        if url and url not in seen:
            seen.add(url)
            out.append(url)
    return out[:30]


def _norm_host(url: str) -> str:
    try:
        return dfs._norm_domain(urlparse(url or "").hostname or "")
    except Exception:
        return ""


def _collect_citations_from_items(items: list) -> tuple[list[dict], list[str]]:
    """从 DataForSEO LLM Responses / Scraper 的 items 树中提取引用与后台检索词。"""
    citations: list[dict] = []
    seen_urls: set[str] = set()
    fan_out: list[str] = []
    seen_queries: set[str] = set()

    def _add_cite(url: str, title: str = "", domain: str = "", source_type: str = "") -> None:
        u = str(url or "").strip()
        if not u or u in seen_urls:
            return
        seen_urls.add(u)
        citations.append({
            "url": u,
            "domain": dfs._norm_domain(domain) if domain else _norm_host(u),
            "title": str(title or "")[:200],
            "source_type": source_type,
        })

    def _add_query(q: str) -> None:
        s = str(q or "").strip()
        if s and s.lower() not in seen_queries:
            seen_queries.add(s.lower())
            fan_out.append(s)

    def _walk(node) -> None:
        if isinstance(node, list):
            for el in node:
                _walk(el)
            return
        if not isinstance(node, dict):
            return
        for key in ("annotations", "sources", "references", "search_results", "links"):
            arr = node.get(key)
            if isinstance(arr, list):
                for entry in arr:
                    if isinstance(entry, dict) and entry.get("url"):
                        _add_cite(
                            entry.get("url") or "",
                            entry.get("title") or entry.get("source") or "",
                            entry.get("domain") or "",
                            key,
                        )
                    elif isinstance(entry, str) and entry.startswith("http"):
                        _add_cite(entry, "", "", key)
        for qkey in ("fan_out_queries", "web_search_queries", "search_queries"):
            qarr = node.get(qkey)
            if isinstance(qarr, list):
                for q in qarr:
                    if isinstance(q, str):
                        _add_query(q)
                    elif isinstance(q, dict) and q.get("query"):
                        _add_query(q.get("query"))
        if node.get("type") in ("link", "citation", "source") and node.get("url"):
            _add_cite(node.get("url") or "", node.get("title") or "", node.get("domain") or "", str(node.get("type")))
        for child_key in ("items", "sections", "elements", "content"):
            child = node.get(child_key)
            if isinstance(child, (list, dict)):
                _walk(child)

    _walk(items or [])
    return citations[:40], fan_out[:20]


def _extract_answer_text(first: dict) -> str:
    """兼容不同平台响应结构，拼接完整可读回答正文。"""
    if isinstance(first.get("markdown"), str) and first["markdown"].strip():
        return first["markdown"].strip()
    parts: list[str] = []

    def _collect(node) -> None:
        if isinstance(node, list):
            for el in node:
                _collect(el)
            return
        if not isinstance(node, dict):
            return
        for key in ("text", "markdown", "message", "answer"):
            val = node.get(key)
            if isinstance(val, str) and val.strip():
                parts.append(val.strip())
                break
        for child_key in ("items", "sections"):
            child = node.get(child_key)
            if isinstance(child, list):
                _collect(child)

    _collect(first.get("items") or [])
    if parts:
        return "\n\n".join(parts)
    for k in ("answer", "text", "result"):
        if isinstance(first.get(k), str) and first[k].strip():
            return first[k].strip()
    return ""


def ai_keyword_volume(
    keywords: list[str],
    location: str = "United States",
    language: str = "en",
) -> dict:
    """查询目标关键词在 AI 搜索工具中的预估使用量与月度趋势。"""
    clean = [str(k).strip() for k in (keywords or []) if str(k).strip()][:1000]
    if not clean:
        raise dfs.DataForSeoError("ai_keyword_volume 需要至少 1 个关键词")
    data = dfs.post("/v3/ai_optimization/ai_keyword_data/keywords_search_volume/live", [{
        "keywords": clean,
        "location_name": location,
        "language_code": language,
    }])
    first = dfs._first(data)
    rows = []
    for it in first.get("items") or []:
        rows.append({
            "keyword": it.get("keyword") or "",
            "ai_search_volume": it.get("ai_search_volume") or 0,
            "monthly_searches": (it.get("ai_monthly_searches") or [])[:12],
        })
    return {
        "location": location,
        "language": language,
        "rows": rows,
        "cost": data.get("cost"),
    }


def llm_mentions_top_domains(
    targets: list | None = None,
    domain: str = "",
    keyword: str = "",
    platform: str = "google",
    mode: str = "domains",
    location_code: int = 2840,
    language_name: str = "English",
    limit: int = 30,
) -> dict:
    """查询目标域名/关键词在 AI 答案中被引用最多的 Top 域名或 Top 页面。

    mode: domains | pages
    platform: google | chat_gpt
    """
    target_list = dfs_ext._normalize_targets(targets, domain, keyword)
    if not target_list:
        raise dfs.DataForSeoError("llm_mentions_top_domains 需要 targets / domain / keyword 至少一个")
    endpoint = (
        "/v3/ai_optimization/llm_mentions/top_pages/live"
        if mode == "pages"
        else "/v3/ai_optimization/llm_mentions/top_domains/live"
    )
    data = dfs.post(endpoint, [{
        "language_name": language_name,
        "location_code": int(location_code),
        "platform": platform,
        "target": target_list,
        "limit": min(max(int(limit), 1), 100),
    }])
    first = dfs._first(data)
    rows = []
    for it in first.get("items") or []:
        rows.append({
            "key": it.get("key") or it.get("domain") or it.get("url") or "",
            "mentions": it.get("mentions") or it.get("mentions_count") or 0,
            "ai_search_volume": it.get("ai_search_volume") or 0,
            "impressions": it.get("impressions") or 0,
            "platform": it.get("platform") or platform,
        })
    return {
        "mode": mode,
        "platform": platform,
        "location_code": int(location_code),
        "language_name": language_name,
        "targets": target_list,
        "total_count": first.get("total_count"),
        "rows": rows,
        "cost": data.get("cost"),
    }


def llm_responses_live(
    prompt: str,
    platform: str = "chat_gpt",
    model_name: str = "",
    web_search: bool = True,
    web_search_country_iso_code: str = "US",
    system_message: str = "",
    max_output_tokens: int = 1024,
) -> dict:
    """调用 DataForSEO LLM Responses Live 获取四大模型联网实时回答与引用。"""
    plat = str(platform or "chat_gpt").strip().lower()
    if plat not in _SUPPORTED_RESPONSE_PLATFORMS:
        raise dfs.DataForSeoError(f"不支持的平台 {plat}，可选：{_SUPPORTED_RESPONSE_PLATFORMS}")
    user_prompt = str(prompt or "").strip()
    if not user_prompt:
        raise dfs.DataForSeoError("llm_responses_live 缺少 prompt")

    model = str(model_name or "").strip() or _DEFAULT_MODELS[plat]
    payload: dict = {
        "user_prompt": user_prompt,
        "model_name": model,
        "max_output_tokens": int(max_output_tokens),
    }
    if system_message:
        payload["system_message"] = str(system_message).strip()
    if plat in ("chat_gpt", "claude", "gemini"):
        payload["web_search"] = bool(web_search)
        if web_search and web_search_country_iso_code:
            payload["web_search_country_iso_code"] = str(web_search_country_iso_code).strip().upper()
    elif plat == "perplexity" and web_search_country_iso_code:
        payload["web_search_country_iso_code"] = str(web_search_country_iso_code).strip().upper()

    data = dfs.post(f"/v3/ai_optimization/{plat}/llm_responses/live", [payload], timeout=120)
    first = dfs._first(data)
    answer = _extract_answer_text(first)
    citations, fan_out_queries = _collect_citations_from_items(first.get("items") or [])
    for url in _extract_urls(answer):
        if not any(c["url"] == url for c in citations):
            citations.append({"url": url, "domain": _norm_host(url), "title": "", "source_type": "inline_url"})

    return {
        "channel": "dfs_llm_responses",
        "platform": plat,
        "model_name": first.get("model_name") or model,
        "web_search": bool(web_search),
        "country": str(web_search_country_iso_code or "US").upper(),
        "prompt": user_prompt,
        "answer": answer,
        "citations": citations,
        "fan_out_queries": fan_out_queries,
        "input_tokens": first.get("input_tokens"),
        "output_tokens": first.get("output_tokens"),
        "cost": data.get("cost"),
    }


def llm_scraper_live(
    keyword: str,
    platform: str = "chat_gpt",
    location: str = "United States",
    language: str = "en",
    force_web_search: bool = True,
) -> dict:
    """调用 DataForSEO LLM Scraper Live 抓取 ChatGPT / Gemini 消费者端真实界面回答。"""
    plat = str(platform or "chat_gpt").strip().lower()
    if plat not in _SUPPORTED_SCRAPER_PLATFORMS:
        raise dfs.DataForSeoError(f"LLM Scraper 仅支持 {_SUPPORTED_SCRAPER_PLATFORMS}")
    query = str(keyword or "").strip()
    if not query:
        raise dfs.DataForSeoError("llm_scraper_live 缺少 keyword")

    payload: dict = {
        "keyword": query,
        "location_name": location,
        "language_code": language,
    }
    if plat == "chat_gpt":
        payload["force_web_search"] = bool(force_web_search)

    data = dfs.post(
        f"/v3/ai_optimization/{plat}/llm_scraper/live/advanced",
        [payload],
        timeout=150,
    )
    first = dfs._first(data)
    answer = _extract_answer_text(first)
    citations, fan_out_queries = _collect_citations_from_items(first.get("items") or [])
    for s in first.get("sources") or []:
        if isinstance(s, dict) and s.get("url"):
            u = str(s["url"]).strip()
            if not any(c["url"] == u for c in citations):
                citations.append({
                    "url": u,
                    "domain": dfs._norm_domain(s.get("domain") or _norm_host(u)),
                    "title": str(s.get("title") or "")[:200],
                    "source_type": "scraper_source",
                })
    for sr in first.get("search_results") or []:
        if isinstance(sr, dict) and sr.get("url"):
            u = str(sr["url"]).strip()
            if not any(c["url"] == u for c in citations):
                citations.append({
                    "url": u,
                    "domain": dfs._norm_domain(sr.get("domain") or _norm_host(u)),
                    "title": str(sr.get("title") or "")[:200],
                    "source_type": "scraper_search_result",
                })
    for q in first.get("fan_out_queries") or []:
        if isinstance(q, str) and q.strip() and q.strip() not in fan_out_queries:
            fan_out_queries.append(q.strip())

    return {
        "channel": "dfs_llm_scraper",
        "platform": plat,
        "model_name": first.get("model") or f"{plat}-web",
        "location": location,
        "language": language,
        "keyword": query,
        "answer": answer,
        "citations": citations,
        "fan_out_queries": fan_out_queries,
        "brand_entities": (first.get("brand_entities") or [])[:30],
        "cost": data.get("cost"),
    }
