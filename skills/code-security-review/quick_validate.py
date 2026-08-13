"""Quick validate script to run sample snippets through the audit engine.

Outputs results to console and writes results.json for easy inspection.
"""
import json
from pathlib import Path
from audit_engine import analyze_code

SAMPLES = [
    {
        "language": "python",
        "name": "python-eval",
        "code": "print(eval(user_input))\n",
    },
    {
        "language": "python",
        "name": "python-hardcoded",
        "code": "password = \"hunter2\"\n",
    },
    {
        "language": "php",
        "name": "php-eval",
        "code": "<?php $a = eval($_GET['x']); ?>\n",
    },
    {
        "language": "php",
        "name": "php-sql",
        "code": "<?php $q = \"SELECT * FROM users WHERE id=\".$_GET['id']; mysql_query($q); ?>\n",
    },
    {
        "language": "c",
        "name": "c-strcpy",
        "code": "#include <string.h>\nvoid f(char *s){ char buf[8]; strcpy(buf, s); }\n",
    },
    {
        "language": "python",
        "name": "python-clean",
        "code": "def add(a, b):\n    return a + b\n",
    },
]


def run():
    results = {}
    any_findings = False
    for sample in SAMPLES:
        findings = analyze_code(sample['code'], sample['language'])
        results[sample['name']] = {
            'language': sample['language'],
            'code': sample['code'],
            'findings': findings,
        }
        if findings:
            any_findings = True
    # print summary
    for name, entry in results.items():
        print(f"=== Sample: {name} ({entry['language']}) ===")
        if not entry['findings']:
            print("No issues found. (No risk detected)")
        else:
            for f in entry['findings']:
                print(f"- location: {f.get('location')}")
                print(f"  type: {f.get('type')}")
                print(f"  severity: {f.get('severity')}")
                print(f"  confidence: {f.get('confidence')}")
                print(f"  explanation: {f.get('explanation')}")
                print(f"  fix_code:\n{f.get('fix_code')}\n")
        print()

    out = Path(__file__).with_name('results.json')
    out.write_text(json.dumps(results, indent=2, ensure_ascii=False))
    print(f"Wrote {out}\n")
    return 1 if any_findings else 0


if __name__ == '__main__':
    import sys
    code = run()
    sys.exit(code)
