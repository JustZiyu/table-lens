"use strict";

const $ = id => document.getElementById(id);
const report = JSON.parse($("data").textContent);
const { rows, columns, issues, affected } = report;
const labels = {
  text: "文本", number: "数值", boolean: "布尔", empty: "空列", date: "日期",
  missing: "缺失值", duplicate: "重复行", type: "类型异常", width: "列数不齐"
};
const fmt = value => {
  const magnitude = Math.abs(value);
  if (magnitude > 1e9 || (magnitude && magnitude < 0.001)) return value.toExponential(3);
  return value.toLocaleString("zh-CN", {maximumFractionDigits: 3});
};
function ratio(value) {
  if (!rows) return "—";
  const percent = 100 * value / rows;
  if (value && percent < 0.1) return "<0.1%";
  if (value < rows && percent > 99.9) return ">99.9%";
  return Number(percent.toFixed(1)) + "%";
}

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

function overview() {
  const names = {",": "逗号", "\t": "制表符", ";": "分号", "|": "竖线"};
  document.title = report.file + " · TableLens";
  $("file").textContent = report.file;
  $("encoding").textContent = report.encoding.toUpperCase();
  $("delimiter").textContent = "分隔符 · " + (names[report.delimiter] || report.delimiter);
  $("ring").style.setProperty("--portion", rows ? 100 * (rows - affected) / rows + "%" : "0%");
  $("rate").textContent = ratio(rows - affected);
  $("clean").textContent = fmt(affected) + " 行需检查";
  $("rows").textContent = fmt(rows);
  $("column-count").textContent = fmt(columns.length) + " 个字段";
  $("missing").textContent = fmt(report.missing);
  $("incomplete").textContent = "涉及 " + fmt(columns.filter(c => c.missing).length) + " 个字段";
  $("duplicates").textContent = fmt(report.duplicates);
  $("issue-count").textContent = fmt(issues.length);
  $("print").onclick = () => window.print();
}

function bar(value) {
  const track = el("span", undefined, "track");
  const fill = el("span");
  fill.style.width = value + "%";
  track.append(fill);
  return track;
}

function histogram(stats) {
  const { counts, edges } = stats;
  const chart = el("div", undefined, "histogram");
  const caption = el("div", "各区间记录数 · 最后一区间包含右端点", "caption");
  const max = Math.max(...counts);
  counts.forEach((count, i) => {
    const col = el("button", undefined, "bin");
    const info = "[" + fmt(edges[i]) + ", " + fmt(edges[i + 1])
      + (i === counts.length - 1 ? "]" : ")") + " · " + fmt(count) + " 条记录";
    col.setAttribute("aria-label", info);
    const fill = el("span", undefined, "bar");
    fill.style.height = 78 * count / max + "%";
    const label = count < 1000 ? count : count.toLocaleString("en", {notation: "compact"});
    col.append(el("span", label), fill);
    col.onmouseenter = col.onfocus = col.onclick = () => {
      chart.querySelectorAll(".active").forEach(bin => bin.classList.remove("active"));
      col.classList.add("active");
      caption.textContent = info;
    };
    chart.append(col);
  });
  const axis = el("div", undefined, "axis");
  axis.append(el("span", fmt(stats.min)));
  if (stats.max !== stats.min) axis.append(el("span", fmt(stats.max)));
  return [chart, axis, caption];
}

function commonValues(column) {
  const list = el("div", undefined, "values");
  const total = rows - column.missing;
  for (const {value, count} of column.top) {
    const item = el("div", undefined, "value");
    const name = el("span", value, "clip");
    name.title = value;
    item.append(name, bar(count * 100 / total), el("span", fmt(count)));
    list.append(item);
  }
  if (!total) list.append(el("p", "暂无非缺失值。", "hint"));
  return list;
}

function showDetail(column) {
  const detail = $("detail");
  const heading = el("div", undefined, "detail-title");
  const title = el("h3", column.name);
  heading.append(title, el("span", labels[column.kind], "tag " + column.kind));
  detail.replaceChildren(heading);

  const stats = column.numeric;
  const text = stats ? "数值分布" : "常见取值 · 最多 5 项";
  const size = rows - column.missing - (stats ? column.invalid : 0);
  detail.append(el("div", text + "　/　" + fmt(size) + " 条", "subtitle"));
  if (stats) {
    detail.append(...histogram(stats));
    const metrics = el("div", undefined, "stats");
    for (const [label, value] of [["均值", stats.mean], ["中位数", stats.median]]) {
      const pair = el("div");
      pair.append(el("span", label), el("strong", fmt(value)));
      metrics.append(pair);
    }
    detail.append(metrics);
  } else {
    detail.append(commonValues(column));
  }

  const footer = el("div", undefined, "detail-footer");
  footer.append(el("span", fmt(column.missing) + " 个缺失 · " + fmt(column.invalid) + " 个类型异常"));
  if (column.missing || column.invalid) {
    const inspect = el("button", "查看问题 →");
    inspect.onclick = () => {
      $("column").value = column.name;
      $("kind").value = "";
      filterIssues();
      $("issues").scrollIntoView();
      $("kind").focus({preventScroll: true});
    };
    footer.append(inspect);
  }
  detail.append(footer);
}

let selected = columns.find(c => c.kind === "number") || columns[0];

function drawFields() {
  const list = $("field-list");
  const query = $("query").value.toLowerCase().trim();
  const matches = columns.filter(c => c.name.toLowerCase().includes(query));
  list.replaceChildren();
  if (!matches.length) {
    list.append(el("p", "没有匹配的字段", "no-result"));
    $("detail").replaceChildren(el("p", "清空搜索框可查看所有字段。", "no-result"));
    return;
  }
  if (!matches.includes(selected)) selected = matches[0];
  matches.forEach(column => {
    const row = el("button", undefined, "grid-row field");
    const title = el("span", column.name, "clip");
    title.title = column.name;
    const complete = el("span", undefined, "complete");
    const present = rows - column.missing;
    complete.append(bar(rows ? 100 * present / rows : 0), el("span", ratio(present)));
    const distinct = fmt(column.distinct);
    row.append(title, el("span", labels[column.kind], "tag " + column.kind),
               complete, el("span", distinct));
    row.setAttribute("aria-pressed", String(selected === column));
    row.setAttribute("aria-label", [column.name, labels[column.kind], "完整率 " + ratio(present),
                                    "不同值 " + distinct].join("，"));
    row.onclick = () => {
      selected = column;
      list.querySelector('[aria-pressed="true"]').setAttribute("aria-pressed", "false");
      row.setAttribute("aria-pressed", "true");
      showDetail(column);
      if (window.matchMedia("(max-width: 780px)").matches) {
        $("detail").scrollIntoView({block: "nearest"});
      }
    };
    list.append(row);
  });
  showDetail(selected);
}

function explain(issue) {
  switch (issue.kind) {
    case "width": return "应有 " + issue.expected + " 列，实际 " + issue.actual + " 列";
    case "duplicate": return "与第 " + issue.first + " 行相同";
    case "type": return "预期" + labels[issue.expected] + "，实际为 “" + issue.value + "”";
    case "missing": return "值缺失或该行缺少此列";
  }
}

const pageSize = 8;
let page = 0;
let filtered = [];

function filterIssues() {
  const kind = $("kind").value;
  const name = $("column").value;
  filtered = issues.filter(i => (!kind || kind === i.kind) && (!name || name === i.column));
  page = 0;
  drawIssues();
}

function drawIssues() {
  const table = $("issue-list");
  const start = page * pageSize;
  const end = Math.min(start + pageSize, filtered.length);
  table.replaceChildren();
  for (const issue of filtered.slice(start, end)) {
    const row = el("tr");
    const type = el("td");
    type.append(el("span", labels[issue.kind], "tag " + issue.kind));
    row.append(el("td", "L" + issue.line), type, el("td", issue.column || "整行"),
               el("td", explain(issue)));
    table.append(row);
  }
  if (!filtered.length) {
    const row = el("tr");
    const message = issues.length ? "此筛选条件下没有问题。" : "本次检查未发现问题。";
    const cell = el("td", message, "no-result");
    cell.colSpan = 4;
    row.append(cell);
    table.append(row);
  }
  $("status").textContent = filtered.length ?
    fmt(start + 1) + "–" + fmt(end) + " / " + fmt(filtered.length) + " 项" : "0 项";
  $("prev").disabled = page === 0;
  $("next").disabled = end === filtered.length;
}

for (const column of columns) {
  const option = el("option", column.name);
  option.value = column.name;
  $("column").append(option);
}
$("column").onchange = $("kind").onchange = filterIssues;
$("reset").onclick = () => {
  $("kind").value = $("column").value = "";
  filterIssues();
};
$("prev").onclick = () => { page--; drawIssues(); };
$("next").onclick = () => { page++; drawIssues(); };
$("query").oninput = drawFields;
overview();
drawFields();
filterIssues();
