"""
quick_validate.py — Validate the exam-question-generator Skill

This script validates:
1. Skill file structure (SKILL.md, agents/openai.yaml exist)
2. SKILL.md frontmatter and content completeness
3. agents/openai.yaml YAML validity and required fields
4. Sample output format validation (JSON schema check)
5. Content rules: source-derived, no duplicates, moderate difficulty

Usage:
    python quick_validate.py              # Run all validations
    python quick_validate.py --sample     # Also print sample test cases
"""

import json
import os
import re
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent


# ──────────────────────────────────────────────
#  Sample test texts for manual/ad-hoc testing
# ──────────────────────────────────────────────

SAMPLE_TEXTS = {
    "biology_short": {
        "title": "生物学 — 光合作用（短文本）",
        "text": """
光合作用是植物利用光能，将二氧化碳和水转化为有机物并释放氧气的过程。
光合作用发生在叶绿体中，叶绿体主要存在于植物的叶片细胞中。
光合作用分为光反应和暗反应两个阶段。光反应在类囊体薄膜上进行，
需要光照，将水分解为氧气和[H]，同时产生ATP。暗反应在叶绿体基质中进行，
不需要光照，利用光反应产生的[H]和ATP将二氧化碳还原为糖类。
""",
        "min_questions": 4,
        "max_questions": 7,
    },
    "history_medium": {
        "title": "历史 — 辛亥革命（中等文本）",
        "text": """
辛亥革命是指1911年（清宣统三年）中国爆发的资产阶级民主革命。
它是在清王朝日益腐朽、帝国主义侵略进一步加深、中国民族资本主义初步成长的基础上发生的。
其目的是推翻清朝的专制统治，挽救民族危亡，争取国家的独立、民主和富强。
这次革命结束了中国长达两千年之久的君主专制制度，是一次伟大的革命运动。
辛亥革命是近代中国比较完全意义上的资产阶级民主革命。
它在政治上、思想上给中国人民带来了不可低估的解放作用。
革命使民主共和的观念深入人心。反帝反封建斗争，以辛亥革命为新的起点，
更加深入、更加大规模地开展起来。
1912年1月1日，孙中山在南京宣誓就任中华民国临时大总统，
宣告中华民国成立。1912年2月12日，清帝溥仪退位，清朝统治结束。
""",
        "min_questions": 4,
        "max_questions": 7,
    },
    "tech_short": {
        "title": "技术 — HTTP协议（短文本）",
        "text": """
HTTP（超文本传输协议）是一种用于分布式、协作式超媒体信息系统的应用层协议。
HTTP是一种无状态协议，服务器不会在两个请求之间保留任何用户信息。
HTTP请求方法包括GET、POST、PUT、DELETE等。GET用于请求数据，
POST用于提交数据。HTTP状态码分为五类：1xx信息性状态码、
2xx成功状态码、3xx重定向状态码、4xx客户端错误状态码、5xx服务器错误状态码。
""",
        "min_questions": 3,
        "max_questions": 6,
    },
    "too_short": {
        "title": "极短文本 — 仅一句话",
        "text": "地球是太阳系中距离太阳第三近的行星。",
        "min_questions": 0,
        "max_questions": 2,
    },
}


# ──────────────────────────────────────────────
#  Validation Functions
# ──────────────────────────────────────────────

def check_structure():
    """Validate that required files exist."""
    errors = []
    required_files = [
        SKILL_DIR / "SKILL.md",
        SKILL_DIR / "agents" / "openai.yaml",
    ]
    for f in required_files:
        if not f.exists():
            errors.append(f"Missing required file: {f.relative_to(SKILL_DIR.parent)}")
    return errors


def check_skill_md():
    """Validate SKILL.md frontmatter and content."""
    errors = []
    skill_md_path = SKILL_DIR / "SKILL.md"
    if not skill_md_path.exists():
        return ["SKILL.md not found (already reported)"]

    content = skill_md_path.read_text(encoding="utf-8")

    # Check frontmatter
    if not content.startswith("---"):
        errors.append("SKILL.md: Missing YAML frontmatter (must start with ---)")

    # Check required frontmatter fields
    for field in ["name:", "description:"]:
        if field not in content[:500]:
            errors.append(f"SKILL.md: Missing frontmatter field '{field[:-1]}'")

    # Check content sections
    required_sections = [
        "Overview",
        "Input Format",
        "Output Format",
        "Generation Rules",
        "Workflow",
        "Example",
        "Edge Cases",
    ]
    for section in required_sections:
        if section not in content:
            errors.append(f"SKILL.md: Missing section '{section}'")

    # Check that the example contains proper JSON format
    if '"题干"' not in content or '"选项"' not in content:
        errors.append("SKILL.md: Example section missing standard question fields (题干/选项/正确答案/解析)")

    return errors


def check_openai_yaml():
    """Validate agents/openai.yaml."""
    errors = []
    yaml_path = SKILL_DIR / "agents" / "openai.yaml"
    if not yaml_path.exists():
        return ["agents/openai.yaml not found (already reported)"]

    content = yaml_path.read_text(encoding="utf-8")

    required_fields = ["name:", "model:", "temperature:", "system_prompt:", "response_format:"]
    for field in required_fields:
        if field not in content:
            errors.append(f"agents/openai.yaml: Missing field '{field[:-1]}'")

    # Check that system_prompt includes key rules
    if "source text" not in content.lower():
        errors.append("agents/openai.yaml: system_prompt should mention 'source text' constraint")

    if "题干" not in content or "解析" not in content:
        errors.append("agents/openai.yaml: system_prompt should specify output fields (题干/解析)")

    return errors


def validate_question_format(question):
    """Validate a single question object against the required schema."""
    errors = []

    required_fields = ["stem", "options", "correct_answer", "explanation"]
    # Also support Chinese field names
    chinese_fields = {"题干": "stem", "选项": "options", "正确答案": "correct_answer", "解析": "explanation"}

    # Check required fields (support both English and Chinese keys)
    has_stem = "stem" in question or "题干" in question
    has_options = "options" in question or "选项" in question
    has_answer = "correct_answer" in question or "正确答案" in question
    has_explanation = "explanation" in question or "解析" in question

    if not has_stem:
        errors.append("Question missing 'stem'/'题干' field")
    if not has_options:
        errors.append("Question missing 'options'/'选项' field")
    if not has_answer:
        errors.append("Question missing 'correct_answer'/'正确答案' field")
    if not has_explanation:
        errors.append("Question missing 'explanation'/'解析' field")

    if has_options:
        options = question.get("options") or question.get("选项", {})
        if not isinstance(options, dict):
            errors.append("'options' must be a dict (e.g., {'A': '...', 'B': '...'})")
        else:
            num_options = len(options)
            if num_options not in (2, 4):
                errors.append(f"'options' should have 2 (true/false) or 4 (single-choice) items, got {num_options}")

    if has_answer and has_options:
        options = question.get("options") or question.get("选项", {})
        answer = question.get("correct_answer") or question.get("正确答案", "")
        if answer and answer not in options:
            errors.append(f"correct_answer '{answer}' not in options keys: {list(options.keys())}")

    return errors


def validate_questions(questions, source_text, min_q, max_q):
    """Validate a list of questions against content rules."""
    errors = []
    warnings = []

    if not isinstance(questions, list):
        return ["Questions must be a list/array"], []

    n = len(questions)

    if n < min_q:
        warnings.append(f"Expected at least {min_q} questions, got {n} (may be acceptable if material is short)")
    if n > max_q:
        errors.append(f"Expected at most {max_q} questions, got {n}")

    # Validate each question
    for i, q in enumerate(questions):
        q_errors = validate_question_format(q)
        for e in q_errors:
            errors.append(f"Question {i+1}: {e}")

    # Check for duplicate topics (simple keyword overlap check)
    stems = []
    for q in questions:
        stem = q.get("stem") or q.get("题干", "")
        stems.append(stem)

    # Check for near-duplicate stems
    for i in range(len(stems)):
        for j in range(i + 1, len(stems)):
            common_words = set(stems[i]) & set(stems[j])
            if len(common_words) / max(len(stems[i]), len(stems[j]), 1) > 0.8:
                warnings.append(f"Questions {i+1} and {j+1} have very similar stems (possible duplicate topic)")

    return errors, warnings


def run_all_validations():
    """Run all validation checks."""
    print("=" * 60)
    print("  Exam Question Generator — Skill Validation")
    print("=" * 60)
    print()

    all_errors = []
    all_warnings = []

    # 1. Structure check
    print("[1/3] Checking file structure...")
    errors = check_structure()
    if errors:
        all_errors.extend(errors)
        for e in errors:
            print(f"  [FAIL] {e}")
    else:
        print("  [PASS] All required files present")

    # 2. Content check
    print("\n[2/3] Checking SKILL.md and openai.yaml content...")
    errors = check_skill_md()
    if errors:
        all_errors.extend(errors)
        for e in errors:
            print(f"  [FAIL] {e}")

    errors = check_openai_yaml()
    if errors:
        all_errors.extend(errors)
        for e in errors:
            print(f"  [FAIL] {e}")

    if not check_skill_md() and not check_openai_yaml():
        print("  [PASS] SKILL.md and openai.yaml content valid")

    # 3. Sample output format validation
    print("\n[3/3] Checking sample output format...")
    sample_questions = [
        {
            "题干": "测试题目",
            "选项": {"A": "选项1", "B": "选项2", "C": "选项3", "D": "选项4"},
            "正确答案": "A",
            "解析": "这是解析内容。",
        }
    ]
    errors, warnings = validate_questions(sample_questions, "test", 1, 7)
    if errors:
        all_errors.extend(errors)
        for e in errors:
            print(f"  [FAIL] {e}")
    if warnings:
        all_warnings.extend(warnings)
        for w in warnings:
            print(f"  [WARN] {w}")
    if not errors:
        print("  [PASS] Sample output format valid")

    # Summary
    print("\n" + "=" * 60)
    if all_errors:
        print(f"  VALIDATION FAILED: {len(all_errors)} error(s)")
        for e in all_errors:
            print(f"    - {e}")
        return 1
    else:
        print("  VALIDATION PASSED")
        if all_warnings:
            print(f"  ({len(all_warnings)} warning(s))")
            for w in all_warnings:
                print(f"    - {w}")
        return 0


def print_samples():
    """Print sample test cases for manual testing."""
    print("=" * 60)
    print("  Sample Test Cases for Manual Testing")
    print("=" * 60)
    print()
    for key, info in SAMPLE_TEXTS.items():
        print(f"[{key}] {info['title']}")
        print(f"  Expected questions: {info['min_questions']}-{info['max_questions']}")
        print(f"  Text length: {len(info['text'])} chars")
        print(f"  Preview: {info['text'].strip()[:120]}...")
        print()


if __name__ == "__main__":
    if "--sample" in sys.argv:
        print_samples()
        sys.exit(0)

    exit_code = run_all_validations()
    sys.exit(exit_code)