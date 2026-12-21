"""
TinyFish 社区工具实现：web_search（搜索）与 web_fetch（网页抓取）

REST API：
- Search: GET  https://api.search.tinyfish.ai   header X-API-Key
- Fetch:  POST https://api.fetch.tinyfish.ai    header X-API-Key
"""

from __future__ import annotations

import json
import logging

import httpx
from langchain_core.tools import tool

from l_harness.config import ToolConfig, get_app_config

logger = logging.getLogger(__name__)

# TinyFish Search / Fetch 的公开 API 地址
_SEARCH_URL = "https://api.search.tinyfish.ai"
_FETCH_URL = "https://api.fetch.tinyfish.ai"
# 请求超时（秒）：Search 通常 1-3 秒；Fetch 官方建议客户端 150 秒（单 URL 后端 110 秒）
_SEARCH_TIMEOUT_SECONDS = 15.0
_FETCH_TIMEOUT_SECONDS = 150.0
# 搜索结果未配置 max_results 时的默认返回条数
_DEFAULT_MAX_RESULTS = 5
# 响应结构不符合预期时的统一错误文案
_SEARCH_FORMAT_ERROR = "TinyFish returned an unexpected response format"
_FETCH_FORMAT_ERROR = "TinyFish returned an unexpected response format"


def _resolve_api_key(config: ToolConfig | None) -> str | None:
    """从工具配置的 api_key 扩展字段读取 API key，未配置或为空时返回 None"""
    if config is None or not config.model_extra:
        return None
    raw_key = config.model_extra.get("api_key")
    if not isinstance(raw_key, str):
        return None
    api_key = raw_key.strip()
    return api_key or None


def _extract_error_message(response: httpx.Response) -> str:
    """从 TinyFish 的失败响应中提取可读错误信息，解析失败时回落到 HTTP 状态码"""
    # 步骤 1：尝试解析 JSON 结构的 error.message
    try:
        payload = response.json()
    except ValueError:
        return f"HTTP {response.status_code}"
    if isinstance(payload, dict):
        error = payload.get("error")
        if isinstance(error, dict):
            message = error.get("message")
            if isinstance(message, str) and message.strip():
                return message.strip()
    # 步骤 2：结构不符合预期时只用状态码，不透传原始响应体
    return f"HTTP {response.status_code}"


def _format_domains(value: object) -> str | None:
    """把配置里的域名列表或字符串转成 TinyFish 需要的逗号分隔形式，空值返回 None"""
    if isinstance(value, list):
        domains = [str(item).strip() for item in value if str(item).strip()]
        return ",".join(domains) or None
    if isinstance(value, str) and value.strip():
        return value.strip()
    return None


def _max_results(config: ToolConfig | None) -> int:
    """读取配置里的 max_results，非法值回落到默认 5"""
    if config is None or not config.model_extra:
        return _DEFAULT_MAX_RESULTS
    value = config.model_extra.get("max_results")
    # bool 是 int 子类，需要单独排除
    if isinstance(value, int) and not isinstance(value, bool) and value > 0:
        return value
    return _DEFAULT_MAX_RESULTS


@tool("web_search", parse_docstring=True)
async def web_search_tool(query: str) -> str:
    """Search the web with TinyFish.

    Args:
        query: The search query to look up on the web.
    """
    # 步骤 1：读取 web_search 配置并取出 api_key
    config = get_app_config().get_tool_config("web_search")
    api_key = _resolve_api_key(config)
    if api_key is None:
        return json.dumps({"error": "TinyFish API key is not configured for web_search", "query": query}, ensure_ascii=False)

    # 步骤 2：组装查询参数：必填 query，加上配置里的域名包含/排除过滤
    params: dict[str, str] = {"query": query}
    if config is not None and config.model_extra:
        for key in ("include_domains", "exclude_domains"):
            domains = _format_domains(config.model_extra.get(key))
            if domains is not None:
                params[key] = domains

    # 步骤 3：调用 TinyFish Search API（GET，X-API-Key 鉴权）
    try:
        async with httpx.AsyncClient(timeout=_SEARCH_TIMEOUT_SECONDS) as client:
            response = await client.get(_SEARCH_URL, params=params, headers={"X-API-Key": api_key})
    except httpx.HTTPError as err:
        logger.warning("TinyFish search request failed (%s)", type(err).__name__)
        return json.dumps({"error": f"TinyFish search request failed: {type(err).__name__}", "query": query}, ensure_ascii=False)

    # 步骤 4：非 200 状态返回可读错误
    if response.status_code != 200:
        logger.warning("TinyFish search returned HTTP %s", response.status_code)
        return json.dumps({"error": _extract_error_message(response), "query": query}, ensure_ascii=False)

    # 步骤 5：解析响应并归一化成 title / url / snippet，按 max_results 本地截断
    try:
        payload = response.json()
    except ValueError:
        return json.dumps({"error": _SEARCH_FORMAT_ERROR, "query": query}, ensure_ascii=False)
    results = payload.get("results") if isinstance(payload, dict) else None
    if not isinstance(results, list):
        return json.dumps({"error": _SEARCH_FORMAT_ERROR, "query": query}, ensure_ascii=False)

    normalized_results = [
        {
            "title": result.get("title") or "",
            "url": result.get("url") or "",
            "snippet": result.get("snippet") or "",
        }
        for result in results[: _max_results(config)]
        if isinstance(result, dict)
    ]
    return json.dumps(normalized_results, indent=2, ensure_ascii=False)


@tool("web_fetch", parse_docstring=True)
async def web_fetch_tool(url: str) -> str:
    """Fetch and extract the contents of a web page at a given URL with TinyFish.

    Only fetch exact URLs that were provided directly by the user or returned in results from web_search / web_fetch.
    This tool can NOT access content that requires authentication, such as private pages behind login walls.
    URLs must include the scheme: https://example.com is valid while example.com is invalid.

    Args:
        url: The exact URL to fetch and extract.
    """
    # 步骤 1：读取 web_fetch 配置并取出 api_key
    config = get_app_config().get_tool_config("web_fetch")
    api_key = _resolve_api_key(config)
    if api_key is None:
        return "Error: TinyFish API key is not configured for web_fetch"

    # 步骤 2：调用 TinyFish Fetch API（POST，X-API-Key 鉴权），要求 Markdown 格式正文
    try:
        async with httpx.AsyncClient(timeout=_FETCH_TIMEOUT_SECONDS) as client:
            response = await client.post(
                _FETCH_URL,
                headers={"X-API-Key": api_key, "Content-Type": "application/json"},
                json={"urls": [url], "format": "markdown"},
            )
    except httpx.HTTPError as err:
        logger.warning("TinyFish fetch request failed (%s)", type(err).__name__)
        return f"Error: TinyFish fetch request failed: {type(err).__name__}"

    # 步骤 3：非 200 状态返回 API 的错误信息
    if response.status_code != 200:
        logger.warning("TinyFish fetch returned HTTP %s", response.status_code)
        return f"Error: {_extract_error_message(response)}"

    # 步骤 4：解析响应：先检查 per-URL 错误，再读取第一条结果的标题和正文
    try:
        payload = response.json()
    except ValueError:
        return f"Error: {_FETCH_FORMAT_ERROR}"
    if not isinstance(payload, dict):
        return f"Error: {_FETCH_FORMAT_ERROR}"

    errors = payload.get("errors")
    if isinstance(errors, list) and errors:
        first_error = errors[0]
        if isinstance(first_error, dict) and isinstance(first_error.get("error"), str) and first_error["error"]:
            return f"Error: {first_error['error']}"
        return "Error: Fetch failed"

    results = payload.get("results")
    if not isinstance(results, list) or not results or not isinstance(results[0], dict):
        return "Error: No results found"

    result = results[0]
    # title 可能缺失，回落到 url；text 是 Markdown 正文
    title = result.get("title") or result.get("url") or url
    text = result.get("text")
    if not isinstance(text, str):
        text = "" if text is None else str(text)
    return f"# {title}\n\n{text[:4096]}"
