from __future__ import annotations

from mcp.server.mcpserver import MCPServer

from dj_website_qa_mcp.context import (
    build_list_body,
    build_save_body,
    filter_items_by_keyword,
    find_title_duplicates,
    get_context,
    summarize_item,
)

mcp = MCPServer("dj-website-qa")


@mcp.tool()
async def list_website_qa(
    title_keyword: str | None = None,
    check_title: str | None = None,
    current_page: int = 1,
    page_size: int = 200,
    status: str = "2",
    programa_item_id: str | None = None,
    include_content: bool = False,
) -> dict:
    """查询官网「客户问答」列表，新建/提交前务必先调用以查重。

    对应接口 projectm/projectmDataItem/listData。
    status 默认 "2"（列表侧已发布）；与保存时 status=1 不同，勿混用。
    title_keyword：按标题/副标题/关键词本地过滤。
    check_title：对待写入标题做疑似重复检测（完全相同或互相包含）。
    include_content=false 时只返回 contentPreview，减小体积。
    """
    ctx = get_context()
    body = build_list_body(
        settings=ctx.settings,
        programa_item_id=programa_item_id,
        status=status,
        current_page=current_page,
        page_size=page_size,
    )
    result = await ctx.client.list_data_items(body)
    data = result.get("data") or {}
    raw_items = list(data.get("items") or [])
    filtered = filter_items_by_keyword(raw_items, title_keyword)
    items = [
        summarize_item(item, include_content=include_content) for item in filtered
    ]
    duplicate_hits = [
        summarize_item(item, include_content=False)
        for item in find_title_duplicates(raw_items, check_title)
    ]
    return {
        "ok": True,
        "resultType": result.get("resultType"),
        "resultMsg": result.get("resultMsg"),
        "programaItemId": body["id"],
        "status": body["status"],
        "currentPage": data.get("currentPage", body["currentPage"]),
        "pageSize": data.get("pageSize", body["pageSize"]),
        "pageCount": data.get("pageCount"),
        "recordCount": data.get("recordCount"),
        "returnedCount": len(items),
        "titleKeyword": title_keyword,
        "checkTitle": check_title,
        "hasLikelyDuplicate": bool(duplicate_hits),
        "likelyDuplicates": duplicate_hits,
        "items": items,
    }


@mcp.tool()
async def staticize_website_qa(
    url: str | None = None,
    method: str = "GET",
) -> dict:
    """触发官网客户问答静态化页面生成。

    默认请求 https://www.dingjiansoft.com/staticHtmlNew?scope=khwd&type=website 。
    发布/更新问答后应调用；save_website_qa 在 status=1 时也会自动触发（可关）。
    """
    ctx = get_context()
    result = await ctx.client.trigger_staticize(url=url, method=method)
    return result


@mcp.tool()
async def save_website_qa(
    title: str,
    content: str,
    sectitle: str = "",
    keywords: str = "",
    meta_description: str = "",
    description: str = "",
    publish_date: str | None = None,
    status: int = 1,
    language: str = "cn",
    is_top: int = 0,
    id: str = "",
    programa_item_id: str | None = None,
    skip_duplicate_check: bool = False,
    skip_staticize: bool = False,
) -> dict:
    """保存鼎尖软件官网「客户问答」条目。

    新建前默认先 list 查重；若标题疑似重复则拒绝写入并返回 likelyDuplicates。
    确认要覆盖/强制新建时传 skip_duplicate_check=true，或更新时传入已有 id。
    title / content 必填。content 支持 HTML；纯文本会自动包成 <p>。
    status: 1=发布（保存侧），0=草稿。列表查询侧已发布多为 2。
    当 status=1 且未 skip_staticize 时，保存成功后自动触发客户问答静态化。
    """
    if not (title or "").strip():
        raise ValueError("title 不能为空")
    if not (content or "").strip():
        raise ValueError("content 不能为空")

    ctx = get_context()
    is_create = not (id or "").strip()

    if is_create and not skip_duplicate_check:
        list_body = build_list_body(
            settings=ctx.settings,
            programa_item_id=programa_item_id,
            page_size=200,
        )
        listed = await ctx.client.list_data_items(list_body)
        raw_items = list((listed.get("data") or {}).get("items") or [])
        dups = find_title_duplicates(raw_items, title)
        if dups:
            return {
                "ok": False,
                "blocked": True,
                "reason": "likely_duplicate",
                "resultMsg": "检测到标题疑似重复，已阻止新建。可改标题、改为更新(id)、或 skip_duplicate_check=true。",
                "likelyDuplicates": [
                    summarize_item(item, include_content=False) for item in dups
                ],
            }

    body = build_save_body(
        title=title,
        content=content,
        settings=ctx.settings,
        id=id,
        sectitle=sectitle,
        keywords=keywords,
        meta_description=meta_description,
        description=description,
        publish_date=publish_date,
        status=status,
        language=language,
        is_top=is_top,
        programa_item_id=programa_item_id,
    )
    result = await ctx.client.save_data_item(body)

    payload: dict = {
        "ok": True,
        "id": result.get("id"),
        "resultType": result.get("resultType"),
        "resultMsg": result.get("resultMsg"),
        "title": body["title"],
        "publishDate": body["publishDate"],
        "programaItemId": body["programaItem"]["id"],
        "status": body["status"],
        "staticize": None,
    }

    should_staticize = (
        int(status) == 1
        and not skip_staticize
        and bool(ctx.settings.dj_website_auto_staticize)
    )
    if should_staticize:
        payload["staticize"] = await ctx.client.trigger_staticize()
    elif skip_staticize or int(status) != 1:
        payload["staticize"] = {
            "ok": None,
            "skipped": True,
            "reason": "skip_staticize" if skip_staticize else "draft_or_not_publish",
        }

    return payload


def run() -> None:
    mcp.run(transport="stdio")
