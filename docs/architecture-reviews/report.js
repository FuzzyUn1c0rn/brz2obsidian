const data = window.importData;
const byId = id => document.getElementById(id);
const groups = new Map(data.groups.map(group => [group.id, group]));
const gitBase = "https://github.com/FuzzyUn1c0rn/brz2obsidian/blob/" + data.commit + "/";
const kindText = {
  in: "Inward dependencies",
  out: "Outward under this layer mapping",
  peer: "Same-layer dependencies",
  own: "Within-group dependencies",
};

function element(tag, text, className) {
  const result = document.createElement(tag);
  if (text !== undefined) result.textContent = text;
  if (className) result.className = className;
  return result;
}

function sourceLink(label, path, start, end) {
  const link = element("a", label);
  link.href = gitBase + path + "#L" + start + (end ? "-L" + end : "");
  return link;
}

function pressed(selector, selected) {
  document.querySelectorAll(selector).forEach(button => {
    button.setAttribute("aria-pressed", String(button === selected));
  });
}

function goToFinding(id) {
  setFilter("all");
  const card = byId(id);
  card.querySelector("details").open = true;
  window.location.hash = id;
  card.scrollIntoView({ block: "start" });
  card.focus({ preventScroll: true });
}

function displayLayer(layer) {
  const panel = byId("layer-detail");
  const content = layerContent[layer];
  const ring = document.querySelector(".ring[data-layer='" + layer + "']");
  pressed(".ring button", ring.querySelector("button"));
  document.querySelectorAll(".ring").forEach(candidate => {
    candidate.classList.toggle("is-active", candidate === ring);
  });
  const list = element("ul", undefined, "module-list");
  for (const [groupId, explanation] of content.items) {
    const group = groups.get(groupId);
    const row = element("li");
    row.append(element("strong", group.label), element("span", group.count + " files", "mono"), element("small", explanation));
    list.append(row);
  }
  const link = element("a", content.note[1]);
  link.href = "#" + content.note[0];
  link.addEventListener("click", (event) => {
    event.preventDefault();
    goToFinding(content.note[0]);
  });
  const note = element("p");
  note.append(link);
  panel.replaceChildren(element("h3", content.title), element("p", content.principle), list, note);
}

function displayFlow(view, option = 0) {
  const choices = flows[view];
  const current = choices[option];
  const options = byId("flow-options");
  options.replaceChildren();
  options.hidden = choices.length === 1;
  choices.forEach((choice, index) => {
    const button = element("button", choice.label);
    button.type = "button";
    button.setAttribute("aria-pressed", String(index === option));
    button.addEventListener("click", () => {
      displayFlow(view, index);
      options.children[index].focus();
    });
    options.append(button);
  });
  const steps = byId("flow-steps");
  steps.replaceChildren();
  steps.style.setProperty("--steps", current.steps.length);
  current.steps.forEach(([label, title, description, file, line], index) => {
    const button = element("button");
    button.type = "button";
    button.append(element("span", String(index + 1).padStart(2, "0"), "step-number"), element("strong", label));
    button.addEventListener("click", () => {
      pressed("#flow-steps button", button);
      byId("flow-detail").replaceChildren(
        element("h3", title), element("p", description), sourceLink(file.split("/").pop() + ":" + line, file, line),
      );
    });
    steps.append(button);
  });
  steps.firstElementChild.click();
}

document.querySelectorAll("[data-view]").forEach(button => {
  button.addEventListener("click", () => {
    const view = button.dataset.view;
    pressed("[data-view]", button);
    byId("layers").hidden = view !== "layers";
    byId("runtime").hidden = view === "layers";
    byId("map-mode").textContent = view === "layers"
      ? "Clean Architecture · repository mapping"
      : "Runtime control flow · select a step";
    if (view !== "layers") displayFlow(view);
  });
});

document.querySelectorAll(".ring").forEach(ring => {
  ring.querySelector("button").addEventListener("click", () => displayLayer(Number(ring.dataset.layer)));
});

const edgeMap = new Map();
const matrixButtons = new Map();
for (const row of data.edges) {
  const key = row[2] + "/" + row[3];
  if (!edgeMap.has(key)) edgeMap.set(key, []);
  edgeMap.get(key).push(row);
}

function direction(source, target) {
  if (source === target) return "own";
  if (source.layer === target.layer) return "peer";
  return source.layer > target.layer ? "in" : "out";
}

function showEdges(source, target, sites, button) {
  pressed(".matrix td button", button);
  byId("edge-title").textContent = source.label + " → " + target.label;
  const deferred = sites.filter(row => row[5] === "function").length;
  byId("edge-description").textContent =
    kindText[direction(source, target)] + " · " + sites.length + " " +
    (sites.length === 1 ? "import site" : "import sites") + (deferred ? " · " + deferred + " function-local" : "");
  const reverse = byId("reverse");
  const opposite = matrixButtons.get(target.id + "/" + source.id);
  reverse.hidden = !opposite || source === target;
  reverse.onclick = () => opposite.click();
  const list = byId("edge-list");
  const rows = sites.map(([path, line, , , module, timing, statement]) => {
    const item = element("li");
    item.append(
      sourceLink(path.replace(/^src\//, "") + ":" + line, path, line),
      element("code", statement),
      element("code", module + " · " + timing),
    );
    return item;
  });
  list.replaceChildren(...rows);
  list.scrollTop = 0;
}

function buildMatrix() {
  const table = byId("matrix");
  const headerRow = table.createTHead().insertRow();
  for (const label of ["From ↓ / To →", ...data.groups.map(group => group.label)]) {
    const heading = element("th");
    heading.scope = "col";
    heading.append(element("span", label));
    headerRow.append(heading);
  }
  const body = table.createTBody();
  let initial;
  for (const source of data.groups) {
    const row = body.insertRow();
    const heading = element("th", source.label);
    heading.scope = "row";
    row.append(heading);
    for (const target of data.groups) {
      const cell = row.insertCell();
      const sites = edgeMap.get(source.id + "/" + target.id);
      if (!sites) {
        cell.textContent = "·";
        cell.className = "empty";
        continue;
      }
      const button = element("button", sites.length, direction(source, target));
      button.type = "button";
      button.setAttribute("aria-label", source.label + " to " + target.label + ", " + sites.length + " import sites");
      button.setAttribute("aria-pressed", "false");
      button.addEventListener("click", () => showEdges(source, target, sites, button));
      matrixButtons.set(source.id + "/" + target.id, button);
      cell.append(button);
      if (source.id === "review" && target.id === "publication") initial = button;
    }
  }
  (initial || table.querySelector("button")).click();
}

function setFilter(kind) {
  pressed("[data-filter]", document.querySelector("[data-filter='" + kind + "']"));
  document.querySelectorAll(".finding").forEach(card => {
    card.hidden = kind !== "all" && kind !== card.dataset.kind;
  });
}

function buildFindings() {
  const list = byId("finding-list");
  for (const finding of findings) {
    const card = element("article", undefined, "finding");
    card.id = finding.id;
    card.dataset.kind = finding.kind;
    card.tabIndex = -1;
    const details = element("details");
    const links = element("ul", undefined, "sources");
    for (const ref of finding.refs) {
      const row = element("li");
      row.append(sourceLink(...ref));
      links.append(row);
    }
    details.append(element("summary", "Source evidence"), links);
    const impact = element("p");
    impact.append(element("strong", "Effect. "), document.createTextNode(finding.impact));
    const correction = element("p");
    correction.append(element("strong", "Next step. "), document.createTextNode(finding.change));
    card.append(element("div", finding.rank, "priority"), element("h3", finding.title), element("p", finding.observation), impact, correction, details);
    list.append(card);
  }
  document.querySelectorAll("[data-filter]").forEach(button => {
    button.addEventListener("click", () => setFilter(button.dataset.filter));
  });
  document.querySelectorAll("[data-find]").forEach(link => {
    link.addEventListener("click", event => {
      event.preventDefault();
      goToFinding(link.hash.slice(1));
    });
  });
}

const files = data.groups.reduce((sum, group) => sum + group.count, 0);
const crossGroup = data.edges.filter(row => row[2] !== row[3]).length;
const snapshotLink = element("a", data.commit.slice(0, 8));
snapshotLink.href = "https://github.com/FuzzyUn1c0rn/brz2obsidian/commit/" + data.commit;
byId("snapshot").append(snapshotLink);
byId("scope").textContent = files + " files · " + data.edges.length.toLocaleString("en-US") + " import sites";
byId("method-count").textContent = data.branch + " at " + data.commit + ". " +
  files + " tracked source files across " + data.groups.length + " groups, with " + crossGroup + " cross-group import sites.";
byId("outside").textContent = "Selected external imports in the core and shared values groups: " +
  data.external.filter(([group]) => group === "rules" || group === "contracts")
    .map(([group, name, count]) => groups.get(group).label + " → " + name + " (" + count + ")").join(", ") + ".";

buildMatrix();
buildFindings();
displayLayer(1);
const fromHash = byId(window.location.hash.slice(1));
if (fromHash?.matches(".finding")) fromHash.querySelector("details").open = true;
