"use strict";
const D = JSON.parse(document.getElementById("data").textContent);
const S = D.summary,
  C = D.settings,
  E = D.exclusions;
const view = document.getElementById("view");
const fileMap = new Map(D.files.map((f) => [f.path, f]));
const num = (n) => n.toLocaleString("en-US");
const pct = (n) => (100 * n).toFixed(1) + "%";
const dec = (n) => n.toFixed(2);
const lift = (n) => dec(n) + "×";
const dayLabel = (d) =>
  new Date(d + "T00:00:00Z").toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  });
const contains = (text, q) => text.toLowerCase().includes(q.toLowerCase());
const orderText = (a, b) => (a < b ? -1 : a > b ? 1 : 0);
const icons = {
  grid: "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
  branch: "M6 3v12m0 0a3 3 0 1 0 .01 0M18 3a3 3 0 1 0 .01 0M18 9q0 7-9 9",
  network: "M12 2a3 3 0 1 0 .01 0M5 15a3 3 0 1 0 .01 0M19 15a3 3 0 1 0 .01 0M10 8l-4 7m8-7 4 7M8 18h8",
  flame:
    "M12 2c1 6-7 7-7 13a7 7 0 0 0 14 0c0-4-1-6-3-8l-1 4c0-4-2-8-3-9ZM12 14c-3 3-3 6 0 7 3-1 3-3 0-7Z",
  target: "M12 2a10 10 0 1 0 .01 0M12 7a5 5 0 1 0 .01 0M12 11v2",
  chart: "M3 3v18h18M6 15l4-5 4 2 6-7",
  users: "M9 3a4 4 0 1 0 .01 0M2 21v-2a6 5 0 0 1 6-5h2a6 5 0 0 1 6 5v2M16 4q6 3 0 7m2 4q4 1 4 6",
  book: "M12 6Q8 3 2 5v14q6-2 10 1 4-3 10-1V5q-6-2-10 1v14",
  calendar: "M3 5h18v16H3zM7 3v4m10-4v4M3 10h18",
  moon: "M21 13A9 9 0 0 1 11 3a9 9 0 1 0 10 10Z",
  sun: "M12 7a5 5 0 1 0 .01 0M12 1v3m0 16v3M1 12h3m16 0h3M4 4l2 2m12 12 2 2M4 20l2-2M18 6l2-2",
  commit: "M1 12h6m10 0h6M12 7a5 5 0 1 0 .01 0",
  file: "M5 2h9l5 5v15H5zM14 2v6h5M9 12h6m-6 4h6",
  churn: "M3 7h15m-4-4 4 4-4 4M21 17H6m4 4-4-4 4-4",
  arrow: "M4 12h15m-6-6 6 6-6 6",
  plus: "M5 12h14M12 5v14",
  minus: "M5 12h14",
  reset: "M4 10V4m0 0h6M14 4h6v6M4 14v6h6m4 0h6v-6",
};
function el(tag, cls = "", ...kids) {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  n.append(...kids);
  return n;
}
function svg(tag, attrs = {}) {
  const n = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
  return n;
}
function icon(name, size = 17) {
  const n = svg("svg", {
    viewBox: "0 0 24 24",
    width: size,
    height: size,
    fill: "none",
    stroke: "currentColor",
    "stroke-width": 1.75,
    "stroke-linecap": "round",
    "stroke-linejoin": "round",
    "aria-hidden": true,
  });
  n.append(svg("path", { d: icons[name] }));
  return n;
}
function btn(label, click, cls = "") {
  const n = el("button", cls, label);
  n.onclick = click;
  return n;
}
function input(type, label, value = "") {
  const n = el("input");
  n.type = type;
  n.placeholder = label;
  n.setAttribute("aria-label", label);
  n.value = value;
  return n;
}
function select(label, entries) {
  const n = el("select");
  n.setAttribute("aria-label", label);
  for (const [k, v] of entries) n.add(new Option(v, k));
  return n;
}
const code = (x) => el("code", "path", x);
const hint = (x) => el("span", "hint", x);
const panel = (...kids) => el("section", "panel", ...kids);
const empty = (text) => el("p", "empty", text);
function head(label, symbol, more = "") {
  return el("div", "line panelhead", el("h2", "line", icon(symbol, 19), label), more);
}
function link(text, section) {
  const n = el("a", "line", text, icon("arrow", 15));
  n.href = "#" + section;
  return n;
}
function title(name, ...desc) {
  view.append(el("h1", "", name), el("p", "intro", ...desc));
}
function track(value, cls = "") {
  const i = el("i", cls);
  i.style.width = 100 * value + "%";
  return el("div", "track", i);
}
const palette = [
  "#158e82",
  "#417acc",
  "#c17a24",
  "#9264b2",
  "#cf6260",
  "#5a9553",
  "#358ba9",
  "#9a775e",
  "#65728c",
  "#b0547b",
];
const directory = (p) => (p.includes("/") ? p.split("/")[0] : ".");
const modules = [...new Set(D.files.map((f) => directory(f.path)))];
const color = (p) => palette[modules.indexOf(directory(p)) % palette.length];
function key(path) {
  const dot = el("i", "key");
  dot.style.backgroundColor = color(path);
  return dot;
}
let seed = D.pairs[0]?.a || D.files[0].path;
function explore(path) {
  seed = path;
  if (location.hash === "#impact") render();
  else location.hash = "impact";
}
const fileLink = (p) => btn(p, () => explore(p), "path link");
const col = (key, label, format = num, text = false) => ({ key, label, format, text });
const pathCol = (key = "path", label = "File") => col(key, label, fileLink, true);
function table(rows, columns, sortKey, searchKeys = [], label = "Search files", limit = 15) {
  const bar = el("div", "toolbar");
  const search = input("search", label);
  if (searchKeys.length) bar.append(search);
  const t = el("table"),
    page = el("div", "page line");
  const box = el("div", "", bar, el("div", "scroll", t), page);
  bar.style.display = searchKeys.length ? "flex" : "none";
  let desc = true,
    start = 0;
  function refresh() {
    const items = rows.filter(
      (r) => !search.value || searchKeys.some((k) => contains(r[k], search.value)),
    );
    items.sort((a, b) => (desc ? -1 : 1) * orderText(a[sortKey], b[sortKey]));
    const header = el("tr");
    for (const c of columns) {
      const on = c.key === sortKey;
      const b = btn(c.label + (on ? (desc ? " ↓" : " ↑") : ""), () => {
        desc = on ? !desc : !c.text;
        sortKey = c.key;
        start = 0;
        refresh();
        t.querySelector("[aria-sort] button").focus({ preventScroll: true });
      });
      const th = el("th", c.text ? "text" : "", b);
      if (on) th.setAttribute("aria-sort", desc ? "descending" : "ascending");
      header.append(th);
    }
    const body = el("tbody");
    for (const item of items.slice(start, start + limit)) {
      const tr = el("tr");
      for (const c of columns) tr.append(el("td", c.text ? "text" : "", c.format(item[c.key], item)));
      body.append(tr);
    }
    t.replaceChildren(el("thead", "", header), body);
    page.replaceChildren(
      items.length
        ? num(start + 1) + "–" + num(Math.min(start + limit, items.length)) + " of " + num(items.length)
        : "No matching results.",
    );
    if (items.length > limit) {
      const prev = btn(
          "Previous",
          () => {
            start -= limit;
            refresh();
          },
          "push",
        ),
        next = btn("Next", () => {
          start += limit;
          refresh();
        });
      prev.disabled = !start;
      next.disabled = start + limit >= items.length;
      page.append(prev, next);
    }
  }
  search.oninput = () => {
    start = 0;
    refresh();
  };
  refresh();
  return box;
}

function monthly() {
  const buckets = new Map();
  const end = S.last.slice(0, 7);
  const cursor = new Date(S.first.slice(0, 7) + "-01T00:00:00Z");
  while (cursor.toISOString().slice(0, 7) <= end) {
    const month = cursor.toISOString().slice(0, 7);
    buckets.set(month, {
      month,
      commits: 0,
      added: 0,
      deleted: 0,
      churn: 0,
      pairs: 0,
      files: 0,
      authors: new Set(),
    });
    if (month === end) break;
    cursor.setUTCMonth(cursor.getUTCMonth() + 1);
  }
  for (const m of D.monthly) Object.assign(buckets.get(m.month), m);
  for (const d of D.daily) {
    const b = buckets.get(d.day.slice(0, 7));
    b.commits += d.commits;
    b.added += d.added;
    b.deleted += d.deleted;
    b.churn += d.added + d.deleted;
    for (const name of d.authors) b.authors.add(name);
  }
  return [...buckets.values()].map(({ authors, ...m }) => ({ ...m, contributors: authors.size }));
}
const months = monthly();
function spark(values, color, label) {
  const s = svg("svg", {
    class: "spark",
    viewBox: "0 0 96 34",
    preserveAspectRatio: "none",
    role: "img",
    "aria-label": label,
  });
  const t = svg("title");
  t.textContent = label;
  s.append(t);
  const peak = values.reduce((a, b) => Math.max(a, b), 1);
  const points = values.map((v, i) => [(i * 96) / Math.max(1, values.length - 1), 32 - (v / peak) * 28]);
  if (points.length === 1) points.push([96, points[0][1]]);
  s.append(
    svg("polygon", { points: "0,34 " + points.join(" ") + " 96,34", fill: color, opacity: 0.09 }),
    svg("polyline", {
      points: points.join(" "),
      stroke: color,
      fill: "none",
      "stroke-width": 1.6,
      "stroke-linejoin": "round",
    }),
  );
  return s;
}
function overview() {
  const f = D.files[0],
    p = D.pairs[0];
  const summary = [
    code(f.path),
    " has the highest hotspot score (" +
      f.score.toFixed(1) +
      "/100) across " +
      num(f.commits) +
      (f.commits === 1 ? " commit." : " commits."),
  ];
  if (p)
    summary.push(
      " The strongest pair changed together in " +
        num(p.shared) +
        (p.shared === 1 ? " commit." : " commits."),
    );
  title("Repository overview", ...summary);
  const strip = el("div", "metrics");
  for (const [k, name, symbol, values, description, tone] of [
    ["commits", "Commits", "commit", months.map((m) => m.commits), "Monthly commits", "var(--accent)"],
    [
      "contributors",
      "Contributors",
      "users",
      months.map((m) => m.contributors),
      "Monthly active contributors",
      "var(--blue)",
    ],
    [
      "files",
      "Files changed",
      "file",
      months.map((m) => m.files),
      "Distinct files touched by month",
      "var(--accent)",
    ],
    [
      "churn",
      "Code churn",
      "churn",
      months.map((m) => m.churn),
      "Lines added and deleted by month",
      "var(--blue)",
    ],
    [
      "pairs",
      "Coupled pairs",
      "network",
      months.map((m) => m.pairs),
      "Retained pairs changing together per month",
      "var(--accent)",
    ],
  ]) {
    strip.append(
      el(
        "div",
        "stat",
        el("div", "line", icon(symbol), name),
        el("div", "line", el("b", "", num(S[k])), spark(values, tone, description)),
      ),
    );
  }
  const graph = panel(head("Change coupling", "network", link("Explore graph", "coupling")));
  const right = el("aside");
  const pairs = panel(head("Strongest pairs", "network", hint("Jaccard")));
  if (!p) pairs.append(empty("No pairs meet the evidence thresholds."));
  for (const r of D.pairs.slice(0, 5)) {
    const row = btn(
      el("div", "", ...[r.a, r.b].map((path) => el("div", "line label", key(path), code(path)))),
      () => explore(r.a),
      "pair line",
    );
    row.append(el("b", "push", dec(r.jaccard)));
    row.title = num(r.shared) + " shared commits · Open impact explorer";
    pairs.append(row);
  }
  const hot = panel(head("Activity hotspots", "flame", link("All files", "hotspots")));
  hot.classList.add("block");
  const bars = el("div", "bars pad");
  for (const f of D.files.slice(0, 5))
    bars.append(fileLink(f.path), track(f.score / 100), f.score.toFixed(1));
  hot.append(bars);
  right.append(pairs, hot);
  view.append(strip, el("div", "split", graph, right));
  network(graph, D.pairs);
}

// Fixed initial positions and cooling schedule keep the same graph reproducible.
function layout(nodes, edges, w, h) {
  nodes.forEach((v, i) => {
    const a = 2.4 * i;
    v.x = Math.cos(a) * Math.sqrt(i + 1) * 20;
    v.y = Math.sin(a) * Math.sqrt(i + 1) * 16;
    v.vx = v.vy = 0;
  });
  for (let step = 0; step < 360; step++) {
    for (let i = 0; i < nodes.length; i++) {
      const a = nodes[i];
      for (const b of nodes.slice(i + 1)) {
        const dx = b.x - a.x,
          dy = b.y - a.y,
          r2 = Math.max(16, dx * dx + dy * dy);
        const f = 5400 / (r2 * Math.sqrt(r2));
        a.vx -= dx * f;
        a.vy -= dy * f;
        b.vx += dx * f;
        b.vy += dy * f;
      }
    }
    for (const { a, b, p } of edges) {
      const dx = b.x - a.x,
        dy = b.y - a.y,
        d = Math.max(1, Math.hypot(dx, dy));
      const f = ((d - 62 + 24 * p.jaccard) * (0.015 + 0.066 * p.jaccard)) / d;
      a.vx += f * dx;
      a.vy += f * dy;
      b.vx -= f * dx;
      b.vy -= f * dy;
    }
    for (const a of nodes) {
      a.vx = (a.vx - 0.0022 * a.x) * 0.75;
      a.vy = (a.vy - 0.0022 * a.y) * 0.75;
      a.x += a.vx * (1 - step / 370);
      a.y += a.vy * (1 - step / 370);
    }
  }
  for (const [k, size, pad] of [
    ["x", w, Math.min(76, w * 0.14)],
    ["y", h, 45],
  ]) {
    const values = nodes.map((n) => n[k]),
      min = Math.min(...values),
      max = Math.max(...values);
    for (const a of nodes)
      a[k] = max === min ? size / 2 : pad + ((size - 2 * pad) * (a[k] - min)) / (max - min);
  }
  // Resolve any remaining overlaps introduced by fitting a narrow viewport.
  for (let pass = 0; pass < 40; pass++) {
    for (let i = 0; i < nodes.length; i++) {
      const a = nodes[i];
      for (const b of nodes.slice(i + 1)) {
        const dx = b.x - a.x,
          dy = b.y - a.y,
          d = Math.hypot(dx, dy) || 1;
        const f = (Math.max(0, a.r + b.r + 13 - d) / d) * 0.48;
        a.x -= dx * f;
        a.y -= dy * f;
        b.x += dx * f;
        b.y += dy * f;
      }
      a.x = Math.min(w - 25, Math.max(25, a.x));
      a.y = Math.min(h - 32, Math.max(28, a.y));
    }
  }
}
function network(host, candidates) {
  if (!candidates.length) {
    host.append(
      empty(
        "No matching relationships. Try another path or a lower threshold. If the original analysis excluded pairs, rerun with lower CLI thresholds.",
      ),
    );
    return;
  }
  const map = new Map(),
    edges = [];
  const maxNodes = host.clientWidth < 540 ? 24 : 48;
  for (const p of candidates) {
    if (edges.length >= maxNodes * 2) break;
    if (map.size + Number(!map.has(p.a)) + Number(!map.has(p.b)) > maxNodes) continue;
    for (const path of [p.a, p.b]) if (!map.has(path)) map.set(path, { ...fileMap.get(path) });
    edges.push({ a: map.get(p.a), b: map.get(p.b), p });
  }
  const nodes = [...map.values()].sort((a, b) => b.commits - a.commits);
  const plot = el("div", "plot"),
    tip = el("div", "tooltip"),
    detail = el("div", "line detail");
  tip.hidden = true;
  const graph = svg("svg", {
    class: "graph",
    role: "group",
    "aria-label":
      "Coupling graph. Select a file with Enter, drag the canvas to pan, or use zoom controls.",
  });
  plot.append(graph, tip);
  const legend = el("div", "legend line");
  host.append(plot, detail, legend);
  const w = Math.max(280, graph.clientWidth),
    h = graph.clientHeight;
  graph.setAttribute("viewBox", "0 0 " + w + " " + h);
  for (const a of nodes) a.r = 4 + (w < 540 ? 7 : 10) * Math.sqrt(a.commits / nodes[0].commits);
  layout(nodes, edges, w, h);
  const layer = svg("g");
  graph.append(layer);
  let selected = null,
    z = 1,
    x = 0,
    y = 0;
  function transform() {
    layer.setAttribute("transform", "translate(" + x + " " + y + ") scale(" + z + ")");
    tip.hidden = true;
  }
  function zoom(factor, cx = w / 2, cy = h / 2) {
    const next = Math.max(0.4, Math.min(6, z * factor));
    x = cx - ((cx - x) * next) / z;
    y = cy - ((cy - y) * next) / z;
    z = next;
    transform();
  }
  function highlight(path) {
    selected = path;
    const visible = new Set([path]);
    for (const e of edges) {
      const active = path === e.p.a || path === e.p.b;
      if (active) {
        visible.add(e.p.a);
        visible.add(e.p.b);
      }
      e.line.setAttribute("opacity", !path ? 0.58 : active ? 1 : 0.1);
      e.line.setAttribute("stroke", active ? "var(--accent)" : "var(--edge)");
    }
    for (const v of nodes) {
      v.g.setAttribute("opacity", !path || visible.has(v.path) ? 1 : 0.23);
      v.g.classList.toggle("chosen", path === v.path);
      v.g.setAttribute("aria-pressed", path === v.path);
    }
    detail.replaceChildren();
    if (path)
      detail.append(
        code(path),
        num(map.get(path).commits) + " commits · " + (visible.size - 1) + " visible neighbors",
        btn("Explore impact →", () => explore(path), "link push"),
      );
  }
  for (const e of edges) {
    e.line = svg("line", {
      x1: e.a.x,
      y1: e.a.y,
      x2: e.b.x,
      y2: e.b.y,
      "stroke-width": 0.6 + 5 * e.p.jaccard ** 1.5,
    });
    const t = svg("title");
    t.textContent =
      e.p.a + " ↔ " + e.p.b + " · " + e.p.shared + " commits · Jaccard " + dec(e.p.jaccard);
    e.line.append(t);
    layer.append(e.line);
  }
  const taken = nodes.map((v) => [v.x - v.r, v.y - v.r, v.x + v.r, v.y + v.r]);
  taken.push([0, 0, 50, 130]);
  for (const v of nodes) {
    const g = svg("g", {
      transform: "translate(" + v.x + " " + v.y + ")",
      tabindex: 0,
      role: "button",
      class: "node",
      "aria-label": v.path + ", " + v.commits + " commits",
    });
    v.g = g;
    g.append(
      svg("circle", { r: v.r, fill: color(v.path), stroke: "var(--surface)", "stroke-width": 2 }),
    );
    const name = v.path.split("/").pop();
    const short = name.length > 19 ? name.slice(0, 16) + "…" : name;
    const len = short.length * 7.4 + 6;
    for (const [dx, dy] of [
      [0, v.r + 11],
      [0, -v.r - 11],
      [len / 2 + v.r + 4, 0],
      [-len / 2 - v.r - 4, 0],
    ]) {
      const left = v.x + dx - len / 2,
        top = v.y + dy - 9,
        right = left + len,
        bottom = top + 18;
      if (
        left < 3 ||
        right > w - 3 ||
        top < 0 ||
        bottom > h ||
        taken.some(([l, t, r, b]) => l < right && r > left && t < bottom && b > top)
      )
        continue;
      taken.push([left, top, right, bottom]);
      const text = svg("text", { x: dx, y: dy + 4, "text-anchor": "middle" });
      text.textContent = short;
      g.append(text);
      break;
    }
    function show() {
      tip.textContent = v.path + " · " + v.commits + " commits · " + num(v.churn) + " lines of churn";
      tip.hidden = false;
      tip.style.left = Math.max(6, Math.min(w - tip.offsetWidth - 6, x + v.x * z + 15)) + "px";
      tip.style.top = Math.max(6, Math.min(h - tip.offsetHeight - 6, y + v.y * z - 44)) + "px";
    }
    g.onmouseenter = g.onfocus = show;
    g.onmouseleave = g.onblur = () => (tip.hidden = true);
    g.onclick = () => highlight(selected === v.path ? null : v.path);
    g.onkeydown = (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        g.onclick();
      }
    };
    layer.append(g);
  }
  highlight(null);
  function reset() {
    x = y = 0;
    z = 1;
    transform();
    highlight(null);
  }
  const controls = el("div", "zoom");
  for (const [symbol, label, fn] of [
    ["plus", "Zoom in", () => zoom(1.25)],
    ["minus", "Zoom out", () => zoom(0.8)],
    ["reset", "Reset view", reset],
  ]) {
    const button = btn(icon(symbol), fn, "icon");
    button.title = label;
    button.setAttribute("aria-label", label);
    controls.append(button);
  }
  plot.append(controls);
  graph.onwheel = (e) => {
    if (!e.ctrlKey && !e.metaKey) return;
    e.preventDefault();
    const rect = graph.getBoundingClientRect();
    zoom(e.deltaY < 0 ? 1.15 : 1 / 1.15, e.clientX - rect.left, e.clientY - rect.top);
  };
  let drag;
  graph.onpointerdown = (e) => {
    if (e.target.closest(".node")) return;
    graph.setPointerCapture(e.pointerId);
    drag = [e.clientX - x, e.clientY - y];
  };
  graph.onpointermove = (e) => {
    if (drag) {
      x = e.clientX - drag[0];
      y = e.clientY - drag[1];
      transform();
    }
  };
  graph.onlostpointercapture = () => (drag = null);
  for (const d of [...new Set(nodes.map((v) => directory(v.path)))].sort()) {
    legend.append(el("span", "line", key(d + "/"), d === "." ? "root" : d));
  }
  legend.append(el("span", "push", nodes.length + " files · " + edges.length + " edges"));
  host.append(
    el(
      "p",
      "hint pad",
      "Node size shows commits. Thicker links mean higher Jaccard similarity. Drag to pan, Ctrl + scroll to zoom, select a node to inspect.",
    ),
  );
}

const shared = col("shared", "Shared"),
  jac = col("jaccard", "Jaccard", dec),
  mult = col("lift", "Lift", lift);
function coupling() {
  title(
    "Change coupling",
    num(S.eligible) +
      " eligible commits. Co-change can suggest where to look for related work. It cannot establish a code dependency.",
  );
  const search = input("search", "Search file paths");
  const min = input("range", "Minimum Jaccard", C.min_jaccard);
  min.min = C.min_jaccard;
  min.max = 1;
  min.step = 0.01;
  min.value = C.min_jaccard;
  const val = el("b", "", dec(C.min_jaccard));
  const evidence = input("number", "Minimum shared commits", C.min_shared);
  evidence.min = C.min_shared;
  const factor = input("number", "Minimum lift", C.min_lift);
  factor.min = C.min_lift;
  factor.step = 0.1;
  const graph = el("div", "wide"),
    list = el("div", "block");
  const controls = el(
    "div",
    "toolbar",
    search,
    el("label", "", "Jaccard ≥", min, val),
    el("label", "", "Shared ≥", evidence),
    el("label", "", "Lift ≥", factor),
  );
  view.append(panel(controls, graph), list);
  function update() {
    val.textContent = dec(+min.value);
    const q = search.value.trim();
    const rows = D.pairs.filter(
      (p) =>
        p.jaccard >= +min.value &&
        p.shared >= +evidence.value &&
        p.lift >= +factor.value &&
        (!q || contains(p.a, q) || contains(p.b, q)),
    );
    graph.replaceChildren();
    network(graph, rows);
    list.replaceChildren(
      panel(
        head(
          "File relationships",
          "network",
          hint(num(rows.length) + " pairs · select a path to explore"),
        ),
        table(
          rows,
          [
            pathCol("a", "File A"),
            pathCol("b", "File B"),
            shared,
            col("count_a", "A"),
            col("count_b", "B"),
            col("support", "Support", pct),
            col("ab", "A → B", pct),
            col("ba", "B → A", pct),
            jac,
            mult,
          ],
          "jaccard",
        ),
      ),
    );
  }
  for (const field of [evidence, factor]) {
    field.onchange = () => {
      if (!field.value || +field.value < +field.min) field.value = field.min;
      update();
    };
  }
  controls.oninput = update;
  update();
}
function hotspots() {
  title(
    "Activity hotspots",
    "The score combines " +
      pct(C.frequency_weight) +
      " frequency rank and " +
      pct(1 - C.frequency_weight) +
      " churn rank. Active files are candidates for review. Activity alone says nothing about code quality.",
  );
  const peak = D.files.reduce((v, f) => Math.max(v, f.churn), 1);
  view.append(
    panel(
      head("Files by activity", "flame", hint("Select a path to explore impact")),
      table(
        D.files,
        [
          pathCol(),
          col("score", "Score", (n) => el("span", "", track(n / 100), n.toFixed(1))),
          col("commits", "Commits"),
          col("churn", "Churn", (n) => el("span", "", track(n / peak, "blue"), num(n))),
          col("added", "Added"),
          col("deleted", "Deleted"),
          col("contributors", "Authors"),
          col("months", "Months"),
          col("dominant", "Top share", pct),
          col("hhi", "HHI", dec),
          col("first", "First", String),
          col("last", "Latest", String),
          col("frequency_rank", "Frequency rank", pct),
          col("churn_rank", "Churn rank", pct),
          col("binary", "Binary touches"),
        ],
        "score",
        ["path"],
      ),
    ),
  );
}
function impact() {
  title(
    "Impact explorer",
    "Choose a file to see how often other paths changed alongside it. Confidence is measured from the selected file to its neighbor.",
  );
  const search = input("search", "Search all files");
  const pick = select("Selected file", []);
  const body = el("div");
  function show() {
    body.replaceChildren();
    if (!pick.value) {
      body.append(empty("No files match your search."));
      return;
    }
    seed = pick.value;
    const rows = D.pairs
      .filter((p) => p.a === seed || p.b === seed)
      .map((p) => ({ ...p, path: p.a === seed ? p.b : p.a, confidence: p.a === seed ? p.ab : p.ba }));
    rows.sort((a, b) => b.shared - a.shared || orderText(a.path, b.path));
    body.append(
      el(
        "div",
        "detail line",
        code(seed),
        num(fileMap.get(seed).eligible) + " eligible commits · " + rows.length + " related files",
      ),
    );
    if (rows.length)
      body.append(
        table(
          rows,
          [
            pathCol("path", "Related file"),
            col("confidence", "Confidence", (n) => el("span", "", track(n), pct(n))),
            shared,
            mult,
            jac,
          ],
          "confidence",
        ),
      );
    else
      body.append(
        empty("Insufficient evidence. No relationship passes all three thresholds for this file."),
      );
  }
  function choices() {
    pick.replaceChildren();
    for (const f of D.files)
      if (contains(f.path, search.value)) pick.add(new Option(f.path, f.path, false, f.path === seed));
    show();
  }
  pick.onchange = show;
  search.oninput = choices;
  view.append(
    panel(el("div", "toolbar", search, pick), body),
    el(
      "p",
      "pad",
      "Evidence required: " +
        C.min_shared +
        " shared commits, Jaccard ≥ " +
        C.min_jaccard +
        " and lift ≥ " +
        C.min_lift +
        ".",
    ),
  );
  choices();
  const ev = D.evaluation;
  if (ev) {
    view.append(
      panel(
        head("Chronological evaluation", "chart", hint(ev.seeds + " seed cases")),
        table(
          [
            { model: "Historical coupling", ...ev.coupling },
            { model: "Popularity", ...ev.popular },
          ],
          [
            col("model", "Model", String, true),
            col("precision", "Precision@5", pct),
            col("recall", "Recall@5", pct),
          ],
          "precision",
        ),
        el(
          "p",
          "pad",
          "Trained on the first " +
            ev.train +
            " eligible commits. Evaluated on multi-file changes in the final " +
            ev.test +
            " commits, including previously unseen files. Missing predictions count as misses.",
        ),
      ),
    );
  } else if (C.evaluate)
    view.append(empty("Too little chronological evidence to evaluate recommendations."));
}
function contributors() {
  title(
    "Contributors",
    num(S.single) +
      " of " +
      num(S.files) +
      " paths have a single observed contributor. Commit counts describe recorded activity. They cannot measure productivity or capture all knowledge.",
  );
  view.append(
    panel(
      head("Contribution distribution", "users"),
      table(
        D.people,
        [
          col("name", "Name", String, true),
          col("commits", "Commits"),
          col("share", "Commit share", pct),
          col("months", "Active months"),
          col("touches", "File touches"),
          col("touch_share", "Touch share", pct),
        ],
        "name",
        ["name"],
        "Find contributor",
      ),
    ),
  );
  const dirs = panel(
    head(
      "Directory concentration",
      "file",
      hint("HHI closer to 1 indicates more concentrated activity"),
    ),
    table(
      D.directories,
      [
        col("path", "Directory", code, true),
        col("commits", "Commits", (n) => el("span", "", track(n / D.directories[0].commits), num(n))),
        col("contributors", "Contributors"),
        col("dominant", "Top share", pct),
        col("hhi", "HHI", dec),
      ],
      "commits",
      ["path"],
      "Find directory",
    ),
  );
  dirs.classList.add("block");
  view.append(dirs);
}

function chart(items, field, label, format) {
  const area = el("div", "chart"),
    ticks = el("div", "ticks");
  const peak = items.reduce((a, b) => Math.max(a, b[field]), 1);
  const caption = el("p", "hint", label + " · Select a bar for details");
  for (const item of items) {
    const text = item.month + " · " + num(item[field]) + " " + label.toLowerCase();
    const update = () => (caption.textContent = text);
    const b = btn(el("span", "", num(item[field])), update, "column");
    b.style.height = (item[field] / peak) * 86 + "%";
    b.style.backgroundColor = field === "deleted" ? "var(--warn)" : "var(--accent)";
    b.title = text;
    b.setAttribute("aria-label", text);
    b.onfocus = b.onmouseenter = update;
    area.append(b);
    ticks.append(el("span", "", format(item.month)));
  }
  return el("div", "pad", caption, el("div", "scroll", el("div", "chartbox", area, ticks)));
}
function evolution() {
  title(
    "Evolution",
    "UTC commit dates. Blank dates outside the observed interval are unknown. Within the interval, zero means no retained activity. Boundary months can be partial.",
  );
  const byDay = new Map(D.daily.map((d) => [d.day, d]));
  const year = select(
    "Calendar year",
    [...new Set(months.map((m) => m.month.slice(0, 4)))].reverse().map((y) => [y, y]),
  );
  const calendar = el("div", "calendar"),
    caption = el("p", "hint");
  const scroller = el("div", "scroll", calendar);
  function draw() {
    calendar.replaceChildren();
    caption.textContent = "Darker squares indicate more commits. Select a day to inspect activity.";
    const d = new Date(year.value + "-01-01T00:00:00Z");
    const pad = (d.getUTCDay() + 6) % 7;
    const axis = el("div", "axis");
    const labels = el(
      "div",
      "weekdays",
      ...["Mon", "", "Wed", "", "Fri", "", "Sun"].map((t) => el("span", "", t)),
    );
    scroller.replaceChildren(el("div", "calbox", axis, labels, calendar));
    let idx = pad;
    for (let i = 0; i < pad; i++) calendar.append(el("span"));
    const peak = D.daily.reduce((a, b) => Math.max(a, b.commits), 1);
    while (String(d.getUTCFullYear()) === year.value) {
      if (d.getUTCDate() === 1) {
        const label = el("span", "", d.toLocaleDateString("en-GB", { month: "short", timeZone: "UTC" }));
        label.style.left = Math.floor(idx / 7) * 17 + "px";
        axis.append(label);
      }
      idx++;
      const iso = d.toISOString().slice(0, 10),
        info = byDay.get(iso);
      if (iso < S.first || iso > S.last) calendar.append(el("span"));
      else {
        const text =
          dayLabel(iso) +
          " · " +
          (info
            ? info.commits +
              " commits · +" +
              info.added +
              " / −" +
              info.deleted +
              " lines · " +
              info.authors.length +
              " contributors"
            : "0 commits");
        const show = () => (caption.textContent = text);
        const b = btn("", show, "day");
        b.title = text;
        b.setAttribute("aria-label", text);
        b.onfocus = b.onmouseenter = show;
        if (info)
          b.style.backgroundColor =
            "color-mix(in srgb,var(--accent) " + (25 + (75 * info.commits) / peak) + "%, var(--faint))";
        calendar.append(b);
      }
      d.setUTCDate(d.getUTCDate() + 1);
    }
    scroller.scrollLeft = 0;
  }
  year.onchange = draw;
  draw();
  const options = [
    ["commits", "Commits"],
    ["added", "Lines added"],
    ["deleted", "Lines removed"],
    ["churn", "Code churn"],
    ["contributors", "Active contributors"],
  ];
  const metric = select("Monthly metric", options);
  const bars = el("div");
  function plot() {
    bars.replaceChildren(
      chart(
        months,
        metric.value,
        metric.selectedOptions[0].text,
        (m) => m.slice(5) + "/" + m.slice(2, 4),
      ),
    );
  }
  metric.onchange = plot;
  plot();
  const weekly = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map((month) => ({
    month,
    commits: 0,
  }));
  for (const d of D.daily) weekly[(new Date(d.day).getUTCDay() + 6) % 7].commits += d.commits;
  view.append(panel(head("Activity calendar", "calendar", year), el("div", "pad", scroller, caption)));
  for (const n of [
    panel(head("Monthly trends", "chart", metric), bars),
    panel(head("Commits by weekday", "chart"), chart(weekly, "commits", "Commits", String)),
    panel(
      head("Monthly detail", "grid"),
      table(
        months,
        [col("month", "Month", String, true), ...options.map(([k, v]) => col(k, v))],
        "month",
      ),
    ),
  ]) {
    n.classList.add("block");
    view.append(n);
  }
}
function method() {
  title(
    "Methodology",
    "All metrics use committed history reachable from the selected HEAD. Local edits and untracked files are outside this report.",
  );
  const box = el("div", "reading");
  function section(name, ...lines) {
    box.append(el("section", "", el("h2", "", name), ...lines.map((t) => el("p", "", t))));
  }
  section(
    "History & scope",
    D.repository +
      " · " +
      D.branch +
      " · " +
      (C.since || "earliest available") +
      " through " +
      (C.until || "latest available") +
      " UTC · " +
      (C.max_commits ? C.max_commits + " log entries maximum" : "no commit cap") +
      ".",
    S.read +
      " entries read. Skipped " +
      E.merges +
      " merges to avoid duplicate changes, " +
      E.empty +
      " empty commits and " +
      E.filtered +
      " commits with only excluded files. " +
      S.commits +
      " commits remain. Excluded " +
      E.changes +
      " changes across " +
      E.paths +
      " unique paths.",
    "Git classifies " +
      (S.statuses.A || 0) +
      " additions, " +
      (S.statuses.D || 0) +
      " deletions and " +
      (S.statuses.R || 0) +
      " renames. Renames count at the destination. Earlier names remain separate. Binary touches (" +
      S.binary +
      ") count toward activity without textual churn.",
  );
  section(
    "Filters",
    "Directory names: " + C.directories.join(", ") + ".",
    "File patterns: " + C.filenames.join(", ") + ".",
    "Additional case-sensitive path globs: " + (C.exclude.join(", ") || "none") + ".",
  );
  section(
    "Activity hotspots",
    "Churn = added lines + deleted lines. It measures editing volume, never current size. Score = 100 × (" +
      C.frequency_weight +
      " × commit rank + " +
      Number((1 - C.frequency_weight).toFixed(6)) +
      " × churn rank).",
    "Ranks run from 0 to 1 with averaged positions for ties and 0.5 for a single file. High activity can be routine.",
  );
  section(
    "Change coupling",
    E.large +
      " commits exceeded " +
      C.max_files +
      " retained files. After removing these, N = " +
      S.eligible +
      " eligible commits including single-file changes. " +
      num(S.observed_pairs) +
      " observed pairs, " +
      num(S.pairs) +
      " retained.",
    "For file counts A and B and shared count K: support = K/N, confidence A → B = K/A, reverse = K/B, Jaccard = K/(A+B−K), lift = KN/(AB). Lift compares observed overlap with independent change.",
    "Minimums: " +
      C.min_shared +
      " shared commits, " +
      C.min_jaccard +
      " Jaccard, " +
      C.min_lift +
      " lift. Graphs show up to 48 files and 96 edges by Jaccard, halved on narrow screens. Tables include every passing pair. Association cannot prove a dependency.",
    "Impact suggestions use directional confidence, breaking ties by shared commits then path. Optional evaluation splits eligible commits at 80% in time order, moving equal timestamps together. Precision = hits / 5, recall = hits / other files. Both average all seed cases in multi-file test commits. Popularity uses training frequency.",
  );
  section(
    "Contributions",
    "Each author receives one count per commit in each exact parent directory or path touched. A file touch is one distinct path in one commit. HHI = sum of squared author shares. One author gives 1. Two equal shares give 0.5.",
    "Mailmap-normalized authors · " +
      (C.anonymize ? "anonymized" : "names shown") +
      ". Squashes, shared identities, pair programming and missing history limit interpretation. These measures cannot quantify individual quality or team knowledge.",
  );
  view.append(box);
}
const pages = { overview, hotspots, coupling, impact, contributors, evolution, method };
function render() {
  const requested = location.hash.slice(1);
  const page = Object.hasOwn(pages, requested) ? requested : "overview";
  for (const a of document.querySelectorAll("nav a")) {
    if (a.hash === "#" + page) {
      a.setAttribute("aria-current", "page");
      a.scrollIntoView({ block: "nearest", inline: "nearest" });
    } else a.removeAttribute("aria-current");
  }
  view.replaceChildren();
  pages[page]();
  window.scrollTo(0, 0);
}
document.querySelectorAll("[data-icon]").forEach((n) => n.append(icon(n.dataset.icon)));
document.getElementById("dates").textContent = dayLabel(S.first) + " – " + dayLabel(S.last);
const theme = document.getElementById("theme");
function mode(dark) {
  document.documentElement.classList.toggle("dark", dark);
  theme.replaceChildren(icon(dark ? "sun" : "moon"));
}
mode(matchMedia("(prefers-color-scheme: dark)").matches);
theme.onclick = () => mode(!document.documentElement.classList.contains("dark"));
window.addEventListener("hashchange", render);
render();
