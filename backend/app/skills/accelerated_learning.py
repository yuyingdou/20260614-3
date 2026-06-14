"""48小时领域加速学习引擎 — 按 AIPM-Skills-main/48h-accelerated-learning 规范实现。

三大阶段:
  Phase 1: 领域全景扫描（三个核心问题 → 领域地图文档）
  Phase 2: 深度攻坚（10个问题逐一回答，教练评估+追问+用户语言捕获）
  Phase 3: 知识串联与总结（重新审视争议+自主总结+生成学习笔记）

核心理念:
  - 教练而非百科——引导用户自己输出理解
  - 捕捉用户自己的语言——总结文档主体来自用户说的话
  - 多session持久化——进度和素材库跨对话保留
"""
from __future__ import annotations
import json
import os
import re
from datetime import datetime
from app.skills.base import SkillDefinition
from app.prompts.accelerated_learning import (
    ACCELERATED_LEARNING_SYSTEM_PROMPT,
    PHASE1_Q1_PROMPT,
    PHASE1_Q2_PROMPT,
    PHASE1_Q3_PROMPT,
    DOMAIN_MAP_TEMPLATE,
    PROGRESS_TEMPLATE,
    SUMMARY_TEMPLATE,
    SEARCH_QUERIES,
    build_learning_context,
)


# ── State persistence ──────────────────────────────────────

def _state_path(session_id: str) -> str:
    from app.config import get_settings
    s = get_settings()
    d = os.path.join(s.artifact_path, session_id)
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, "_learning_state.json")


def _load_state(session_id: str) -> dict:
    path = _state_path(session_id)
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {
        "domain": "",
        "phase": "1",            # 1, 2, 3
        "sub_step": "init",      # init, q1, q2, q3, map_done, deep_dive, summary
        "background": "零基础",
        "goal_level": "能跟专家聊不露怯",
        "q1_content": "",        # Phase 1 Q1 raw output
        "q2_content": "",        # Phase 1 Q2 raw output
        "q3_content": "",        # Phase 1 Q3 raw output
        "questions": [],         # List of 10 depth questions
        "question_progress": {}, # {q_index: {status, mastery, user_words}}
        "user_insights": [],     # Captured user language/analogies/aha moments
        "phase3_summary": "",    # User's own final summary
        "controversies_my_view": "",  # Phase 3 step 1
        "map_saved_path": "",    # Path to domain map file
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

def _save_document(
    session_id: str,
    domain: str,
    filename: str,
    content: str,
    subfolder: str = "",
) -> str | None:
    """Save a learning document and return the relative path."""
    from app.config import get_settings
    settings = get_settings()

    safe_domain = domain.replace("/", "_").replace("\\", "_")[:30]
    folder_name = f"{safe_domain}_48h学习"

    # Category directory
    cat_dir = os.path.join(settings.artifact_path, "learning", folder_name) if not subfolder else os.path.join(settings.artifact_path, "learning", folder_name, subfolder)
    os.makedirs(cat_dir, exist_ok=True)
    cat_path = os.path.join(cat_dir, filename)
    with open(cat_path, "w", encoding="utf-8") as f:
        f.write(content)

    # Session directory
    session_dir = os.path.join(settings.artifact_path, session_id, "learning", folder_name)
    os.makedirs(session_dir, exist_ok=True)
    session_path = os.path.join(session_dir, filename)
    with open(session_path, "w", encoding="utf-8") as f:
        f.write(content)

    rel = f"learning/{folder_name}/{filename}"
    return rel


# ── Web search helper ──────────────────────────────────────

async def _search_domain(domain: str, search_type: str) -> str:
    """Search for learning resources / overview / controversies."""
    queries = SEARCH_QUERIES.get(search_type, [])
    if not queries:
        return ""

    from app.tools.web_scraper import get_scraper
    scraper = get_scraper()
    results_text = ""
    source_id = 0

    for query_template in queries[:3]:
        query = query_template.replace("{domain}", domain)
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

    return f"""
## 🔍 实时搜索数据

以下数据通过实时网络搜索获取，用于辅助学习资料推荐。

{results_text}---
"""


# ── User language capture ──────────────────────────────────

def _capture_user_insight(state: dict, user_message: str):
    """Detect and capture user's own insights/analogies/aha moments."""
    insight_patterns = [
        (r"原来.{0,20}是.{0,30}(?:因为|所以|原因)", "顿悟"),
        (r"啊.{0,5}[我我].{0,10}[懂了明白了理解了知道了]", "顿悟"),
        (r"我之前以为.{0,40}但实际上?", "踩坑"),
        (r"如果用.{0,30}来类比", "类比"),
        (r"我觉得.{0,20}就像是", "类比"),
        (r"换个角度看", "新视角"),
    ]
    for pattern, tag in insight_patterns:
        m = re.search(pattern, user_message)
        if m:
            entry = f"- \"{user_message[:200]}\" ← {tag}"
            if entry not in state.get("user_insights", []):
                state.setdefault("user_insights", []).append(entry)
            break


# ── Phase helpers ──────────────────────────────────────────

def _detect_phase_intent(user_message: str, state: dict) -> str:
    """Detect what the user wants to do based on message and current state."""
    msg = user_message.lower()

    # Phase 3 triggers
    if any(kw in msg for kw in ["总结", "生成总结", "串联", "学习笔记", "写总结"]):
        return "phase3_start"
    if any(kw in msg for kw in ["重新审视争议", "我的判断"]):
        return "phase3_step1"

    # Phase 2 triggers
    if any(kw in msg for kw in ["回答问题", "深度攻坚", "开始回答", "第", "问题"]):
        return "phase2_answer"
    if state.get("phase") == "2":
        return "phase2_continue"

    # Phase 1 triggers
    if state.get("sub_step") == "init":
        return "phase1_init"
    if state.get("phase") == "1":
        return "phase1_continue"

    return "new_learning"


# ── Main skill execution ───────────────────────────────────

async def execute_accelerated_learning(
    user_message: str,
    history: list[dict],
    session_id: str,
    llm_client,
    model: str,
):
    """Execute the 48h accelerated learning flow."""
    state = _load_state(session_id)
    intent = _detect_phase_intent(user_message, state)

    # ── Brand new learning session ──
    if intent == "new_learning" or (state.get("sub_step") == "init" and not state.get("domain")):
        yield {"event": "tool_start", "data": "48小时加速学习引擎已启动"}

        # Extract domain from user message
        domain = ""
        for kw in ["搞懂", "学会", "学习", "了解", "入门", "速成", "掌握", "帮我搞明白"]:
            if kw in user_message:
                parts = user_message.split(kw, 1)
                if len(parts) > 1:
                    domain = parts[1].strip().rstrip("。，.!！?？").lstrip("「《").rstrip("」》")
                    if domain and len(domain) < 30:
                        break
        if not domain:
            domain = user_message[:30].strip()

        state["domain"] = domain
        state["phase"] = "1"
        state["sub_step"] = "init"
        _save_state(session_id, state)

        # Ask clarifying questions
        prompt = (
            f"用户想要快速搞懂「{domain}」。\n\n"
            f"## 用户原话\n{user_message}\n\n"
            f"---\n"
            f"你现在处于Phase 1 Step 1：确认学习目标和背景。\n"
            f"请用1-2个问题快速了解：\n"
            f"1. 用户想搞懂到什么程度？（能跟专家聊不露怯 / 能做出专业判断 / 面试能撑住）\n"
            f"2. 用户有没有相关知识基础？（零基础 / 有点了解 / 相邻领域有经验）\n\n"
            f"记住：这是为了校准后续三个问题的输出深度。不要长篇大论，简洁问完就等用户回答。"
        )

        messages = [
            {"role": "system", "content": ACCELERATED_LEARNING_SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ]

        try:
            stream = await llm_client.chat.completions.create(
                model=model, messages=messages, stream=True,
                temperature=0.7, max_tokens=2048,
            )
            async for chunk in stream:
                delta = chunk.choices[0].delta
                if delta.content:
                    yield {"event": "token", "data": delta.content}
        except Exception as e:
            yield {"event": "error", "data": f"学习引擎出错: {str(e)}"}

        yield {"event": "done"}
        return

    # ── Phase 1 continue (user answered background questions) ──
    if intent in ("phase1_init", "phase1_continue"):
        yield {"event": "tool_start", "data": "加速学习引擎 · Phase 1"}

        # Parse background from user response
        if "零基础" in user_message or "完全不懂" in user_message:
            state["background"] = "零基础"
        elif "了解" in user_message or "知道" in user_message:
            state["background"] = "有一定了解"
        if "面试" in user_message or "撑住" in user_message:
            state["goal_level"] = "面试/开会能撑住"
        elif "专业判断" in user_message or "决策" in user_message:
            state["goal_level"] = "能做出专业判断"
        _save_state(session_id, state)

        # Search for domain overview
        yield {"event": "tool_progress", "data": f"🔍 正在搜索「{state['domain']}」领域资料..."}
        search_results = await _search_domain(state["domain"], "domain_overview")

        # Generate Q1
        yield {"event": "tool_progress", "data": "🧠 正在生成五个核心心智模型..."}
        q1_prompt = PHASE1_Q1_PROMPT.format(
            domain=state["domain"],
            background=f"用户背景: {state['background']}, 目标: {state['goal_level']}",
        )
        context = f"{search_results}\n\n{q1_prompt}" if search_results else q1_prompt

        messages = [
            {"role": "system", "content": ACCELERATED_LEARNING_SYSTEM_PROMPT},
            {"role": "user", "content": context},
        ]

        q1_response = ""
        try:
            stream = await llm_client.chat.completions.create(
                model=model, messages=messages, stream=True,
                temperature=0.7, max_tokens=4096,
            )
            async for chunk in stream:
                delta = chunk.choices[0].delta
                if delta.content:
                    q1_response += delta.content
                    yield {"event": "token", "data": delta.content}
        except Exception as e:
            yield {"event": "error", "data": str(e)}
            yield {"event": "done"}
            return
        state["q1_content"] = q1_response

        # Generate Q2
        yield {"event": "token", "data": "\n\n---\n\n"}
        yield {"event": "tool_progress", "data": "⚡ 正在分析三个核心争议地带..."}
        q2_prompt = PHASE1_Q2_PROMPT.format(
            domain=state["domain"],
            background=f"用户背景: {state['background']}",
        )
        messages = [
            {"role": "system", "content": ACCELERATED_LEARNING_SYSTEM_PROMPT},
            *[{"role": "assistant", "content": q1_response}],
            {"role": "user", "content": q2_prompt},
        ]
        q2_response = ""
        try:
            stream = await llm_client.chat.completions.create(
                model=model, messages=messages, stream=True,
                temperature=0.7, max_tokens=4096,
            )
            async for chunk in stream:
                delta = chunk.choices[0].delta
                if delta.content:
                    q2_response += delta.content
                    yield {"event": "token", "data": delta.content}
        except Exception as e:
            yield {"event": "error", "data": str(e)}
            yield {"event": "done"}
            return
        state["q2_content"] = q2_response

        # Generate Q3
        yield {"event": "token", "data": "\n\n---\n\n"}
        yield {"event": "tool_progress", "data": "❓ 正在生成十个深度检验问题..."}
        q3_prompt = PHASE1_Q3_PROMPT.format(
            domain=state["domain"],
            background=f"用户背景: {state['background']}, 目标: {state['goal_level']}",
        )
        messages = [
            {"role": "system", "content": ACCELERATED_LEARNING_SYSTEM_PROMPT},
            *[{"role": "assistant", "content": q1_response + "\n\n" + q2_response}],
            {"role": "user", "content": q3_prompt},
        ]
        q3_response = ""
        try:
            stream = await llm_client.chat.completions.create(
                model=model, messages=messages, stream=True,
                temperature=0.7, max_tokens=4096,
            )
            async for chunk in stream:
                delta = chunk.choices[0].delta
                if delta.content:
                    q3_response += delta.content
                    yield {"event": "token", "data": delta.content}
        except Exception as e:
            yield {"event": "error", "data": str(e)}
            yield {"event": "done"}
            return
        state["q3_content"] = q3_response

        # Extract 10 questions from Q3 response
        question_lines = re.findall(r'\d+[\.\、\)]\s*(.+)', q3_response)
        if not question_lines:
            question_lines = [l.strip() for l in q3_response.split("\n") if l.strip() and ("?" in l or "？" in l)]
        state["questions"] = question_lines[:10]
        state["question_progress"] = {i: {"status": "未开始", "mastery": "-", "user_words": ""} for i in range(len(question_lines[:10]))}
        state["sub_step"] = "map_done"

        # Save domain map
        resources = "（请在学习过程中逐步补充）"
        map_content = DOMAIN_MAP_TEMPLATE.format(
            domain=state["domain"],
            Q1_CONTENT=q1_response,
            Q2_CONTENT=q2_response,
            Q3_CONTENT=q3_response,
            RESOURCES=resources,
        )
        saved_path = _save_document(session_id, state["domain"], "00_领域地图.md", map_content)
        state["map_saved_path"] = saved_path or ""

        # Save progress file
        progress = PROGRESS_TEMPLATE.format(
            domain=state["domain"],
            phase="2（准备开始）",
            current_position="领域地图已生成，等待开始深度攻坚",
            last_updated=datetime.now().strftime("%Y-%m-%d %H:%M"),
            questions_progress="\n".join(
                f"| {i+1} | {q[:50]}... | 未开始 | - | - |"
                for i, q in enumerate(state["questions"])
            ),
            user_insights="（尚未记录）",
        )
        _save_document(session_id, state["domain"], "01_学习进度.md", progress)

        _save_state(session_id, state)

        yield {
            "event": "tool_result",
            "data": json.dumps({
                "action": "domain_map_saved",
                "file_path": saved_path,
                "message": "✅ 领域地图已生成！你可以开始选择一个问题进入Phase 2深度攻坚了。",
            }, ensure_ascii=False),
        }

        yield {"event": "done"}
        return

    # ── Phase 2 / 3: conversational coaching ──
    current_phase = state.get("phase", "1")

    # Capture user language
    _capture_user_insight(state, user_message)

    learning_context = build_learning_context(history, session_id)
    state_info = (
        f"## 学习状态\n"
        f"- 领域: {state.get('domain', '未知')}\n"
        f"- 背景: {state.get('background', '零基础')}\n"
        f"- 目标: {state.get('goal_level', '能跟专家聊不露怯')}\n"
        f"- 当前Phase: {current_phase}\n"
        f"- 子步骤: {state.get('sub_step', 'unknown')}\n"
        f"- 10个问题: {json.dumps(state.get('questions', []), ensure_ascii=False)}\n"
        f"- 问题进度: {json.dumps(state.get('question_progress', {}), ensure_ascii=False)}\n"
        f"- 用户素材库: {json.dumps(state.get('user_insights', []), ensure_ascii=False)}\n"
    )

    messages = [
        {"role": "system", "content": ACCELERATED_LEARNING_SYSTEM_PROMPT},
        {"role": "user", "content": f"{state_info}\n\n用户说: {user_message}\n\n请按当前Phase的教练角色回应。"},
    ]

    yield {"event": "tool_start", "data": "加速学习引擎"}
    try:
        stream = await llm_client.chat.completions.create(
            model=model, messages=messages, stream=True,
            temperature=0.7, max_tokens=8192,
        )
        full_response = ""
        async for chunk in stream:
            delta = chunk.choices[0].delta
            if delta.content:
                full_response += delta.content
                yield {"event": "token", "data": delta.content}

        # Update progress
        _save_state(session_id, state)
        # Save incremental progress
        progress = PROGRESS_TEMPLATE.format(
            domain=state["domain"],
            phase=current_phase,
            current_position=f"最近交互: {user_message[:60]}",
            last_updated=datetime.now().strftime("%Y-%m-%d %H:%M"),
            questions_progress="\n".join(
                f"| {i+1} | {q[:50]}{'...' if len(q)>50 else ''} | {state['question_progress'].get(str(i), {}).get('status', '未开始')} | {state['question_progress'].get(str(i), {}).get('mastery', '-')} | {state['question_progress'].get(str(i), {}).get('user_words', '-')[:60]} |"
                for i, q in enumerate(state.get("questions", []))
            ),
            user_insights="\n".join(state.get("user_insights", [])[-10:]),
        )
        _save_document(session_id, state["domain"], "01_学习进度.md", progress)

    except Exception as e:
        yield {"event": "error", "data": str(e)}

    yield {"event": "done"}


# ── Skill Definition ───────────────────────────────────────

accelerated_learning_skill = SkillDefinition(
    name="accelerated-learning",
    display_name="48H加速学习",
    description="48小时领域加速学习引擎——三个关键问题建立认知全景图，深度攻坚达到能与专家对话的水平",
    triggers=[
        # 核心触发
        "快速搞懂", "48小时学会", "快速入门", "加速学习", "速成",
        "短时间掌握", "帮我速成", "搞懂", "帮我搞明白",
        # 意图类
        "一无所知但需要快速了解", "面试要聊但我不懂",
        "开会要讨论得补课", "建立全景认知", "知识地图",
        "怎么入门最快", "怎么快速上手",
        # 学习申请
        "我想学", "我要学", "帮我学", "教我",
    ],
    icon="book-open",
    execute=execute_accelerated_learning,
)
