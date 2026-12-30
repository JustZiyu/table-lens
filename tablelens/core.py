"""CSV parsing and a JSON-compatible profile. Physical line numbers start at 1."""

import codecs
import csv
import io
import math
import re
from bisect import bisect_right
from collections import Counter
from datetime import date
from itertools import islice
from pathlib import Path
from statistics import mean


MISSING = {"", "na", "n/a", "null", "nan"}
NUMBER = re.compile(
    r"[+-]?(?:(?:0|[1-9][0-9]*)(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?"
)


def decode(data, encoding):
    if encoding == "auto":
        if data.startswith((codecs.BOM_UTF32_LE, codecs.BOM_UTF32_BE)):
            encoding = "utf-32"
        elif data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
            encoding = "utf-16"
        elif data.startswith(codecs.BOM_UTF8):
            encoding = "utf-8-sig"
    if encoding == "auto":
        try:
            text = data.decode("utf-8")
            encoding = "utf-8"
        except UnicodeDecodeError:
            encoding = "gb18030"
            text = data.decode(encoding)
    else:
        text = data.decode(encoding).removeprefix("\ufeff")
    if "\x00" in text:
        raise ValueError("发现空字节，请确认文件为 CSV 并指定 --encoding")
    return text, encoding


def records(text, delimiter):
    reader = csv.reader(io.StringIO(text, newline=""), delimiter=delimiter, strict=True)
    while True:
        line = reader.line_num + 1
        try:
            row = next(reader)
        except StopIteration:
            return
        except csv.Error as exc:
            raise ValueError(f"第 {line} 行附近的 CSV 格式有误：{exc}") from exc
        if row:
            yield line, row


def detect_delimiter(text):
    # Prefer consistent widths. csv.Sniffer can reject slightly ragged samples.
    def score(char):
        widths = []
        try:
            for _, row in islice(records(text, char), 25):
                widths.append(len(row))
        except ValueError:
            # Keep the header as evidence; the real parse will report the error.
            pass
        if not widths or widths[0] == 1:
            return (0, 0)
        return (widths.count(widths[0]) / len(widths), widths[0])

    return max(",\t;|", key=score)


def classify(value):
    if value.casefold() in {"true", "false", "是", "否"}:
        return "boolean"
    if NUMBER.fullmatch(value) and math.isfinite(float(value)):
        return "number"
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        try:
            date.fromisoformat(value)
            return "date"
        except ValueError:
            pass
    return "text"


def distribution(numbers):
    """Equal-width bins are left-closed, with the final upper bound included."""
    numbers.sort()
    low, high = numbers[0], numbers[-1]
    middle = len(numbers) // 2
    # Interpolate endpoints directly so that high - low cannot overflow.
    boundaries = (low * (1 - i / 9) + high * (i / 9) for i in range(1, 9))
    cuts = sorted({value for value in boundaries if low < value < high})
    counts = [0] * (len(cuts) + 1)
    for value in numbers:
        counts[bisect_right(cuts, value)] += 1
    return {
        "min": low, "max": high, "mean": mean(numbers),
        "median": mean(numbers[(len(numbers) - 1) // 2:middle + 1]),
        "edges": [low, *cuts, high], "counts": counts,
    }


def summarize(name, values, missing, issues):
    types = [classify(value) for _, value in values]
    kind = "empty"
    if types:
        kind, count = Counter(types).most_common(1)[0]
        if count / len(types) < 0.8:
            kind = "text"
    freq = Counter(value for _, value in values)
    result = {
        "name": name, "kind": kind, "missing": missing,
        "distinct": len(freq), "invalid": 0,
    }
    numbers = []
    for (line, value), detected in zip(values, types):
        if kind != "text" and detected != kind:
            issues.append({"line": line, "kind": "type", "column": name,
                           "value": value[:100], "expected": kind})
            result["invalid"] += 1
        elif kind == "number":
            numbers.append(float(value))
    if kind == "number":
        result["numeric"] = distribution(numbers)
    else:
        result["top"] = [{"value": v[:100], "count": n} for v, n in freq.most_common(5)]
    return result


def analyze(path: Path | str, *, encoding="auto", delimiter=None):
    """Profile one header-bearing file. The input is never written to."""
    path = Path(path)
    text, encoding = decode(path.read_bytes(), encoding)
    if delimiter is None:
        delimiter = detect_delimiter(text)
    if len(delimiter) != 1 or delimiter in '\r\n"\x00':
        raise ValueError("分隔符须为除换行符、空字节和双引号外的单个字符")
    rows = records(text, delimiter)
    _, header = next(rows, (0, []))
    names = [name.strip() for name in header]
    if not names or not all(names) or len(set(names)) != len(names):
        raise ValueError("需要非空、互不重复的表头，请检查首行及分隔符")

    data = [[] for _ in names]
    missing = [0] * len(names)
    seen = {}
    issues = []
    total = duplicates = 0
    for line, row in rows:
        total += 1
        if len(row) != len(names):
            issues.append({"line": line, "kind": "width", "actual": len(row),
                           "expected": len(names)})
        key = tuple(row)
        if key in seen:
            duplicates += 1
            issues.append({"line": line, "kind": "duplicate", "first": seen[key]})
        else:
            seen[key] = line
        for i, name in enumerate(names):
            value = row[i].strip() if i < len(row) else ""
            if value.casefold() in MISSING:
                missing[i] += 1
                issues.append({"line": line, "kind": "missing", "column": name})
            else:
                data[i].append((line, value))
    columns = [summarize(name, data[i], missing[i], issues) for i, name in enumerate(names)]
    issues.sort(key=lambda issue: issue["line"])
    return {
        "file": path.name, "encoding": encoding, "delimiter": delimiter,
        "rows": total, "duplicates": duplicates, "missing": sum(missing),
        "affected": len({issue["line"] for issue in issues}),
        "columns": columns, "issues": issues,
    }
