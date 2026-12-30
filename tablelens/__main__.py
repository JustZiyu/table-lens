"""Run with python -m tablelens FILE.csv."""

import argparse
import json
import sys
from pathlib import Path

from .core import analyze
from .report import render_html, summary


def write_report(path, text, overwrite):
    with path.open("w" if overwrite else "x", encoding="utf-8", newline="\n") as stream:
        stream.write(text)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="tablelens", description="在本地检查 CSV 文件的数据质量")
    parser.add_argument("file", type=Path, help="带表头的 CSV 文件")
    parser.add_argument("--encoding", default="auto", help="指定字符编码，默认自动识别")
    parser.add_argument("--delimiter", help="指定一个分隔字符，制表符可写 tab")
    parser.add_argument("--html", type=Path, help="写出单文件交互报告")
    parser.add_argument("--json", type=Path, help="写出 JSON 报告，- 表示标准输出")
    parser.add_argument("--force", action="store_true", help="允许覆盖已有报告文件")
    parser.add_argument("--fail-on-issues", action="store_true", help="有问题时返回退出码 1")
    args = parser.parse_args(argv)
    if args.encoding == "":
        parser.error("编码名称不能为空")
    to_stdout = args.json == Path("-")
    outputs = [p for p in (args.html, None if to_stdout else args.json) if p]
    try:
        destinations = [args.file.resolve()]
        for path in outputs:
            if any(path.resolve() == old or (path.exists() and old.exists() and path.samefile(old))
                   for old in destinations):
                parser.error("输入和各报告须使用不同的路径")
            if path.exists() and not args.force:
                parser.error(f"{path} 已存在，可用 --force 覆盖报告")
            destinations.append(path.resolve())

        delimiter = "\t" if args.delimiter in ("tab", "\\t") else args.delimiter
        report = analyze(args.file, encoding=args.encoding, delimiter=delimiter)
        if args.html:
            write_report(args.html, render_html(report), args.force)
        if args.json:
            content = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
            if to_stdout:
                sys.stdout.buffer.write(content.encode("utf-8"))
            else:
                write_report(args.json, content, args.force)
    except (OSError, ValueError, LookupError) as error:
        parser.error(str(error))

    stream = sys.stderr if to_stdout else sys.stdout
    if hasattr(stream, "reconfigure"):
        stream.reconfigure(errors="backslashreplace")
    print(summary(report), file=stream)
    return int(args.fail_on_issues and bool(report["issues"]))


if __name__ == "__main__":
    raise SystemExit(main())
