"""Obsidian 知识库管理与原子笔记沉淀 — 按 AIPM-Skills-main/obsidian-knowledge-saver 规范实现。

四种操作模式:
  Init:  首次使用引导 — 确认配置 → 创建目录结构和系统文件
  Save:  沉淀 — 从对话中提取知识点 → 生成原子笔记 → 用户确认 → 写入
  Ingest: 消化 — 投喂素材 → 讨论 → 提炼原子笔记 → 写入
  Lint:  健康检查 — 扫描知识库 → 生成报告 → 执行修复

核心理念:
  - LLM 负责提炼/整理/交叉引用/索引维护（苦力活）
  - 用户负责策展/提问/思考
  - 严格规则：用户确认前绝不写入文件
"""
from __future__ import annotations
import json
import os
import re
import uuid
from datetime import datetime
from pathlib import Path
from app.skills.base import SkillDefinition
from app.prompts.obsidian_knowledge_saver import (
    KNOWLEDGE_SAVER_SYSTEM_PROMPT,
    INIT_PROMPT_TEMPLATE,
    SAVE_PROMPT_TEMPLATE,
    INGEST_PROMPT_TEMPLATE,
    LINT_PROMPT_TEMPLATE,
    ATOMIC_NOTE_TEMPLATE,
    WIKI_CONFIG_TEMPLATE,
    INDEX_TEMPLATE,
    LOG_ENTRY_TEMPLATE,
    build_save_context,
    build_existing_notes_context,
    build_kb_state_context,
)


# ── Vault path ──────────────────────────────────────────────

def _vault_path() -> str:
    from app.config import get_settings
    s = get_settings()
    p = os.path.join(s.artifact_path, "knowledge")
    os.makedirs(p, exist_ok=True)
    return p


# ── State persistence ──────────────────────────────────────

def _state_path(session_id: str) -> str:
    from app.config import get_settings
    s = get_settings()
    d = os.path.join(s.artifact_path, session_id)
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, "_kb_state.json")


def _load_state(session_id: str) -> dict:
    path = _state_path(session_id)
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {
        "mode": None,              # init / save / ingest / lint
        "step": "start",           # Current step within the mode
        "config": {},              # Wiki config (populated during init or loaded from _wiki-config.md)
        "proposed_notes": [],      # Notes proposed but not yet confirmed
        "pending_action": None,    # Action waiting for user confirmation
        "started_at": datetime.now().isoformat(),
    }


def _save_state(session_id: str, state: dict):
    path = _state_path(session_id)
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, default=str)
    except Exception:
        pass


# ── Vault config management ────────────────────────────────

def _config_path() -> str:
    return os.path.join(_vault_path(), "_wiki-config.md")


def _load_config() -> dict | None:
    """Load wiki config from vault, or None if not initialized."""
    path = _config_path()
    if not os.path.exists(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            content = f.read()
    except Exception:
        return None

    config = {}
    # Parse YAML frontmatter
    fm_match = re.match(r'^---\s*\n(.*?)\n---', content, re.DOTALL)
    # Parse key settings
    for pattern, key in [
        (r'语言偏好[：:]\s*(.+)', 'language'),
        (r'文件命名规范[：:]\s*(.+)', 'naming_convention'),
        (r'嵌套标签[：:]\s*(.+)', 'nested_tags'),
        (r'信息源[：:]\s*(.+?)(?:\n|$)', 'inbox_dir'),
        (r'原子笔记[：:]\s*(.+?)(?:\n|$)', 'atlas_dir'),
        (r'输出文档[：:]\s*(.+?)(?:\n|$)', 'output_dir'),
    ]:
        m = re.search(pattern, content)
        if m:
            config[key] = m.group(1).strip()

    config['_raw'] = content
    config['_initialized'] = True
    return config


def _save_config(config: dict):
    """Write wiki config to vault."""
    content = WIKI_CONFIG_TEMPLATE.format(
        created_date=datetime.now().strftime("%Y-%m-%d"),
        updated_date=datetime.now().strftime("%Y-%m-%d"),
        vault_path=_vault_path(),
        language=config.get("language", "中文"),
        naming_convention=config.get("naming_convention", "语义化命名"),
        inbox_dir=config.get("inbox_dir", "00_收件箱"),
        atlas_dir=config.get("atlas_dir", "10_知识卡片"),
        output_dir=config.get("output_dir", "20_输出文档"),
        secondary_dirs=config.get("secondary_dirs", "（随使用动态创建）"),
        nested_tags=config.get("nested_tags", "是"),
        tag_list=config.get("tag_list", "（随使用动态更新）"),
        default_source_dir=config.get("default_source_dir", "00_收件箱"),
        web_clipper_dir=config.get("web_clipper_dir", "未使用"),
    )
    path = _config_path()
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)

    # Create directories
    for d in [config.get("inbox_dir", "00_收件箱"),
              config.get("atlas_dir", "10_知识卡片"),
              config.get("output_dir", "20_输出文档")]:
        os.makedirs(os.path.join(_vault_path(), d), exist_ok=True)

    # Create _index.md if not exists
    index_path = os.path.join(_vault_path(), "_index.md")
    if not os.path.exists(index_path):
        _update_index(config)

    # Create _log.md if not exists
    log_path = os.path.join(_vault_path(), "_log.md")
    if not os.path.exists(log_path):
        with open(log_path, "w", encoding="utf-8") as f:
            f.write(f"# 操作日志\n\n## [{datetime.now().strftime('%Y-%m-%d %H:%M')}] init | 知识库初始化\n"
                    f"- 新增：_wiki-config.md, _index.md, _log.md\n"
                    f"- 来源：系统初始化\n\n")


# ── Index management ───────────────────────────────────────

def _update_index(config: dict):
    """Regenerate _index.md from current vault contents."""
    vault = _vault_path()
    atlas_dir = config.get("atlas_dir", "10_知识卡片")
    atlas_path = os.path.join(vault, atlas_dir)

    sections = []
    total_notes = 0

    if os.path.isdir(atlas_path):
        for root, dirs, files in os.walk(atlas_path):
            rel_dir = os.path.relpath(root, atlas_path)
            if rel_dir == ".":
                section_name = "根目录"
            else:
                section_name = rel_dir

            md_files = [f for f in files if f.endswith(".md")]
            if not md_files:
                continue

            total_notes += len(md_files)
            lines = [f"## {section_name}\n"]
            for f in sorted(md_files):
                name = f.replace(".md", "")
                # Try to extract first heading for summary
                note_path = os.path.join(root, f)
                summary = ""
                try:
                    with open(note_path, "r", encoding="utf-8") as nf:
                        for line in nf:
                            h_match = re.match(r'^#\s+(.+)', line)
                            if h_match:
                                summary = h_match.group(1)
                                break
                except Exception:
                    pass
                date_str = ""
                try:
                    date_str = datetime.fromtimestamp(os.path.getmtime(note_path)).strftime("%Y-%m-%d")
                except Exception:
                    pass
                lines.append(f"- [[{name}]] - {summary} ({date_str})")
            sections.append("\n".join(lines))

    content = INDEX_TEMPLATE.format(
        total_notes=total_notes,
        last_updated=datetime.now().strftime("%Y-%m-%d %H:%M"),
        category_sections="\n\n".join(sections) if sections else "（暂无笔记）",
    )

    index_path = os.path.join(vault, "_index.md")
    with open(index_path, "w", encoding="utf-8") as f:
        f.write(content)


def _append_log(operation_type: str, summary: str, new_notes: list[str],
                updated_notes: list[str], source: str):
    """Append an entry to _log.md."""
    log_path = os.path.join(_vault_path(), "_log.md")
    new_str = ", ".join(f"[[{n}]]" for n in new_notes) if new_notes else "无"
    updated_str = ", ".join(f"[[{n}]]" for n in updated_notes) if updated_notes else "无"

    entry = LOG_ENTRY_TEMPLATE.format(
        timestamp=datetime.now().strftime("%Y-%m-%d %H:%M"),
        operation_type=operation_type,
        summary=summary,
        new_notes=new_str,
        updated_notes=updated_str,
        source=source,
    )

    with open(log_path, "a", encoding="utf-8") as f:
        f.write(entry + "\n")


# ── Note writing ───────────────────────────────────────────

def _write_atomic_note(config: dict, title: str, content: str, tags: list[str],
                       source: str = "Claude 对话", subfolder: str = "") -> str:
    """Write an atomic note and return its relative path."""
    vault = _vault_path()
    atlas_dir = config.get("atlas_dir", "10_知识卡片")
    naming = config.get("naming_convention", "语义化命名")

    # Determine filename
    safe_title = title.replace("/", "_").replace("\\", "_").replace(":", "：")[:60]
    if naming == "时间戳ID":
        filename = f"{datetime.now().strftime('%Y%m%d%H%M')}-{safe_title}.md"
    elif naming == "日期编号式":
        # Count existing notes for today's date prefix
        today_prefix = datetime.now().strftime("%Y%m%d")
        existing = []
        atlas_path = os.path.join(vault, atlas_dir)
        for root, _, files in os.walk(atlas_path):
            existing.extend([f for f in files if f.startswith(today_prefix)])
        seq = len(existing) + 1
        filename = f"{today_prefix}-{seq:03d}-{safe_title}.md"
    else:
        filename = f"{safe_title}.md"

    # Determine target directory
    if subfolder:
        target_dir = os.path.join(vault, atlas_dir, subfolder)
    else:
        target_dir = os.path.join(vault, atlas_dir)
    os.makedirs(target_dir, exist_ok=True)

    # Avoid overwrite
    filepath = os.path.join(target_dir, filename)
    base, ext = os.path.splitext(filename)
    counter = 1
    while os.path.exists(filepath):
        filepath = os.path.join(target_dir, f"{base}_{counter}{ext}")
        counter += 1

    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)

    return os.path.relpath(filepath, _vault_path()).replace("\\", "/")


# ── Vault scanning (for lint) ──────────────────────────────

def _scan_vault(config: dict) -> dict:
    """Scan the knowledge base and return structure info."""
    vault = _vault_path()
    atlas_dir = config.get("atlas_dir", "10_知识卡片")
    atlas_path = os.path.join(vault, atlas_dir)

    result = {
        "total_notes": 0,
        "total_dirs": 0,
        "total_tags": 0,
        "dirs": [],
        "notes": [],
        "tags": {},
        "broken_links": [],
        "orphan_notes": [],
    }

    if not os.path.isdir(atlas_path):
        return result

    all_notes = {}  # title -> filepath
    all_links = {}  # title -> [links]

    for root, dirs, files in os.walk(atlas_path):
        rel_dir = os.path.relpath(root, atlas_path)
        md_files = [f for f in files if f.endswith(".md")]
        if md_files:
            result["total_dirs"] += 1
            result["dirs"].append({
                "path": rel_dir if rel_dir != "." else atlas_dir,
                "file_count": len(md_files),
            })

        for f in md_files:
            result["total_notes"] += 1
            note_path = os.path.join(root, f)
            note_title = f.replace(".md", "")
            all_notes[note_title] = note_path

            try:
                with open(note_path, "r", encoding="utf-8") as nf:
                    note_content = nf.read()
            except Exception:
                note_content = ""

            # Extract tags
            tags = re.findall(r'(?:^|\s)#([\w/一-鿿-]+)', note_content)
            for t in tags:
                result["tags"][t] = result["tags"].get(t, 0) + 1

            # Extract links
            links = re.findall(r'\[\[([^\]|#]+)(?:[#|][^\]]+)?\]\]', note_content)
            all_links[note_title] = links

            result["notes"].append({
                "title": note_title,
                "path": os.path.relpath(note_path, vault).replace("\\", "/"),
                "tags": tags,
                "links": links,
            })

    result["total_tags"] = len(result["tags"])

    # Find broken links
    for title, links in all_links.items():
        for link in links:
            if link not in all_notes:
                result["broken_links"].append({
                    "from": title,
                    "to": link,
                })

    # Find orphan notes (no incoming links, no outgoing links)
    all_linked_to = set()
    for links in all_links.values():
        all_linked_to.update(links)
    for title, links in all_links.items():
        if not links and title not in all_linked_to:
            result["orphan_notes"].append(title)

    return result


# ── Mode detection ─────────────────────────────────────────

def _detect_mode(user_message: str, state: dict) -> str:
    """Detect which operation mode the user wants."""
    msg = user_message.lower()

    # Check if vault is initialized
    config = _load_config()
    if not config:
        # Not initialized yet
        if any(kw in msg for kw in ["初始化", "开始使用", "设置知识库", "setup", "init"]):
            return "init"
        # Any knowledge-related request triggers init first
        if any(kw in msg for kw in [
            "沉淀", "知识库", "存到知识库", "记到笔记", "写入obsidian", "obsidian",
            "帮我整理", "帮我记", "帮我存", "消化", "ingest", "lint", "健康检查",
            "知识管理", "原子笔记", "笔记",
        ]):
            return "init"
        return "unknown"

    # Already initialized — detect specific mode
    if state.get("pending_action") == "confirm_save":
        if any(kw in msg for kw in ["确认", "可以", "好的", "写入", "保存", "行", "ok", "yes", "对", "没错", "没问题"]):
            return "confirm_save"
        if any(kw in msg for kw in ["修改", "调整", "换", "改一下", "不要", "取消"]):
            return "modify_notes"

    if state.get("pending_action") == "confirm_init":
        if any(kw in msg for kw in ["确认", "可以", "好的", "行", "ok", "yes", "对"]):
            return "confirm_init"

    if any(kw in msg for kw in ["lint", "健康检查", "检查知识库", "知识库健康", "看看知识库"]):
        return "lint"

    if any(kw in msg for kw in ["消化", "ingest", "帮我整理这篇文章", "帮我消化", "提炼这篇文章"]):
        return "ingest"

    if any(kw in msg for kw in [
        "沉淀", "帮我沉淀", "存到知识库", "记到笔记", "帮我记一下", "帮我存下来",
        "沉淀一下", "这个对话帮我记", "写入obsidian", "存到ob",
    ]):
        return "save"

    # If user is in the middle of init flow
    if state.get("mode") == "init" and state.get("step") != "done":
        return "init_continue"

    return "unknown"


# ── Main skill execution ───────────────────────────────────

async def execute_knowledge_saver(
    user_message: str,
    history: list[dict],
    session_id: str,
    llm_client,
    model: str,
):
    """Execute the knowledge saver workflow."""
    state = _load_state(session_id)
    config = _load_config()

    # Populate state config if vault is initialized
    if config:
        state["config"] = config

    mode = _detect_mode(user_message, state)

    # ── Unknown / General chat about knowledge ──
    if mode == "unknown":
        yield {"event": "tool_start", "data": "Obsidian 知识库助手"}
        prompt = (
            "用户提到了知识管理相关的内容，但知识库尚未初始化，且不是明确的知识库操作请求。\n"
            "请简短地告诉用户：你可以帮助管理知识库（沉淀对话、消化素材、健康检查），"
            "如果需要使用，请说「初始化知识库」来开始设置。"
        )
        messages = [
            {"role": "system", "content": KNOWLEDGE_SAVER_SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ]
        try:
            stream = await llm_client.chat.completions.create(
                model=model, messages=messages, stream=True,
                temperature=0.7, max_tokens=1024,
            )
            async for chunk in stream:
                delta = chunk.choices[0].delta
                if delta.content:
                    yield {"event": "token", "data": delta.content}
        except Exception as e:
            yield {"event": "error", "data": f"知识库助手出错: {str(e)}"}
        yield {"event": "done"}
        return

    # ── INIT MODE ──────────────────────────────────────────
    if mode == "init":
        yield {"event": "tool_start", "data": "📚 Obsidian 知识库 · 初始化"}
        state["mode"] = "init"
        state["step"] = "ask_language"
        _save_state(session_id, state)

        messages = [
            {"role": "system", "content": KNOWLEDGE_SAVER_SYSTEM_PROMPT},
            {"role": "user", "content": INIT_PROMPT_TEMPLATE},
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
            yield {"event": "error", "data": f"初始化出错: {str(e)}"}

        yield {"event": "done"}
        return

    # ── INIT CONTINUE ──────────────────────────────────────
    if mode == "init_continue":
        yield {"event": "tool_start", "data": "📚 Obsidian 知识库 · 初始化"}

        # Build context with user's answers so far
        context = (
            f"用户对初始化问题的回答：\n{user_message}\n\n"
            f"当前步骤：{state.get('step', 'start')}\n\n"
            "请根据用户的回答，继续下一个初始化步骤。"
            "如果所有配置项（语言、目录命名、文件命名规范、标签策略）都已确认，"
            "请汇总所有配置，展示给用户最终确认，然后说'请确认以上配置，我将创建知识库'。"
        )

        messages = [
            {"role": "system", "content": KNOWLEDGE_SAVER_SYSTEM_PROMPT},
            {"role": "user", "content": context},
        ]

        full_response = ""
        try:
            stream = await llm_client.chat.completions.create(
                model=model, messages=messages, stream=True,
                temperature=0.7, max_tokens=2048,
            )
            async for chunk in stream:
                delta = chunk.choices[0].delta
                if delta.content:
                    full_response += delta.content
                    yield {"event": "token", "data": delta.content}
        except Exception as e:
            yield {"event": "error", "data": str(e)}
            yield {"event": "done"}
            return

        # Check if LLM is asking for final confirmation
        if any(kw in full_response for kw in ["确认以上配置", "确认配置", "我将创建", "开始创建"]):
            state["pending_action"] = "confirm_init"
            # Try to parse config from response
            parsed_config = _parse_config_from_response(full_response, user_message)
            if parsed_config:
                state["config"] = parsed_config
            state["step"] = "awaiting_confirm"
        else:
            # Progress through init steps
            current_step = state.get("step", "start")
            if current_step == "ask_language":
                state["step"] = "ask_dirs"
            elif current_step == "ask_dirs":
                state["step"] = "ask_naming"
            elif current_step == "ask_naming":
                state["step"] = "ask_tags"
            elif current_step == "ask_tags":
                state["step"] = "confirm"

        _save_state(session_id, state)
        yield {"event": "done"}
        return

    # ── CONFIRM INIT ───────────────────────────────────────
    if mode == "confirm_init":
        yield {"event": "tool_start", "data": "📚 正在创建知识库..."}

        merged_config = {
            "language": state.get("config", {}).get("language", "中文"),
            "naming_convention": state.get("config", {}).get("naming_convention", "语义化命名"),
            "inbox_dir": state.get("config", {}).get("inbox_dir", "00_收件箱"),
            "atlas_dir": state.get("config", {}).get("atlas_dir", "10_知识卡片"),
            "output_dir": state.get("config", {}).get("output_dir", "20_输出文档"),
            "nested_tags": state.get("config", {}).get("nested_tags", "是"),
            "secondary_dirs": "",
            "tag_list": "",
            "default_source_dir": state.get("config", {}).get("inbox_dir", "00_收件箱"),
            "web_clipper_dir": "未使用",
        }

        try:
            _save_config(merged_config)
            state["config"] = merged_config
            state["mode"] = "init"
            state["step"] = "done"
            state["pending_action"] = None
            _save_state(session_id, state)

            yield {"event": "token", "data": (
                "\n\n✅ **知识库初始化完成！**\n\n"
                f"- 📂 知识库路径：`{_vault_path()}`\n"
                f"- 📝 语言偏好：{merged_config['language']}\n"
                f"- 📁 信息源目录：`{merged_config['inbox_dir']}/`\n"
                f"- 🗂️ 原子笔记目录：`{merged_config['atlas_dir']}/`\n"
                f"- 📄 输出文档目录：`{merged_config['output_dir']}/`\n\n"
                "**如何使用：**\n"
                "- 💾 **沉淀对话**：对话结束后说「帮我沉淀」\n"
                "- 📥 **消化素材**：投喂文章后说「帮我消化这个」\n"
                "- 🔍 **健康检查**：说「lint一下知识库」\n\n"
                "知识库文件可在左侧文件管理的「📚 知识库」分类中查看。"
            )}

            yield {
                "event": "tool_result",
                "data": json.dumps({
                    "action": "kb_initialized",
                    "vault_path": _vault_path(),
                    "config": merged_config,
                    "message": "知识库初始化完成",
                }, ensure_ascii=False),
            }
        except Exception as e:
            yield {"event": "error", "data": f"创建知识库失败: {str(e)}"}

        yield {"event": "done"}
        return

    # ── SAVE MODE ──────────────────────────────────────────
    if mode == "save":
        yield {"event": "tool_start", "data": "💾 知识库沉淀 · 分析对话中..."}

        # Get existing notes context
        existing_notes = []
        if config:
            vault_scan = _scan_vault(config)
            existing_notes = [{"title": n["title"], "summary": ""} for n in vault_scan.get("notes", [])]

        conversation_text = build_save_context(history)
        existing_context = build_existing_notes_context(existing_notes)

        prompt = SAVE_PROMPT_TEMPLATE.format(
            conversation_history=conversation_text,
            existing_notes_context=existing_context,
        )

        messages = [
            {"role": "system", "content": KNOWLEDGE_SAVER_SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ]

        full_response = ""
        try:
            stream = await llm_client.chat.completions.create(
                model=model, messages=messages, stream=True,
                temperature=0.7, max_tokens=4096,
            )
            async for chunk in stream:
                delta = chunk.choices[0].delta
                if delta.content:
                    full_response += delta.content
                    yield {"event": "token", "data": delta.content}
        except Exception as e:
            yield {"event": "error", "data": f"沉淀分析出错: {str(e)}"}
            yield {"event": "done"}
            return

        # Try to parse proposed notes from response
        proposed = _parse_proposed_notes(full_response)
        state["proposed_notes"] = proposed
        state["mode"] = "save"
        state["step"] = "awaiting_confirm"
        state["pending_action"] = "confirm_save"
        _save_state(session_id, state)

        if proposed:
            yield {
                "event": "tool_result",
                "data": json.dumps({
                    "action": "proposed_notes",
                    "count": len(proposed),
                    "notes": proposed,
                    "message": f"已生成 {len(proposed)} 条原子笔记草案，请确认后写入",
                }, ensure_ascii=False),
            }

        yield {"event": "done"}
        return

    # ── CONFIRM SAVE ───────────────────────────────────────
    if mode == "confirm_save":
        yield {"event": "tool_start", "data": "💾 正在写入原子笔记..."}

        if not config:
            yield {"event": "error", "data": "知识库未初始化，请先说「初始化知识库」"}
            yield {"event": "done"}
            return

        proposed = state.get("proposed_notes", [])
        if not proposed:
            # Try to parse from last assistant message in history
            for msg in reversed(history):
                if msg.get("role") == "assistant":
                    proposed = _parse_proposed_notes(msg.get("content", ""))
                    if proposed:
                        break

        if not proposed:
            yield {"event": "token", "data": "未找到待写入的笔记。请先说「帮我沉淀」来生成笔记草案。"}
            yield {"event": "done"}
            return

        saved_notes = []
        try:
            for note in proposed:
                title = note.get("title", "未命名笔记")
                tags_list = note.get("tags", [])
                source = note.get("source", "Claude 对话")

                # Build note content
                note_content = ATOMIC_NOTE_TEMPLATE.format(
                    created_date=datetime.now().strftime("%Y-%m-%d"),
                    updated_date=datetime.now().strftime("%Y-%m-%d"),
                    source=source,
                    tags="\n".join(f"  - {t}" for t in tags_list),
                    title=title,
                    core_insight=note.get("core_insight", ""),
                    detailed_content=note.get("detailed_content", ""),
                    quote_block=note.get("quote_block", ""),
                    related_notes="\n".join(f"- [[{r}]]" for r in note.get("related_notes", [])),
                )

                rel_path = _write_atomic_note(
                    config, title, note_content, tags_list, source,
                    subfolder=note.get("subfolder", ""),
                )
                saved_notes.append({"title": title, "path": rel_path})

            # Update index and log
            _update_index(config)
            _append_log(
                operation_type="save",
                summary=f"沉淀 {len(saved_notes)} 条原子笔记",
                new_notes=[n["title"] for n in saved_notes],
                updated_notes=[],
                source="Claude 对话",
            )

            state["proposed_notes"] = []
            state["pending_action"] = None
            state["step"] = "done"
            _save_state(session_id, state)

            notes_list = "\n".join(
                f"- 📝 **{n['title']}** → `{n['path']}`"
                for n in saved_notes
            )
            yield {"event": "token", "data": (
                f"\n\n✅ **已写入 {len(saved_notes)} 条原子笔记！**\n\n{notes_list}\n\n"
                f"笔记已保存到知识库，可在左侧文件管理的「📚 知识库」分类中查看。"
            )}

            yield {
                "event": "tool_result",
                "data": json.dumps({
                    "action": "notes_saved",
                    "count": len(saved_notes),
                    "notes": saved_notes,
                    "message": f"已写入 {len(saved_notes)} 条原子笔记",
                }, ensure_ascii=False),
            }
        except Exception as e:
            yield {"event": "error", "data": f"写入笔记失败: {str(e)}"}

        yield {"event": "done"}
        return

    # ── MODIFY NOTES ───────────────────────────────────────
    if mode == "modify_notes":
        yield {"event": "tool_start", "data": "💾 修改笔记草案"}
        state["pending_action"] = None
        state["step"] = "modifying"
        _save_state(session_id, state)

        messages = [
            {"role": "system", "content": KNOWLEDGE_SAVER_SYSTEM_PROMPT},
            {"role": "user", "content": (
                f"用户想修改之前提出的笔记草案。\n"
                f"用户说：{user_message}\n\n"
                f"之前的笔记草案：\n{json.dumps(state.get('proposed_notes', []), ensure_ascii=False)}\n\n"
                f"请根据用户的修改意见调整笔记，重新展示完整的笔记草案，等待用户确认。"
            )},
        ]

        full_response = ""
        try:
            stream = await llm_client.chat.completions.create(
                model=model, messages=messages, stream=True,
                temperature=0.7, max_tokens=4096,
            )
            async for chunk in stream:
                delta = chunk.choices[0].delta
                if delta.content:
                    full_response += delta.content
                    yield {"event": "token", "data": delta.content}
        except Exception as e:
            yield {"event": "error", "data": str(e)}
            yield {"event": "done"}
            return

        proposed = _parse_proposed_notes(full_response)
        if proposed:
            state["proposed_notes"] = proposed
        state["pending_action"] = "confirm_save"
        state["step"] = "awaiting_confirm"
        _save_state(session_id, state)

        if proposed:
            yield {
                "event": "tool_result",
                "data": json.dumps({
                    "action": "proposed_notes",
                    "count": len(proposed),
                    "notes": proposed,
                    "message": f"已更新 {len(proposed)} 条笔记草案，请确认",
                }, ensure_ascii=False),
            }

        yield {"event": "done"}
        return

    # ── INGEST MODE ────────────────────────────────────────
    if mode == "ingest":
        yield {"event": "tool_start", "data": "📥 知识库消化 · 分析素材中..."}

        existing_notes = []
        if config:
            vault_scan = _scan_vault(config)
            existing_notes = [{"title": n["title"], "summary": ""} for n in vault_scan.get("notes", [])]

        existing_context = build_existing_notes_context(existing_notes)

        prompt = INGEST_PROMPT_TEMPLATE.format(
            source_material=user_message,
            existing_notes_context=existing_context,
        )

        messages = [
            {"role": "system", "content": KNOWLEDGE_SAVER_SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ]

        full_response = ""
        try:
            stream = await llm_client.chat.completions.create(
                model=model, messages=messages, stream=True,
                temperature=0.7, max_tokens=4096,
            )
            async for chunk in stream:
                delta = chunk.choices[0].delta
                if delta.content:
                    full_response += delta.content
                    yield {"event": "token", "data": delta.content}
        except Exception as e:
            yield {"event": "error", "data": f"消化分析出错: {str(e)}"}
            yield {"event": "done"}
            return

        proposed = _parse_proposed_notes(full_response)
        state["proposed_notes"] = proposed
        state["mode"] = "ingest"
        state["step"] = "awaiting_confirm"
        state["pending_action"] = "confirm_save"
        _save_state(session_id, state)

        if proposed:
            yield {
                "event": "tool_result",
                "data": json.dumps({
                    "action": "proposed_notes",
                    "count": len(proposed),
                    "notes": proposed,
                    "message": f"已从素材中提炼 {len(proposed)} 条原子笔记草案，请确认后写入",
                }, ensure_ascii=False),
            }

        yield {"event": "done"}
        return

    # ── LINT MODE ──────────────────────────────────────────
    if mode == "lint":
        yield {"event": "tool_start", "data": "🔍 知识库健康检查中..."}

        if not config:
            yield {"event": "token", "data": "知识库尚未初始化。请先说「初始化知识库」来开始使用。"}
            yield {"event": "done"}
            return

        try:
            vault_state = _scan_vault(config)
            kb_context = build_kb_state_context(vault_state)

            # Add detailed findings
            kb_context += f"\n\n### 详细数据\n"
            kb_context += f"\n**孤立笔记**（无任何链接）：\n"
            if vault_state.get("orphan_notes"):
                kb_context += "\n".join(f"- {n}" for n in vault_state["orphan_notes"])
            else:
                kb_context += "无"

            kb_context += f"\n\n**断裂链接**：\n"
            if vault_state.get("broken_links"):
                kb_context += "\n".join(
                    f"- [[{b['from']}]] → [[{b['to']}]]（不存在）"
                    for b in vault_state["broken_links"]
                )
            else:
                kb_context += "无"

            kb_context += f"\n\n**标签使用情况**：\n"
            if vault_state.get("tags"):
                kb_context += "\n".join(
                    f"- #{tag}: {count}次"
                    for tag, count in sorted(vault_state["tags"].items(), key=lambda x: -x[1])
                )
            else:
                kb_context += "无标签"

            prompt = LINT_PROMPT_TEMPLATE.format(knowledge_base_state=kb_context)

        except Exception as e:
            prompt = LINT_PROMPT_TEMPLATE.format(
                knowledge_base_state=f"扫描知识库时出错: {str(e)}"
            )

        messages = [
            {"role": "system", "content": KNOWLEDGE_SAVER_SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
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
            yield {"event": "error", "data": f"健康检查出错: {str(e)}"}

        state["mode"] = "lint"
        state["step"] = "report_generated"
        _save_state(session_id, state)

        yield {"event": "done"}
        return

    # ── Fallback ───────────────────────────────────────────
    yield {"event": "tool_start", "data": "知识库助手"}
    messages = [
        {"role": "system", "content": KNOWLEDGE_SAVER_SYSTEM_PROMPT},
        {"role": "user", "content": user_message},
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
        yield {"event": "error", "data": str(e)}
    yield {"event": "done"}


# ── Note parsing helpers ───────────────────────────────────

def _parse_proposed_notes(response: str) -> list[dict]:
    """Try to parse proposed atomic notes from an LLM response."""
    notes = []

    # Pattern 1: Markdown headings with "笔记" or "Note" in them
    # Look for sections that contain frontmatter-like structures
    note_blocks = re.split(r'\n(?=#{1,3}\s+(?:笔记|Note|📝|📄|\d+[\.\)]\s*))', response)

    if len(note_blocks) <= 1:
        # Try splitting by --- fences which might separate notes
        note_blocks = re.split(r'\n---\n', response)

    if len(note_blocks) <= 1:
        # Try splitting by double newline after frontmatter patterns
        note_blocks = re.split(r'\n(?=---\ncreated:)', response)

    for block in note_blocks:
        if len(block.strip()) < 20:
            continue

        note = {}

        # Extract title
        title_match = re.search(r'(?:^|\n)#{1,3}\s+(.+?)(?:\n|$)', block)
        if title_match:
            title = title_match.group(1).strip()
            # Remove leading numbers/emoji
            title = re.sub(r'^(?:笔记\s*[：:]\s*|\d+[\.\)]\s*|📝\s*|📄\s*)', '', title)
            note["title"] = title

        # Extract tags
        tags = []
        tag_section = re.search(r'(?:tags|标签)[：:]\s*\n((?:\s{2}-[^\n]+\n?)+)', block, re.IGNORECASE)
        if tag_section:
            tags = re.findall(r'-\s*(.+?)(?:\n|$)', tag_section.group(1))
        else:
            # Look for inline tags #tag
            tags = re.findall(r'#([\w/一-鿿-]+)', block)
        note["tags"] = tags[:10]  # Max 10 tags

        # Extract source
        source_match = re.search(r'(?:source|来源)[：:]\s*(.+?)(?:\n|$)', block, re.IGNORECASE)
        note["source"] = source_match.group(1).strip() if source_match else "Claude 对话"

        # Extract core insight (first substantial paragraph after title)
        lines = block.split("\n")
        core_lines = []
        in_metadata = True
        for line in lines:
            if in_metadata:
                if re.match(r'^(?:---|created|updated|source|tags|title)[\s:]', line, re.IGNORECASE):
                    continue
                in_metadata = False
            if line.strip().startswith("#"):
                continue
            if line.strip().startswith("## ") or line.strip().startswith("### "):
                break
            if line.strip():
                core_lines.append(line.strip())
            if len("\n".join(core_lines)) > 200:
                break
        note["core_insight"] = "\n\n".join(core_lines) if core_lines else ""

        # Extract detailed content
        detail_match = re.search(
            r'(?:##\s*展开说明|##\s*详细内容|##\s*背景)(.*?)(?=##\s*(?:关联|相关|引用|原始)|$)',
            block, re.DOTALL
        )
        note["detailed_content"] = detail_match.group(1).strip() if detail_match else ""

        # Extract quote block
        quote_match = re.search(
            r'(?:>\s*\[!quote\].*?(?:\n>.*?)*)',
            block, re.DOTALL
        )
        note["quote_block"] = quote_match.group(0).strip() if quote_match else ""

        # Extract related notes
        related = re.findall(r'\[\[([^\]]+)\]\]', block)
        note["related_notes"] = related[:10]

        if note.get("title") or note.get("core_insight"):
            notes.append(note)

    return notes


def _parse_config_from_response(response: str, user_message: str) -> dict:
    """Try to parse wiki config from LLM response and user messages."""
    config = {}

    # Language
    if "中文" in user_message:
        config["language"] = "中文"
    elif "英文" in user_message or "English" in user_message:
        config["language"] = "英文"
    else:
        config["language"] = "中文"  # Default

    # Naming convention
    if "语义化" in user_message:
        config["naming_convention"] = "语义化命名"
    elif "时间戳" in user_message:
        config["naming_convention"] = "时间戳ID"
    elif "日期编号" in user_message:
        config["naming_convention"] = "日期编号式"
    else:
        config["naming_convention"] = "语义化命名"

    # Nested tags
    if "嵌套" in user_message:
        config["nested_tags"] = "是" if "不" not in user_message else "否"
    else:
        config["nested_tags"] = "是"

    # Directories
    if "Inbox" in user_message or "inbox" in user_message:
        config["inbox_dir"] = "00_Inbox"
    else:
        config["inbox_dir"] = "00_收件箱"

    if "Atlas" in user_message or "atlas" in user_message:
        config["atlas_dir"] = "10_Atlas"
    elif "知识卡片" in user_message:
        config["atlas_dir"] = "10_知识卡片"
    else:
        config["atlas_dir"] = "10_知识卡片"

    if "Output" in user_message or "output" in user_message:
        config["output_dir"] = "20_Output"
    elif "输出" in user_message:
        config["output_dir"] = "20_输出文档"
    else:
        config["output_dir"] = "20_输出文档"

    return config


# ── Skill Definition ───────────────────────────────────────

knowledge_saver_skill = SkillDefinition(
    name="obsidian-knowledge-saver",
    display_name="知识库沉淀",
    description="Obsidian 原子知识库管理——从对话中提炼原子笔记、消化素材、维护知识库健康",
    triggers=[
        # 沉淀触发
        "沉淀", "帮我沉淀", "存到知识库", "记到笔记", "帮我记一下",
        "帮我存下来", "沉淀一下", "这个对话帮我记", "写入obsidian",
        "存到ob", "帮我整理到ob", "写到ob",
        # 消化触发
        "帮我消化", "提炼这篇文章", "ingest", "帮我整理这篇文章",
        # 健康检查
        "lint", "知识库健康", "检查知识库", "看看知识库有什么问题",
        # 初始化
        "初始化知识库", "设置知识库", "开始使用知识库",
        # 通用
        "知识库", "原子笔记", "知识管理",
    ],
    icon="brain",
    execute=execute_knowledge_saver,
)
