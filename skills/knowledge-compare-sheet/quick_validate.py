"""Quick validate script for the knowledge-compare-sheet skill.

Runs several technical documents of different types through compare_engine,
prints the generated Markdown tables, and validates them automatically:
- table is a well-formed Markdown table (header, separator, consistent cells);
- every compared concept actually appears in the source text;
- every non-"原文未提及" cell can be traced back to a source sentence
  (each (S<n>) tag is checked against its own sentence fragment), i.e.
  nothing is fabricated.

Results are written to results.json next to this script.
"""
import json
import re
import sys
from pathlib import Path

from compare_engine import analyze

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
if hasattr(sys.stderr, 'reconfigure'):
    sys.stderr.reconfigure(encoding='utf-8', errors='replace')

# Different types of technical documents (study-note style), each containing
# closely-related concepts plus similarity / difference / use-case statements.
SAMPLES = [
    {
        "name": "python-decorator-vs-context-manager",
        "type": "编程语言（Python）",
        "text": (
            "装饰器（decorator）和上下文管理器（context manager）都是 Python 中用于包装代码的常用高级特性，"
            "都通过对象协议实现，都能让调用方以简洁的语法复用逻辑。\n"
            "装饰器通过 @ 语法作用于函数或类，核心是接收一个函数并返回一个新函数，常用于日志记录、权限校验和缓存；"
            "装饰器在函数定义时生效。\n"
            "上下文管理器通过 with 语句管理资源的获取与释放，核心是 __enter__ 与 __exit__ 协议，"
            "常用于文件读写、数据库连接和锁；上下文管理器在代码块执行期间生效。\n"
            "两者的适用场景不同：需要给函数增加横切逻辑（如日志、计时）时适合用装饰器；"
            "需要确保资源被自动释放时适合用上下文管理器。"
        ),
    },
    {
        "name": "tcp-vs-udp",
        "type": "网络协议",
        "text": (
            "TCP 与 UDP 都是传输层协议，都通过端口号标识应用，都是基于 IP 的上层协议。\n"
            "TCP 是面向连接的协议，提供可靠传输、流量控制和拥塞控制，通过三次握手建立连接；"
            "UDP 是无连接的协议，不保证可靠性，没有握手过程，开销更小。\n"
            "TCP 的适用场景是文件传输、网页浏览和邮件；"
            "UDP 的适用场景是实时音视频、游戏和 DNS 查询。"
        ),
    },
    {
        "name": "rest-vs-graphql",
        "type": "API 设计",
        "text": (
            "REST 与 GraphQL 都是主流的 API 设计方式，都基于 HTTP，都用于客户端与服务器之间交换数据。\n"
            "REST 以资源为中心，通过多个端点暴露数据，客户端按端点获取固定结构的数据；"
            "GraphQL 以查询为中心，通过单一端点暴露数据，客户端可以精确请求需要的字段。\n"
            "两者适用场景不同：接口数量少、结构稳定的场景适合 REST；"
            "客户端字段需求多样、需要减少多次请求的场景适合 GraphQL。"
        ),
    },
    {
        "name": "sql-vs-nosql",
        "type": "数据库",
        "text": (
            "关系型数据库和 NoSQL 数据库都是用于存储和管理数据的系统，都支持数据的增删改查，"
            "都被广泛应用在各类应用中。\n"
            "关系型数据库以表和行组织数据，使用 SQL 查询，强调强一致性和事务（ACID）；"
            "NoSQL 数据库以文档、键值或列族组织数据，强调水平扩展和灵活的模式。\n"
            "关系型数据库适合订单、账户等强一致业务；NoSQL 数据库适合海量日志、社交动态等弹性扩展场景。"
        ),
    },
]

MISSING = "原文未提及"


def validate_sample(sample: dict, result: dict) -> list:
    """Return a list of validation error strings (empty == pass)."""
    errors = []
    name, text = sample["name"], sample["text"]
    if not result.get("ok"):
        errors.append(f"[{name}] analyze 未产出表格：{result.get('notes')}")
        return errors

    concepts = result["concepts"]
    table = result["table"]
    if not table:
        errors.append(f"[{name}] 表格为空")
        return errors

    # --- Markdown table shape ---
    lines = table.strip().splitlines()
    if len(lines) < 2:
        errors.append(f"[{name}] 表格行数不足")
        return errors
    header_cells = [c.strip() for c in lines[0].strip('|').split('|')]
    ncols = len(header_cells)
    if ncols < 3:
        errors.append(f"[{name}] 表头列数不足（应有 维度列 + ≥2 概念列）")
    sep_ok = all(re.fullmatch(r':?-{3,}:?', c.strip()) for c in lines[1].strip('|').split('|'))
    if not sep_ok or len(lines[1].strip('|').split('|')) != ncols:
        errors.append(f"[{name}] 分隔行不合法或列数不一致")
    for ln in lines[2:]:
        if len(ln.strip('|').split('|')) != ncols:
            errors.append(f"[{name}] 数据行列数不一致：{ln}")
            break

    # --- concepts appear in source text ---
    for c in concepts:
        if c.lower() not in text.lower():
            errors.append(f"[{name}] 概念「{c}」未出现在原文中")

    # --- dimensions present ---
    dims = [ln.strip('|').split('|')[0].strip() for ln in lines[2:]]
    for need in ("相同点", "不同点", "适用场景"):
        if need not in dims:
            errors.append(f"[{name}] 缺少维度行「{need}」（若原文确无信息才允许省略）")

    # --- cell traceability (no fabrication) ---
    sentences = [s for s in re.split(r'[。！？!?\n]', text) if s.strip()]
    tag_re = re.compile(r'(.*?)\s*\(S(\d+)\)')
    for ln in lines[2:]:
        cells = [c.strip() for c in ln.strip('|').split('|')]
        for cell in cells[1:]:
            if cell == MISSING:
                continue
            tags = tag_re.findall(cell)
            if not tags:
                errors.append(f"[{name}] 单元格缺少来源标注 (S<n>)：{cell}")
                continue
            for frag, idx_str in tags:
                idx = int(idx_str) - 1
                frag = frag.strip().strip('；;。！？、… ').strip()
                if not (0 <= idx < len(sentences)):
                    errors.append(f"[{name}] 单元格来源句号越界 (S{idx + 1})：{cell}")
                    continue
                src = sentences[idx]
                if frag and frag not in src and not src.startswith(frag):
                    errors.append(f"[{name}] 单元格内容无法溯源到 S{idx + 1}：{cell}")
    return errors


def run():
    results = {}
    all_ok = True
    for sample in SAMPLES:
        result = analyze(sample["text"])
        errors = validate_sample(sample, result)
        ok = not errors
        all_ok = all_ok and ok
        results[sample["name"]] = {
            "type": sample["type"],
            "ok": ok,
            "concepts": result.get("concepts", []),
            "table": result.get("table"),
            "notes": result.get("notes", ""),
            "validation_errors": errors,
        }

        print(f"=== Sample: {sample['name']} ({sample['type']}) ===")
        if not ok:
            print("VALIDATION FAILED:")
            for e in errors:
                print(f"  - {e}")
        print(result.get("table") or result.get("notes", ""))
        if result.get("notes"):
            print(f"[notes] {result['notes']}")
        print()

    out = Path(__file__).with_name('results.json')
    out.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding='utf-8')
    print(f"Wrote {out}")
    print(f"SUMMARY: {'ALL PASS' if all_ok else 'SOME FAILED'}")
    return 0 if all_ok else 1


if __name__ == '__main__':
    sys.exit(run())
