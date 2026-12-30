"""Render a terminal summary and an offline browser report."""

import json
from pathlib import Path


LABELS = {
    "text": "文本", "number": "数值", "boolean": "布尔", "date": "日期", "empty": "空列",
    "width": "列数不齐", "type": "类型异常", "missing": "缺失值", "duplicate": "重复行",
}


def summary(report):
    rows = report["rows"]
    fields = report["columns"]
    lines = [
        f"TableLens · {report['file']!r}",
        f"编码 {report['encoding']}   分隔符 {report['delimiter']!r}",
        f"{rows} 行 × {len(fields)} 列   {report['affected']} 行需检查   "
        f"{report['missing']} 个缺失值   {report['duplicates']} 条重复记录",
    ]
    for column in fields:
        detail = f"缺失 {column['missing']} · 不同值 {column['distinct']}"
        if "numeric" in column:
            stats = column["numeric"]
            detail += f" · 范围 {stats['min']:g} ~ {stats['max']:g} · 均值 {stats['mean']:.6g}"
        lines.append(f"  {column['name']!r} [{LABELS[column['kind']]}]  {detail}")
    if report["issues"]:
        lines.append(f"共 {len(report['issues'])} 项问题，最多展示前 5 项")
        for issue in report["issues"][:5]:
            field = f" · {issue['column']!r}" if "column" in issue else ""
            lines.append(f"  L{issue['line']}  {LABELS[issue['kind']]}{field}")
    return "\n".join(lines)


def render_html(report):
    folder = Path(__file__).parent
    template = (folder / "report.html").read_text(encoding="utf-8")
    # Keep data inert inside script[type=application/json], including </script>.
    data = json.dumps(report, ensure_ascii=False, allow_nan=False).replace("<", "\\u003c")
    return (template.replace("/* CSS */", (folder / "report.css").read_text(encoding="utf-8"))
            .replace("/* JS */", (folder / "report.js").read_text(encoding="utf-8"))
            .replace("/* DATA */", data))
