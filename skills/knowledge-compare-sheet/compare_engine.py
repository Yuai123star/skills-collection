"""Knowledge Compare Sheet — core engine.

Extracts closely-related concepts from study notes / technical text and renders
a standard Markdown comparison table (dimensions: 核心定义 / 相同点 / 不同点 /
适用场景).

Fidelity rules (hard):
- every cell is a quote or trimmed substring of a source sentence, tagged with
  its sentence index "(S<n>)" — nothing is fabricated;
- only concepts that actually appear in the text are compared;
- rows with no information for ANY concept are dropped; a concept with no
  information in a given row shows "原文未提及" instead of padded guesses;
- fewer than 2 comparable concepts -> no table, only an explanation.

This is the offline rule-based implementation. The LLM-powered variant lives in
agents/openai.yaml (prompt_template) and follows the same fidelity rules.
"""
from __future__ import annotations

import re
from typing import Dict, List, Optional

# --------------------------------------------------------------------------
# Text segmentation
# --------------------------------------------------------------------------

_SENT_END = re.compile(r'[。！？!?\n]')


def split_sentences(text: str) -> List[str]:
    """Split text into sentences, keeping original wording (whitespace trimmed)."""
    parts = _SENT_END.split(text)
    sentences = []
    for p in parts:
        p = p.strip().strip('|').strip()
        if p:
            sentences.append(p)
    return sentences


# --------------------------------------------------------------------------
# Concept extraction
# --------------------------------------------------------------------------

# 多字功能词：一旦出现在候选概念里（任意位置），说明它不是真正的术语
# （如 "UDP 都是传输层协议"、"with 语句管理资源的获取"）
_MULTI_FUNC = (
    '都是', '通过', '提供', '支持', '使用', '用于', '适用', '适合', '需要',
    '可以', '进行', '实现', '称为', '叫做', '表示', '作为', '其中', '以及',
    '并且', '例如', '比如', '常见', '主要', '不同', '相同', '区别', '特点',
    '方式', '方法', '情况', '时候', '场景', '作用', '功能', '特性', '系统',
    '协议', '应用', '结构', '之间', '相比', '相对', '各自', '分别',
    '前者', '后者', '更加', '不会', '不能', '无需', '没有', '采用', '强调',
    '基于', '面向', '可靠', '实时', '固定', '灵活', '精确', '多次', '每次',
    '的', '之一', '关注', '是否', '是', '等待',
)
_FUNC_RE = re.compile(r'(?:%s)' % '|'.join(map(re.escape, sorted(_MULTI_FUNC, key=len, reverse=True))))

# 单字强功能词：候选串首尾出现即拒绝（"都涉及调用方" -> 拒；方位字如
# "上下文管理器" 的 "上/下" 不在此列，避免误伤）
_SINGLE_EDGE = set(
    '的是了在为于用以或被把让使会能将从到对和与而但且并等之其'
    '这那也很最较仅只更都不没无有做给跟向'
)

# 术语后缀：名词性、常作为对比主体的结尾（用于“强信号”筛选）
_TERM_SUFFIX = (
    '数据库', '管理器', '协议', '系统', '机制', '模型', '结构', '框架',
    '引擎', '服务', '接口', '语言', '事务', '类型', '对象', '网络',
    '器', '库', '机', '流', '表',
)
_LATIN_TERM = re.compile(r'[A-Za-z][A-Za-z0-9 .\-_]{1,30}')


def _is_term(s: str) -> bool:
    s = s.strip()
    if len(s) < 2 or len(s) > 24:
        return False
    if _FUNC_RE.search(s):
        return False
    if s[0] in _SINGLE_EDGE or s[-1] in _SINGLE_EDGE:
        return False
    if re.fullmatch(r'[\d\s\W_]+', s):  # digits / punctuation only
        return False
    return True


def _is_strong(c: str) -> bool:
    """Strong signal: a latin technical term or a term with a noun-ish suffix.
    Used to rank auto-detected candidates so that verb/gloss phrases drop out."""
    return bool(_LATIN_TERM.fullmatch(c)) or c.endswith(_TERM_SUFFIX)


def _clean_head(s: str) -> str:
    """Strip leading conjunctions from an alias-pair head (e.g. '和上下文管理器' -> '上下文管理器')."""
    s = s.strip()
    while s and s[0] in '和与以及或及等之其':
        s = s[1:]
    return s.strip()


def _trim(s: str) -> str:
    """Cut a candidate at the first function-word sequence (e.g. 'GraphQL 都是主流的' -> 'GraphQL').
    '以' is also a cut point when it is not the first char (keeps terms like '以太网' intact)."""
    cut = None
    m = _FUNC_RE.search(s)
    if m:
        cut = m.start()
    m2 = re.search('以', s)
    if m2 and m2.start() > 0 and (cut is None or m2.start() < cut):
        cut = m2.start()
    if cut is not None:
        s = s[:cut]
    return s.strip()


_ALIAS_HEAD = re.compile(r'([\u4e00-\u9fffA-Za-z][\u4e00-\u9fff\w\- ]{0,20})[（(]([A-Za-z][A-Za-z0-9 .\-_]{0,29})[）)]')
_COORD_RE = re.compile(r'(?<![\u4e00-\u9fff])([\u4e00-\u9fffA-Za-z][\u4e00-\u9fff\w\- ]{0,20}?)\s*(?:与|和|以及|vs|VS|versus|Versus)\s*([\u4e00-\u9fffA-Za-z][\u4e00-\u9fff\w\- ]{0,20})')
_SLASH_RE = re.compile(r'([\u4e00-\u9fffA-Za-z][\u4e00-\u9fff\w\-]{1,20})/([\u4e00-\u9fffA-Za-z][\u4e00-\u9fff\w\-]{1,20})')


def extract_concepts(text: str, user_concepts: Optional[List[str]] = None) -> List[str]:
    """Return concepts that actually appear in the text.

    - user_concepts given: keep only those that appear in the text (user order).
    - otherwise: auto-detect from quotes, bold spans, alias pairs like
      术语（alias）, coordinate pairs like A 与 B, and A/B pairs.
      Alias spellings are merged into their head term; candidates are ranked by
      mention frequency and capped at 4 so low-signal phrases drop out.
    """
    if user_concepts:
        out, seen = [], set()
        for c in user_concepts:
            c = c.strip()
            if not c:
                continue
            key = c.lower()
            if key in seen:
                continue
            if c.lower() in text.lower():
                seen.add(key)
                out.append(c)
        return out

    found: List[str] = []
    alias_map: Dict[str, str] = {}  # alias.lower() -> head term

    def add(c: str) -> None:
        c = c.strip()
        if c and _is_term(c) and c.lower() not in {x.lower() for x in found}:
            found.append(c)

    # 1) quoted terms: 「」 “” '' ""
    for m in re.finditer(r'[「“"\'“]([^」”"\'“]{1,40})[」”"\'“]', text):
        add(m.group(1))

    # 2) bold terms **...**
    for m in re.finditer(r'\*\*([^*]{1,40})\*\*', text):
        add(m.group(1))

    # 3) alias pairs: 术语（alias） — alias must be latin; merge alias into head
    for m in _ALIAS_HEAD.finditer(text):
        head = _clean_head(m.group(1))
        alias = m.group(2).strip()
        if _is_term(head):
            add(head)
            alias_map.setdefault(alias.lower(), head)

    # 4) coordinate pairs: A 与/和/以及/vs B (A must start at a boundary;
    #    only a PAIR of valid terms counts, so a polluted A-side drops the whole pair)
    for m in _COORD_RE.finditer(text):
        a, b = _trim(m.group(1)), _trim(m.group(2))
        if _is_term(a) and _is_term(b):
            add(a)
            add(b)

    # 5) slashed pairs: A/B
    for m in _SLASH_RE.finditer(text):
        a, b = m.group(1).strip(), m.group(2).strip()
        if ':' not in a and ':' not in b and a.lower() != b.lower():
            add(a)
            add(b)

    # merge aliases into heads
    merged, seen = [], set()
    for c in found:
        key = c.lower()
        if key in alias_map:
            head = alias_map[key]
            if head.lower() not in seen:
                seen.add(head.lower())
                merged.append(head)
        elif key not in seen:
            seen.add(key)
            merged.append(c)
    found = merged

    # rank: strong-signal terms first, then mention frequency, keep top 4.
    # If strong terms alone give >=2 comparable concepts, ignore weak candidates
    # (信息不足/噪音时不硬凑，只对比原文的核心相近概念).
    # Index is precomputed — never call found.index() inside a sort key.
    sentences = split_sentences(text)
    counts = {c: sum(1 for s in sentences if c.lower() in s.lower()) for c in found}
    ranked = sorted(range(len(found)), key=lambda i: (-(1 if _is_strong(found[i]) else 0), -counts[found[i]], i))
    strong = [found[i] for i in ranked if _is_strong(found[i])]
    if len(strong) >= 2:
        return strong[:4]
    rest = [found[i] for i in ranked if not _is_strong(found[i])]
    return (strong + rest)[:4]


# --------------------------------------------------------------------------
# Dimension signals
# --------------------------------------------------------------------------

_SIM_RE = re.compile(r'都|均|同样|共同|都是|都用于|都支持|都基于|都提供|都采用|都遵循|both|also|same|similar|likewise|in common')
_DIFF_RE = re.compile(r'不同|区别|差异|差别|对比|不同于|前者|后者|分别|但是|但|而|however|while|whereas|unlike|vs\.?|versus|instead of|on the other hand')
_USE_RE = re.compile(r'适用|场景|用于|适合|应用|用例|典型|常用|最佳|when to|use case|suitable|best for|good for|designed for|typically used|常见于')
_DEF_RE = re.compile(r'是|指|定义|称为|叫做|意思是|defined|refers? to|is a|means|也叫')


def _mention(sentence: str, concept: str) -> bool:
    return concept.lower() in sentence.lower()


def _is_diff_sentence(s: str, concepts: List[str]) -> bool:
    if _DIFF_RE.search(s):
        return True
    # 分号对比句：如 "A 是…；B 是…"，分号两侧各含一个概念
    if ('；' in s or ';' in s) and sum(1 for c in concepts if _mention(s, c)) >= 2:
        left, right = re.split(r'[；;]', s, maxsplit=1)
        return (any(_mention(left, c) for c in concepts)
                and any(_mention(right, c) for c in concepts))
    return False


# --------------------------------------------------------------------------
# Evidence gathering
# --------------------------------------------------------------------------

_CELL_MAX = 110


def _cell(sentences: List[str], idxs: List[int]) -> Optional[str]:
    """Build a cell from source sentences: trimmed quote + (S<n>) tag."""
    if not idxs:
        return None
    chunks = []
    for i in idxs[:2]:
        s = sentences[i]
        if len(s) > _CELL_MAX:
            s = s[:_CELL_MAX].rstrip() + '…'
        chunks.append(f"{s} (S{i + 1})")
    return '；'.join(chunks)


def build_dimensions(sentences: List[str], concepts: List[str]) -> List[Dict]:
    """Return ordered dimension rows. Each row: {dim, cells: {concept: str|None}}."""
    rows = []

    # 核心定义: first sentence mentioning the concept, preferably a definitional one
    def_cells: Dict[str, Optional[str]] = {}
    for c in concepts:
        hits = [i for i, s in enumerate(sentences) if _mention(s, c)]
        def_hits = [i for i in hits if _DEF_RE.search(sentences[i])]
        def_cells[c] = _cell(sentences, (def_hits or hits)[:1])
    rows.append({'dim': '核心定义', 'cells': def_cells})

    # 相同点: sentence mentions >=2 concepts and has a similarity signal
    sim_cells: Dict[str, Optional[str]] = {}
    for c in concepts:
        hits = [i for i, s in enumerate(sentences)
                if _mention(s, c) and _SIM_RE.search(s)
                and sum(1 for o in concepts if _mention(s, o)) >= 2]
        sim_cells[c] = _cell(sentences, hits)
    rows.append({'dim': '相同点', 'cells': sim_cells})

    # 不同点: sentence mentions >=2 concepts and shows contrast
    diff_cells: Dict[str, Optional[str]] = {}
    for c in concepts:
        hits = [i for i, s in enumerate(sentences)
                if _mention(s, c) and _is_diff_sentence(s, concepts)]
        diff_cells[c] = _cell(sentences, hits)
    rows.append({'dim': '不同点', 'cells': diff_cells})

    # 适用场景: sentence mentions the concept and has a use-case signal
    use_cells: Dict[str, Optional[str]] = {}
    for c in concepts:
        hits = [i for i, s in enumerate(sentences)
                if _mention(s, c) and _USE_RE.search(s)]
        use_cells[c] = _cell(sentences, hits)
    rows.append({'dim': '适用场景', 'cells': use_cells})

    # drop rows with no information for ANY concept (信息不足时减少对比项，不要硬凑)
    return [r for r in rows if any(v is not None for v in r['cells'].values())]


def render_table(concepts: List[str], rows: List[Dict]) -> str:
    header = '| 对比维度 | ' + ' | '.join(concepts) + ' |'
    sep = '| --- | ' + ' | '.join(['---'] * len(concepts)) + ' |'
    lines = [header, sep]
    for r in rows:
        cells = []
        for c in concepts:
            v = r['cells'].get(c)
            cells.append(v if v else '原文未提及')
        lines.append('| ' + r['dim'] + ' | ' + ' | '.join(cells) + ' |')
    return '\n'.join(lines)


# --------------------------------------------------------------------------
# Public API
# --------------------------------------------------------------------------

def analyze(text: str, concepts: Optional[List[str]] = None) -> Dict:
    """Main entry: analyze a text and produce a comparison sheet.

    Returns dict with keys: ok, concepts, table, rows, notes.
    """
    text = (text or '').strip()
    if not text:
        return {'ok': False, 'concepts': [], 'table': None, 'rows': [],
                'notes': '输入为空，无法提取概念。'}

    sentences = split_sentences(text)
    found = extract_concepts(text, concepts)
    # defensive: keep only concepts that appear in the sentences
    found = [c for c in found if any(_mention(s, c) for s in sentences)]

    if len(found) < 2:
        return {'ok': False, 'concepts': found, 'table': None, 'rows': [],
                'notes': f'原文未包含足够（≥2 个）可对比的相近概念；找到的候选概念：{found or "无"}。'}

    rows = build_dimensions(sentences, found)
    table = render_table(found, rows)
    notes = (
        f'已对比概念：{", ".join(found)}。'
        f'维度：{"、".join(r["dim"] for r in rows)}。'
        '未提及的维度/单元格均以「原文未提及」标注，未做任何外部补充。'
    )
    return {'ok': True, 'concepts': found, 'table': table, 'rows': rows, 'notes': notes}


if __name__ == '__main__':
    # minimal smoke test when run directly
    sample = ('装饰器通过 @ 语法包装函数，上下文管理器通过 with 管理资源。'
              '两者都能复用代码逻辑；装饰器适合加日志，上下文管理器适合自动释放文件。')
    result = analyze(sample)
    print(result['table'])
    print(result['notes'])
