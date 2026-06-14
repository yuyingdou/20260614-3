"""Skill registry — 7 skills for AI PM Workbench."""
from app.skills.base import SkillDefinition
from app.skills.insight_miner import insight_miner_skill
from app.skills.prd_writer import prd_writer_skill
from app.skills.product_teardown import product_teardown_skill
from app.skills.huashu_design import huashu_design_skill
from app.skills.accelerated_learning import accelerated_learning_skill
from app.skills.article_cowriter import article_cowriter_skill
from app.skills.obsidian_knowledge_saver import knowledge_saver_skill

# All registered skills
ALL_SKILLS: list[SkillDefinition] = [
    insight_miner_skill,
    prd_writer_skill,
    product_teardown_skill,
    huashu_design_skill,
    accelerated_learning_skill,
    article_cowriter_skill,
    knowledge_saver_skill,
]

# Map skill name -> SkillDefinition for quick lookup
SKILL_MAP: dict[str, SkillDefinition] = {s.name: s for s in ALL_SKILLS}
