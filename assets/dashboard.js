"use strict";

const REFRESH_MS = 60_000;
const MARGIN = { top: 10, right: 8, bottom: 22, left: 40 };
const DAY = 86_400;
// Column of each metric in a history point; column 0 is the time
const COLUMNS = { temperature: 1, cpu_usage: 2, ram_usage: 3, ping_time: 4 };

const number = new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 1 });
const fullDate = new Intl.DateTimeFormat("fr-FR", { dateStyle: "short", timeStyle: "short" });
const hour = new Intl.DateTimeFormat("fr-FR", { hour: "2-digit", minute: "2-digit" });
const day = new Intl.DateTimeFormat("fr-FR", { day: "2-digit", month: "2-digit" });

function svg(name, attributes = {}, text) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", name);
  for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
  if (text !== undefined) node.textContent = text;
  return node;
}

function html(name, className, text) {
  const node = document.createElement(name);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

/** Axis bounds and step: percentages keep 0-100, the others follow the values. */
function valueScale(metric, values) {
  if (metric === "cpu_usage" || metric === "ram_usage") return { min: 0, max: 100, step: 25 };
  let low = metric === "ping_time" ? 0 : Math.min(...values);
  let high = Math.max(...values);
  if (high - low < 4) {
    high = low + 4;
  }
  const rough = (high - low) / 4;
  const power = 10 ** Math.floor(Math.log10(rough));
  const step = [1, 2, 5, 10].map((factor) => factor * power).find((candidate) => candidate >= rough);
  low = Math.floor(low / step) * step;
  high = Math.ceil(high / step) * step;
  return { min: low, max: high, step };
}

/** Local midnights for several days, round hours for one day. */
function timeTicks(start, end, width) {
  const ticks = [];
  const daily = end - start > 2 * DAY;
  const room = Math.max(2, Math.floor(width / 70));
  const count = (end - start) / (daily ? DAY : 3600);
  const every = (daily ? [1, 2, 5, 10] : [2, 3, 6, 12]).find((step) => count / step <= room) ?? 12;
  const cursor = new Date(start * 1000);
  cursor.setHours(0, 0, 0, 0);
  while (cursor.getTime() / 1000 <= end) {
    const time = cursor.getTime() / 1000;
    if (time >= start) ticks.push({ time, label: (daily ? day : hour).format(cursor) });
    if (daily) cursor.setDate(cursor.getDate() + every);
    else cursor.setHours(cursor.getHours() + every);
  }
  return ticks;
}

/** Splits the points where the collection stopped, so that no line crosses a period without data. */
function segments(points) {
  const steps = points.slice(1).map((point, i) => point.time - points[i].time).sort((a, b) => a - b);
  // The usual interval is unknown with fewer than two gaps: such points stay apart
  const longest = steps.length < 2 ? 0 : 3 * steps[Math.floor((steps.length - 1) / 2)];
  const result = [];
  points.forEach((point, i) => {
    if (i === 0 || point.time - points[i - 1].time > longest) result.push([]);
    result.at(-1).push(point);
  });
  return result;
}

function drawChart(panel, history, start, end) {
  const chart = panel.querySelector(".chart");
  const { metric, unit } = panel.dataset;
  const points = history
    .map((row) => ({ time: row[0], value: row[COLUMNS[metric]] }))
    .filter((point) => point.value !== null);
  if (!points.length) {
    chart.replaceChildren(html("p", "no-data", "Aucune mesure sur cette période"));
    return;
  }

  const width = chart.clientWidth;
  const height = chart.clientHeight;
  const scale = valueScale(metric, points.map((point) => point.value));
  const right = width - MARGIN.right;
  const bottom = height - MARGIN.bottom;
  const x = (time) => MARGIN.left + (Math.max(time, start) - start) / (end - start) * (right - MARGIN.left);
  const y = (value) => bottom - (value - scale.min) / (scale.max - scale.min) * (bottom - MARGIN.top);

  const title = panel.querySelector("h3").textContent;
  const root = svg("svg", { viewBox: `0 0 ${width} ${height}`, role: "img", "aria-label": `Historique : ${title}` });
  for (let i = 0; scale.min + i * scale.step <= scale.max + scale.step / 2; i++) {
    const value = scale.min + i * scale.step;
    root.append(
      svg("line", { class: i ? "grid" : "axis", x1: MARGIN.left, x2: right, y1: y(value), y2: y(value) }),
      svg("text", { x: MARGIN.left - 8, y: y(value) + 4, "text-anchor": "end" }, number.format(value)),
    );
  }
  for (const { time, label } of timeTicks(start, end, right - MARGIN.left)) {
    const half = 16;
    if (x(time) - half < MARGIN.left || x(time) + half > width) continue;
    root.append(svg("text", { x: x(time), y: height - 5, "text-anchor": "middle" }, label));
  }
  for (const segment of segments(points)) {
    if (segment.length === 1) {
      root.append(svg("circle", { class: "dot", cx: x(segment[0].time), cy: y(segment[0].value), r: 4 }));
    } else {
      const path = segment.map((point) => `${x(point.time).toFixed(1)},${y(point.value).toFixed(1)}`).join("L");
      root.append(svg("path", { class: "line", d: `M${path}` }));
    }
  }

  const cursor = svg("g", { visibility: "hidden" });
  const rule = svg("line", { class: "cursor", y1: MARGIN.top, y2: bottom });
  const dot = svg("circle", { class: "dot", r: 5 });
  cursor.append(rule, dot);
  root.append(cursor);
  const tooltip = html("div", "tooltip");
  tooltip.hidden = true;
  chart.replaceChildren(root, tooltip);

  chart.onpointermove = (event) => {
    const position = event.clientX - chart.getBoundingClientRect().left;
    const nearest = points.reduce((best, point) =>
      Math.abs(x(point.time) - position) < Math.abs(x(best.time) - position) ? point : best);
    const left = x(nearest.time);
    rule.setAttribute("x1", left);
    rule.setAttribute("x2", left);
    dot.setAttribute("cx", left);
    dot.setAttribute("cy", y(nearest.value));
    cursor.setAttribute("visibility", "visible");
    tooltip.replaceChildren(
      html("strong", "", `${number.format(nearest.value)} ${unit}`),
      fullDate.format(nearest.time * 1000),
    );
    tooltip.hidden = false;
    const beside = left + 12 + tooltip.offsetWidth > width ? left - 12 - tooltip.offsetWidth : left + 12;
    tooltip.style.left = `${Math.max(0, beside)}px`;
  };
  chart.onpointerleave = () => {
    cursor.setAttribute("visibility", "hidden");
    tooltip.hidden = true;
  };
}

function fillTable(machine, history) {
  const table = html("table");
  const head = table.createTHead().insertRow();
  head.append(html("th", "", "Heure"));
  for (const panel of machine.querySelectorAll(".panel")) {
    head.append(html("th", "", `${panel.querySelector("h3").textContent} (${panel.dataset.unit})`));
  }
  const body = table.createTBody();
  for (const [time, ...values] of history.toReversed()) {
    const row = body.insertRow();
    row.insertCell().textContent = fullDate.format(time * 1000);
    for (const value of values) row.insertCell().textContent = value === null ? "—" : number.format(value);
  }
  machine.querySelector(".table").replaceChildren(table);
}

function draw() {
  const main = document.getElementById("machines");
  const start = Number(main.dataset.start);
  const end = Number(main.dataset.end);
  for (const machine of main.querySelectorAll(".machine")) {
    const history = JSON.parse(machine.dataset.history);
    for (const panel of machine.querySelectorAll(".panel")) drawChart(panel, history, start, end);
    const time = machine.querySelector("time");
    time.textContent = fullDate.format(new Date(time.dateTime));
    const details = machine.querySelector("details");
    details.ontoggle = () => details.open && fillTable(machine, history);
    if (details.open) fillTable(machine, history);
  }
}

/** Loads the page again in the background and replaces only the machines. */
async function refresh() {
  const status = document.getElementById("refresh");
  try {
    const response = await fetch(location.href, { cache: "no-store", signal: AbortSignal.timeout(20_000) });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const page = new DOMParser().parseFromString(await response.text(), "text/html");
    const next = page.getElementById("machines");
    if (!next) throw new Error("unexpected page");
    const opened = new Set([...document.querySelectorAll("details[open]")].map((node) => node.closest(".machine").dataset.name));
    for (const machine of next.querySelectorAll(".machine")) {
      machine.querySelector("details").open = opened.has(machine.dataset.name);
    }
    document.getElementById("machines").replaceWith(document.adoptNode(next));
    draw();
    status.textContent = `Actualisé à ${hour.format(new Date())}`;
  } catch {
    status.textContent = "⚠ Serveur injoignable, nouvel essai dans une minute";
  }
}

draw();
let resizing;
addEventListener("resize", () => {
  clearTimeout(resizing);
  resizing = setTimeout(draw, 150);
});
setInterval(() => document.hidden || refresh(), REFRESH_MS);
document.addEventListener("visibilitychange", () => document.hidden || refresh());
