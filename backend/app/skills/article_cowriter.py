"""思敏的AI/产品知识科普长文共创助手 — 按 simin-article-cowriter 规范实现。

五个阶段:
  阶段零: 理解意图（判断状态）
  阶段一: 选题与定位（3个核心问题）
  阶段二: 大纲设计（7部分骨架）
  阶段三: 逐章节共创（核心阶段，6项检查清单）
  阶段四: 全文审查（8点检查）
  阶段五: 输出文档（markdown + YAML frontmatter）

核心理念: 共创而非代写——每步等用户确认，决策权在用户手上。
"""
from __future__ import annotations
import json
import os
import re
from datetime import datetime
from app.skills.base import SkillDefinition
from app.prompts.article_cowriter import (
    ARTICLE_COWRITER_SYSTEM_PROMPT,
    PHASE0_PROMPT,
    SEARCH_QUERIES,
    ARTICLE_OUTPUT_TEMPLATE,
    build_cowriter_context,
)


# ── State persistence ──────────────────────────────────────

def _state_path(session_id: str) -> str:
    from app.config import get_settings
    s = get_settings()
    d = os.path.join(s.artifact_path, session_id)
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, "_cowriter_state.json")


def _load_state(session_id: str) -> dict:
    path = _state_path(session_id)
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {
        "phase": "0",
        "topic": "",
        "core_idea": "",
        "target_audience": "",
        "anchor_scene": "",
        "outline": [],
        "chapters": {},       # {chapter_idx: {title, content, status}}
        "current_chapter": 0,
        "full_draft": "",
        "started_at": datetime.now().isoformat(),
    }


def _save_state(session_id: str, state: dict):
    path = _state_path(session_id)
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, default=str)
    except Exception:
        pass


# ── Document saving ────────────────────────────────────────

def _save_article(session_id: str, title: str, content: str) -> str | None:
    """Save article to learning/articles category."""
    from app.config import get_settings
    settings = get_settings()

    safe_title = title.replace("/", "_").replace("\\", "_")[:50]
    filename = f"{safe_title}.md"

    cat_dir = os.path.join(settings.artifact_path, "learning")
    os.makedirs(cat_dir, exist_ok=True)
    cat_path = os.path.join(cat_dir, filename)
    with open(cat_path, "w", encoding="utf-8") as f:
        f.write(content)

    session_dir = os.path.join(settings.artifact_path, session_id, "articles")
    os.makedirs(session_dir, exist_ok=True)
    session_path = os.path.join(session_dir, filename)
    with open(session_path, "w", encoding="utf-8") as f:
        f.write(content)

    return f"learning/{filename}"


# ── Web search ─────────────────────────────────────────────

async def _search_for_topic(topic: str) -> str:
    """Search for background materials on the topic."""
    from app.tools.web_scraper import get_scraper
    scraper = get_scraper()
    results_text = ""
    source_id = 0

    for query_template in SEARCH_QUERIES.get("background", [])[:3]:
        query = query_template.replace("{topic}", topic)
        try:
            result = await scraper.search(query=query, platforms=["H"], max_results=2)
            for item in result.items:
                source_id += 1
                results_text += (
                    f"  [H{source_id}] **{item.title}**\n"
                    f"    URL: {item.url}\n"
                    f"    摘要: {item.snippet[:300]}\n\n"
                )
        except Exception:
            continue

    if not results_text:
        return ""
    return f"\n## 🔍 搜索资料\n{results_text}---\n"


# ── Main skill execution ───────────────────────────────────

async def execute_article_cowriter(
    user_message: str,
    history: list[dict],
    session_id: str,
    llm_client,
    model: str,
):
    """Execute the article co-writer flow."""
    state = _load_state(session_id)

    # Phase 0: Check if this is a new co-writing session
    is_new = state.get("phase") == "0" and not state.get("topic")

    if is_new:
        yield {"event": "tool_start", "data": "长文共创助手已启动"}

        # Search for background
        topic_raw = user_message
        for kw in ["写一篇关于", "写文章", "写一篇", "讲讲", "聊聊"]:
            if kw in user_message:
                topic_raw = user_message.split(kw, 1)[1].strip().rstrip("。，.!！?？的")[:30]
                break
        state["topic"] = topic_raw[:30]

        # Search for materials
        yield {"event": "tool_progress", "data": f"🔍 正在搜索「{state['topic']}」相关资料..."}
        search_results = await _search_for_topic(state["topic"])
        _save_state(session_id, state)

        # Ask Phase 0 questions
        prompt = PHASE0_PROMPT.format(user_message=user_message)
        context = f"{search_results}\n\n{prompt}" if search_results else prompt

        messages = [
            {"role": "system", "content": ARTICLE_COWRITER_SYSTEM_PROMPT},
            {"role": "user", "content": context},
        ]

        try:
            stream = await llm_client.chat.completions.create(
                model=model, messages=messages, stream=True,
                temperature=0.7, max_tokens=4096,
            )
            async for chunk in stream:
                delta = chunk.choices[0].delta
                if delta.content:
                    yield {"event": "token", "data": delta.content}
        except Exception as e:
            yield {"event": "error", "data": str(e)}

        yield {"event": "done"}
        return

    # ── Continuing conversation: coaching mode ──
    cowriter_context = build_cowriter_context(history, session_id)
    state_info = (
        f"## 共创状态\n"
        f"- 选题: {state.get('topic', '未设定')}\n"
        f"- 阶段: {state.get('phase', '0')}\n"
        f"- 核心观点: {state.get('core_idea', '未设定')}\n"
        f"- 目标读者: {state.get('target_audience', '未设定')}\n"
        f"- 锚定场景: {state.get('anchor_scene', '未设定')}\n"
        f"- 大纲: {json.dumps(state.get('outline', []), ensure_ascii=False)}\n"
        f"- 当前章节: {state.get('current_chapter', 0)}\n"
    )

    messages = [
        {"role": "system", "content": ARTICLE_COWRITER_SYSTEM_PROMPT},
        {"role": "user", "content": f"{state_info}\n\n思敏说: {user_message}\n\n请按当前阶段继续共创。记住：你是搭档不是代写者，每步等确认。"},
    ]

    yield {"event": "tool_start", "data": "长文共创助手"}
    try:
        stream = await llm_client.chat.completions.create(
            model=model, messages=messages, stream=True,
            temperature=0.7, max_tokens=8192,
        )
        async for chunk in stream:
            delta = chunk.choices[0].delta
            if delta.content:
                yield {"event": "token", "data": delta.content}

        _save_state(session_id, state)
    except Exception as e:
        yield {"event": "error", "data": str(e)}

    yield {"event": "done"}


# ── Skill Definition ───────────────────────────────────────

article_cowriter_skill = SkillDefinition(
    name="article-cowriter",
    display_name="长文共创",
    description="思敏的AI/产品知识科普长文共创助手——分步共创模式，陪用户一步步推导、梳理、填充、打磨出一篇可发布的干货长文",
    triggers=[
        "写文章", "写一篇", "写长文", "稿子", "内容共创",
        "帮我梳理一下", "整理成文章", "文章大纲", "审一下",
        "准备一篇", "可以写一篇", "这个话题可以写",
        "想写一篇关于", "帮我理一下思路",
    ],
    icon="pen-line",
    execute=execute_article_cowriter,
)
