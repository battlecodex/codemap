"use strict";
const $ = id => document.getElementById(id);
const bundle = JSON.parse($("snapshot").textContent);
const icons = {
  search:"M20 20l-4.7-4.7 M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0",
  list:"M8 5h13M8 12h13M8 19h13M3 5h.5M3 12h.5M3 19h.5",
  map:"M9 4H3v6h6zM21 4h-6v6h6zM15 16H9v5h6zM6 10v3h12v-3M12 13v3",
  keyboard:"M2 5h20v14H2zM6 9h.2M10 9h.2M14 9h.2M18 9h.2M6 12h.2M10 12h.2M14 12h.2M18 12h.2M8 15h8",
  inspect:"M3 3h18v18H3zM14 3v18M6 8h5M6 12h4",
  minus:"M5 12h14", plus:"M5 12h14M12 5v14",
  fit:"M4 9V4h5m6 0h5v5m0 6v5h-5M9 20H4v-5",
  Backend:"M3 4h18v6H3zM3 14h18v6H3zM7 7h.2M7 17h.2",
  Frontend:"M2 4h20v14H2zM8 21h8M12 18v3M2 9h20M6 6.5h.1",
  Worker:"M13 2L4 14h7l-1 8 10-13h-8z",
  Data:"M4 6c0-5 16-5 16 0s-16 5-16 0v12c0 5 16 5 16 0V6M4 12c0 5 16 5 16 0",
  Other:"M5 2h9l5 5v15H5zM14 2v6h5M8 13h8M8 17h6"
};
function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}
function svg(tag, attrs) {
  const n = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [k,v] of Object.entries(attrs)) n.setAttribute(k, v);
  return n;
}
function icon(name) {
  const i = svg("svg", {viewBox:"0 0 24 24", "aria-hidden":"true"});
  i.append(svg("path", {d:icons[name]}));
  return i;
}
document.querySelectorAll("[data-icon]").forEach(n => n.append(icon(n.dataset.icon)));

function layer(path) {
  for (const part of path.toLowerCase().split("/").slice(0,-1).reverse()) {
    if (/^(web|client|frontend|ui|components|pages|views)$/.test(part)) return "Frontend";
    if (/^(db|database|models|data|storage|migrations)$/.test(part)) return "Data";
    if (/^(workers?|jobs?|queue|tasks)$/.test(part)) return "Worker";
    if (/^(backend|api|services?|server|routes|controllers)$/.test(part)) return "Backend";
  }
  return "Other";
}
function model(doc) {
  const graph = doc.graph;
  const symbols = new Map(graph.nodes.map(n => [n.id, n]));
  const proofs = new Map(graph.evidence.map(p => [p.id, p]));
  const files = new Map();
  for (const n of graph.nodes) {
    if (n.kind !== "module") continue;
    const path = n.module, name = path.split("/").pop();
    files.set(path, {path, name, dir:path.slice(0, -name.length) || ".", layer:layer(path),
      node:n, defs:[], out:new Map(), incoming:new Map(), unknown:[], local:[]});
  }
  const owner = id => files.get(symbols.get(id).module);
  for (const n of graph.nodes) if (n.kind !== "module") files.get(n.module).defs.push(n);
  for (const edge of graph.edges) {
    if (edge.kind === "declares") continue;
    const a = owner(edge.source), b = owner(edge.target);
    if (a === b) { a.local.push(edge); continue; }
    if (!a.out.has(b)) { a.out.set(b, []); b.incoming.set(a, a.out.get(b)); }
    a.out.get(b).push(edge);
  }
  for (const u of graph.unresolved) owner(u.source).unknown.push(u);
  const all = [...files.values()].sort((a,b)=> a.path.localeCompare(b.path));
  for (const f of all) f.index = [f.path,...f.defs.map(d=>d.name)].join("\n").toLowerCase();
  return {doc, symbols, proofs, files, all};
}

// A union is for layout and visual overlays only. Never resolve evidence against it.
function overlay(models) {
  const files = new Map();
  for (const {all} of models) for (const f of all) {
    if (!files.has(f.path)) {
      files.set(f.path, {path:f.path, name:f.name, dir:f.dir, layer:f.layer, index:"",
        out:new Map(), incoming:new Map()});
    }
    files.get(f.path).index += "\n" + f.index;
  }
  for (const {all} of models) for (const f of all) for (const [target, edges] of f.out) {
    const a = files.get(f.path), b = files.get(target.path);
    a.out.set(b,edges);
    b.incoming.set(a,edges);
  }
  return {files,all:[...files.values()].sort((a,b)=>a.path.localeCompare(b.path))};
}

const models = (bundle.versions || [bundle]).map(model);
const delta = bundle.delta;
const union = delta ? overlay(models) : null;
let order = models.slice(), comparing = delta?.compatibility === "full";
let active = order[0], all = [], currentFiles;
const linkChanges = new Map((delta?.links || []).map(([a,b,k])=>[JSON.stringify([a,b]),k]));
const labels = {added:"+ Added",removed:"− Removed",modified:"~ Changed"};
const colors = {added:"#108164",removed:"#bc394e",modified:"#ae6115"};
function directed(kind) {
  if (order[0] === models[0]) return kind;
  return kind === "added" ? "removed" : kind === "removed" ? "added" : kind;
}
function change(path) {
  return comparing && Object.hasOwn(delta.modules,path) ? directed(delta.modules[path]) : null;
}
function statusMark(kind) {
  return el("span",labels[kind],"change "+kind);
}
function openFiles() {
  const body = $("fileRows");
  body.replaceChildren();
  $("fileTitle").textContent = "File changes · " + direction();
  if (!delta.files.length) body.append(el("p","No changes in comparable files."));
  for (const item of delta.files) {
    const row = el("div",undefined,"fileRow");
    const [before,after] = order[0] === models[0] ? [item.before,item.after] : [item.after,item.before];
    const renamed = item.kind === "renamed";
    row.append(renamed ? el("strong","Inferred rename") : statusMark(directed(item.kind)));
    const text = renamed ? before.path+" → "+after.path : item.key;
    row.append(el("code",text));
    body.append(row);
  }
  $("fileNote").textContent = delta.compatibility==="limited" ?
    "Limited comparison · "+delta.reasons.join(", ") : "File changes and graph changes are counted separately. Facts with only evidence updates · "+delta.evidence_changes;
  $("filesDialog").showModal();
}
const direction = () => order.map(m=>m.doc.snapshot).join(" → ");
function versionControls() {
  const title = comparing ? direction() : active.doc.snapshot;
  $("version").textContent = title;
  $("proofVersion").textContent = active.doc.snapshot;
  $("branch").textContent = comparing && order[0].doc.lane!==order[1].doc.lane ?
    order.map(m=>m.doc.lane).join(" → ") : active.doc.lane;
  $("meta").textContent = models.map(({doc})=>doc.snapshot+" · "+doc.lane+" · Graph SHA-256 "+doc.graph_hash).join("\n");
  document.title = title + " · Dependency map · Read Codebase";
  if (!delta) return;
  $("timeline").hidden = false;
  $("legend").hidden = delta.compatibility !== "full";
  $("swap").title = "Reverse comparison " + direction();
  order.forEach(({doc},i)=>{
    const b = $("side"+i);
    b.textContent=doc.snapshot;
    b.title=doc.lane+" · "+doc.snapshot;
    b.setAttribute("aria-pressed",!comparing && active===order[i]);
    b.onclick=()=>switchVersion(order[i],false);
  });
  $("compare").setAttribute("aria-pressed",comparing);
  $("compare").disabled=delta.compatibility!=="full";
  $("compare").onclick=()=>switchVersion(order[1],true);
  $("swap").onclick=()=>{
    order.reverse();
    switchVersion(comparing?order[1]:active,comparing);
  };
  $("fileChanges").textContent=delta.files.length+(delta.files.length===1?" file change":" file changes");
  $("fileChanges").onclick=openFiles;
  $("closeFiles").onclick=()=>$("filesDialog").close();
  $("limited").hidden=delta.compatibility==="full";
  if (!$("limited").hidden) {
    $("limited").textContent="Structural comparison unavailable · "+delta.reasons.join(", ")+". Inspect each snapshot separately.";
  }
  if (comparing) {
    const counts={added:0,removed:0,modified:0};
    for(const k of Object.values(delta.modules)) counts[directed(k)]++;
    $("legend").replaceChildren();
    for(const kind of Object.keys(counts)) {
      const badge=statusMark(kind);
      badge.append(" "+counts[kind]);
      $("legend").append(badge);
    }
    $("legend").append(el("span","→ Inferred"),el("span","? Unresolved"));
  } else {
    $("legend").replaceChildren(el("span","Snapshot "+active.doc.snapshot),el("span","→ Inferred"),el("span","? Unresolved"));
  }
}
function switchVersion(next, compare) {
  const previous = selected?.path;
  comparing = compare;
  active = next;
  const display = comparing ? union : active;
  all = display.all;
  currentFiles = display.files;
  selected = currentFiles.get(previous);
  versionControls();
  buildChips();
  refresh(active);
}

const degree = f => f.out.size + f.incoming.size;
const small = matchMedia("(max-width:760px)");
let selected, currentLayer = "All", listMode = small.matches, shown = [], visible = [];
let proofSide, focused = false, overview = false, page = 0;
function tile(f) {
  const i = el("i", undefined, "tile");
  i.append(icon(f.layer));
  return i;
}
function identify(f, full=false) {
  const n = el("span", undefined, "name");
  n.append(el("b", f.name), el("small", full ? f.path : f.dir));
  return n;
}
function reference(p,doc) {
  const ref = el("div", undefined, "proof");
  const [a,b] = p.lines;
  const title = p.path + " · L" + a + (b !== a ? "–" + b : "");
  ref.append(el("strong", (delta ? doc.snapshot+" · " : "")+title));
  if (p.symbol !== p.path) ref.append(p.symbol);
  if (p.role === "call") ref.append(" (call site)");
  ref.title = doc.snapshot + " · SHA-256 " + p.hash;
  return ref;
}
function groupTitle(title, count) {
  const heading = el("h3", title);
  heading.append(el("span", count));
  $("inspector").append(heading);
}
function disclosure(model, name, summary, items, target) {
  const {doc, symbols, proofs} = model;
  const box = el("details"), head = el("summary", name);
  head.append(el("small", summary));
  box.append(head);
  box.addEventListener("toggle", () => {
    if (!box.open || box.childElementCount > 1) return;
    if (target) {
      const go = el("button", "Inspect " + target.name);
      go.onclick = () => {
        selected = currentFiles.get(target.path);
        if (!shown.includes(selected)) resetFilters();
        refresh(model);
        focusSelection();
      };
      box.append(go);
    }
    for (const item of items) {
      if (item.target) {
        const label = item.kind + " · " + symbols.get(item.source).name + " → " + symbols.get(item.target).name;
        box.append(el("p", label + " · " + item.status));
      }
      for (const key of item.evidence) box.append(reference(proofs.get(key),doc));
    }
  });
  $("inspector").append(box);
  return box;
}
function inspect(display, preferred = active) {
  const panel = $("inspector");
  panel.replaceChildren();
  $("proofVersion").textContent=active.doc.snapshot;
  if (!display) { panel.append(el("p","Select a module to inspect its saved evidence.")); return; }
  const source = preferred.files.has(display.path) ? preferred : order.find(m=>m.files.has(display.path));
  proofSide = source;
  const {doc, proofs, symbols}=source, f=source.files.get(display.path);
  $("proofVersion").textContent=doc.snapshot;
  const identity = el("div", undefined, "identity " + f.layer.toLowerCase());
  identity.append(tile(f), identify(f, true));
  const line = el("div", undefined, "line");
  line.append(el("span", f.layer, "badge " + f.layer.toLowerCase()), "Estimated layer");
  if (change(f.path)) line.append(statusMark(change(f.path)));
  panel.append(identity,line);
  if (comparing) {
    const picker=el("div",undefined,"switch proofPicker");
    picker.setAttribute("role","group");
    picker.setAttribute("aria-label","Evidence snapshot");
    for(const m of order) {
      const exists=m.files.has(f.path);
      const b=el("button",m.doc.snapshot+(exists?"":" · absent"));
      b.disabled=!exists;
      b.setAttribute("aria-pressed",m===source);
      b.onclick=()=>{
        inspect(display,m);
        panel.querySelector('[aria-pressed="true"]').focus({preventScroll:true});
      };
      picker.append(b);
    }
    panel.append(picker);
  }
  panel.append(reference(proofs.get(f.node.evidence[0]),doc));
  for (const [title, pairs] of [["Depends on", f.out], ["Used by", f.incoming]]) {
    if (!pairs.size) continue;
    groupTitle(title, pairs.size);
    for (const [to, edges] of [...pairs].sort(([a],[b])=>a.path.localeCompare(b.path))) {
      const kinds = [...new Set(edges.map(e=>e.kind))].sort().join(", ");
      const kind = comparing && linkChange(title==="Depends on"?f:to, title==="Depends on"?to:f);
      disclosure(source, to.path, (kind?labels[kind]+" · ":"")+"Inferred · " + kinds, edges, to);
    }
  }
  for (const [title, entries] of [["Symbols",f.defs],["Within file",f.local],["Unresolved",f.unknown]]) {
    if (!entries.length) continue;
    groupTitle(title, entries.length);
    for (const item of entries) {
      const name = item.name || (item.target ? symbols.get(item.target).name : item.reason);
      const box = disclosure(source, name, item.kind + " · " + (item.status || "EXTRACTED"), [item]);
      if (item.name && query() && item.name.toLowerCase().includes(query())) box.open = true;
    }
  }
  panel.append(el("p","Static evidence from " + doc.snapshot + ". Locations refer to the saved version. Filters only affect the map and list."));
  if (!doc.profile.parser.calls) panel.append(el("p","This version predates call extraction."));
  if (!doc.profile.resolver || typeof doc.profile.resolver !== "object") panel.append(el("p","Local import resolution unavailable."));
  panel.scrollTop = 0;
}
function focusSelection() {
  const target = document.querySelector('[data-module][aria-pressed="true"]');
  if (target) target.focus();
}
function selectFile(f) {
  const keyboard = document.activeElement?.matches("[data-module]:focus-visible");
  selected = f;
  if (focused && !listMode) {
    refresh();
    if (keyboard) focusSelection();
  } else {
    updateSelection(f);
  }
  if (small.matches) {
    const panel = document.querySelector("aside");
    panel.focus({preventScroll:true});
    panel.scrollIntoView({block:"start"});
  }
}
function updateSelection(f) {
  for (const n of document.querySelectorAll("[data-module]")) n.setAttribute("aria-pressed",n.dataset.module === f.path);
  inspect(f, matchingSide(f, proofSide || active));
  if (!listMode) drawLinks();
}
function moduleButton(f, cls) {
  const b = el("button", undefined, cls + " " + f.layer.toLowerCase());
  b.dataset.module = f.path;
  b.setAttribute("aria-label",f.path + ", " + f.layer + ", " + degree(f) + " connections");
  b.setAttribute("aria-pressed", f === selected);
  b.title = f.path + " · " + f.layer;
  b.append(tile(f), identify(f,cls === "row"));
  const kind = change(f.path);
  if (kind) {
    b.dataset.change = kind;
    b.append(statusMark(kind));
    b.setAttribute("aria-label",b.getAttribute("aria-label")+", "+labels[kind]);
  }
  if (delta) {
    const count = (comparing ? order : [active]).map(m=>m.files.get(f.path)?.unknown.length ?? 0);
    if (count.some(Boolean)) {
      const note = "Unresolved · "+count.join(" → ");
      b.title += " · "+note;
      const flag = el("span","?","unknown");
      flag.title=note;
      b.append(flag);
      b.setAttribute("aria-label",b.getAttribute("aria-label")+", "+note);
    }
  }
  b.onclick = () => selectFile(f);
  return b;
}

// Place connected components in bands. Break cyclic ties without changing arrow direction.
const W=196, H=72, DX=278, DY=106, MAX=80;
let bounds, x, y, scale;
const PER_SIDE = 3;
function neighborhood() {
  // Show a complete page of incoming and outgoing links. Use a single slot for reciprocal pairs.
  const left = shown.filter(n=>selected.incoming.has(n) && !selected.out.has(n));
  const right = shown.filter(n=>selected.out.has(n));
  const pages = Math.max(1,Math.ceil(Math.max(left.length,right.length)/PER_SIDE));
  page = Math.min(page,pages-1);
  const slice = a=>a.slice(page*PER_SIDE,(page+1)*PER_SIDE);
  const cols = [slice(left),[selected],slice(right)].filter(c=>c.length);
  const rows = Math.max(...cols.map(c=>c.length));
  cols.forEach((col,i)=>col.forEach((n,j)=>{
    n.x=i*DX;
    n.y=(j+(rows-col.length)/2)*DY;
  }));
  visible=cols.flat();
  bounds={w:(cols.length-1)*DX+W,h:(rows-1)*DY+H};
  const count=left.length+right.length;
  $("range").textContent=count ? "Direct neighbors · "+count+" total · Page "+(page+1)+" of "+pages :
    "No matching neighbors · Select another file in List";
  $("previous").disabled=page===0;
  $("next").disabled=page+1===pages;
}
function prepareGraph() {
  visible = shown.slice(0, MAX);
  if (selected && !visible.includes(selected)) visible[MAX-1]=selected;
  const subset = new Set(visible);
  let links=0;
  for (const f of visible) for (const n of f.out.keys()) if (subset.has(n)) links++;
  const dense=shown.length>16 || links>Math.max(10,visible.length*2);
  if (!dense) overview=false;
  focused=dense && !overview;
  $("density").hidden=!dense;
  $("densityMode").textContent=focused?"Show overview":"Focus neighbors";
  $("previous").hidden=$("next").hidden=!focused;
  if (focused) neighborhood();
  else {
    $("range").textContent="Overview · "+links+" visible links";
    layout();
  }
  $("count").textContent=visible.length<shown.length ?
    "Showing "+visible.length+" of "+shown.length+" · Use List for all" : shown.length+" of "+all.length+" modules";
}
function layout() {
  // Use one coordinate system for both endpoints, even when a module disappears.
  const stable = delta && union.all.length<=MAX && !query() && currentLayer==="All";
  const remaining = new Set(stable ? union.all : visible);
  let width=0, top=0;
  while (remaining.size) {
    const [seed] = remaining, component = [seed];
    remaining.delete(seed);
    for (const f of component) {
      for (const n of [...f.out.keys(),...f.incoming.keys()]) if (remaining.delete(n)) component.push(n);
    }
    const columns = [], pending = new Set(component);
    while (pending.size) {
      let col = [...pending].filter(f=> ![...f.incoming.keys()].some(n=>pending.has(n)));
      if (!col.length) col = [[...pending][0]];
      for (const f of col) pending.delete(f);
      columns.push(col.sort((a,b)=>a.path.localeCompare(b.path)));
    }
    const rows = Math.max(...columns.map(c=>c.length));
    columns.forEach((col,c)=>col.forEach((f,r)=>{
      f.x = c * DX;
      f.y = top + (r + (rows-col.length)/2)*DY;
    }));
    width = Math.max(width,(columns.length-1)*DX+W);
    top += rows*DY + 22;
  }
  if (stable) for (const f of visible) {
    const anchor = union.files.get(f.path);
    f.x=anchor.x;
    f.y=anchor.y;
  }
  bounds = {w:width,h:top-22-DY+H};
}
function linkChange(a,b) {
  return directed(linkChanges.get(JSON.stringify([a.path,b.path])));
}
function drawLinks() {
  const layer = $("links"), seen = new Set(visible);
  layer.replaceChildren();
  const defs = svg("defs",{});
  for (const [id, color] of [["hot","#7260d5"],["base","#8594af"],...Object.entries(colors)]) {
    const m = svg("marker",{id,markerWidth:7,markerHeight:7,refX:6,refY:3.5,orient:"auto"});
    m.append(svg("path",{d:"M0 0L7 3.5L0 7Z",fill:color}));
    defs.append(m);
  }
  layer.append(defs);
  for (const a of visible) for (const [b,edges] of a.out) {
    const hot = a === selected || b === selected;
    if (!seen.has(b) || (focused && !hot)) continue;
    const dir = a.x < b.x ? 1 : -1;
    const offset=focused && b.out.has(a) ? -dir*13 : 0;
    const y1 = a.y+H/2+offset, y2 = b.y+H/2+offset;
    const x1 = a.x+(dir>0?W:0), x2 = b.x+(dir>0?-6:W+6);
    const bend = dir*Math.max(40,Math.abs(x2-x1)*.53);
    let d = "M"+x1+" "+y1+" C"+(x1+bend)+" "+y1+" "+(x2-bend)+" "+y2+" "+x2+" "+y2;
    if (!focused && (dir<0 || b.x-a.x>DX)) {
      const off = Math.max(a.y,b.y)+H+18;
      d = "M"+(a.x+W/2)+" "+(a.y+H)+" V"+off+" H"+(b.x+W/2)+" V"+(b.y+H+6);
    }
    const kind = comparing && linkChange(a,b);
    const style = kind || (hot?"hot":"base");
    const path = svg("path",{d,fill:"none",stroke:colors[kind] || (hot?"#7260d5":"#8594af"),
      "stroke-width":hot||kind?2:1.6, "stroke-linejoin":"round","marker-end":"url(#"+style+")"});
    if (kind==="removed") path.setAttribute("stroke-dasharray","5 4");
    const t = svg("title",{});
    t.textContent = a.path + " → " + b.path + " · " + edges.map(e=>e.kind).join(", ");
    path.append(t);
    layer.append(path);
    if (kind) {
      path.dataset.change=kind;
      const pt=path.getPointAtLength(path.getTotalLength()/2);
      const mark=svg("g",{transform:"translate("+pt.x+" "+pt.y+")"});
      const text=svg("text",{"text-anchor":"middle",y:5,fill:colors[kind],"font-size":16,"font-weight":700});
      text.textContent=labels[kind][0];
      mark.append(svg("circle",{r:10,fill:"white",stroke:colors[kind]}),text);
      layer.append(mark);
    }
  }
}
const canvas = $("canvas");
function transform() {
  $("world").style.transform = "translate("+x+"px,"+y+"px) scale("+scale+")";
  $("scale").textContent = Math.round(scale*100)+"%";
}
function fit() {
  if (listMode || !visible.length) return;
  scale = Math.min(1.15,(canvas.clientWidth-48)/bounds.w,(canvas.clientHeight-102)/bounds.h);
  scale = Math.max(.03, scale);
  x = (canvas.clientWidth-bounds.w*scale)/2;
  y = (canvas.clientHeight-50-bounds.h*scale)/2;
  transform();
}
function zoom(k, cx=canvas.clientWidth/2, cy=canvas.clientHeight/2) {
  if (!visible.length || listMode) return;
  const next = Math.max(.03, Math.min(3,scale*k));
  x = cx-(cx-x)*next/scale;
  y = cy-(cy-y)*next/scale;
  scale = next;
  transform();
}
function showGraph() {
  $("nodes").replaceChildren();
  prepareGraph();
  for (const f of visible) {
    const b=moduleButton(f,"node");
    b.style.left=f.x+"px";
    b.style.top=f.y+"px";
    b.onfocus=()=>{
      if (!b.matches(":focus-visible")) return;
      if (scale<.75 || x+f.x*scale<0 || x+(f.x+W)*scale>canvas.clientWidth ||
          y+f.y*scale<0 || y+(f.y+H)*scale>canvas.clientHeight-58) {
        scale=Math.max(.9,scale);
        x=canvas.clientWidth/2-(f.x+W/2)*scale;
        y=canvas.clientHeight/2-(f.y+H/2)*scale;
        transform();
      }
    };
    $("nodes").append(b);
  }
  drawLinks();
  fit();
}
function query(){ return $("search").value.trim().toLowerCase(); }
const chips = new Map();
function buildChips() {
  chips.clear();
  $("filters").replaceChildren();
  for (const layer of ["All", "Backend", "Frontend", "Data", "Worker", "Other"]) {
    const total = layer==="All"?all.length:all.filter(f=>f.layer===layer).length;
    if (layer!=="All" && !total) continue;
    const b = el("button", layer==="All"?"All layers":layer,"chip "+layer.toLowerCase());
    b.title = "Estimated from folder names";
    b.append(el("span", total));
    b.onclick=()=>{currentLayer=layer;refresh();};
    $("filters").append(b);
    chips.set(layer,b);
  }
}
function resetFilters(){ $("search").value="";currentLayer="All"; }
function matchingSide(f, preferred) {
  if (!comparing || !f) return active;
  // A shared path may contain the requested symbol in only one snapshot.
  const matches = m => m.files.get(f.path)?.index.includes(query());
  return matches(preferred) ? preferred : order.find(matches) || preferred;
}
function refresh(evidenceSide = proofSide || active) {
  page = 0;
  const q = query();
  shown = all.filter(f=>(currentLayer==="All" || f.layer===currentLayer) && f.index.includes(q));
  if (!shown.includes(selected)) selected = shown.reduce((a,b)=>!a||degree(b)>degree(a)?b:a,null);
  for (const [key,b] of chips) b.setAttribute("aria-pressed",key===currentLayer);
  $("listMode").setAttribute("aria-pressed",listMode);
  $("mapMode").setAttribute("aria-pressed",!listMode);
  $("list").hidden=!listMode;
  canvas.hidden=listMode;
  $("zoom").hidden=listMode || !shown.length;
  $("empty").hidden=!!shown.length;
  $("clear").hidden=!all.length;
  $("message").textContent=all.length?"No matching modules":"No modules in this snapshot";
  $("hint").hidden=listMode;
  $("list").replaceChildren();
  if (listMode) {
    $("density").hidden=true;
    $("nodes").replaceChildren();
    $("links").replaceChildren();
    $("count").textContent=shown.length+" of "+all.length+" modules";
    const rows=document.createDocumentFragment();
    for (const f of shown) {
      const b=moduleButton(f,"row");
      b.append(el("em",f.layer));
      rows.append(b);
    }
    $("list").append(rows);
  } else showGraph();
  inspect(selected, matchingSide(selected,evidenceSide));
}
$("previous").onclick=()=>{page--;showGraph();};
$("next").onclick=()=>{page++;showGraph();};
$("densityMode").onclick=()=>{overview=!overview;page=0;showGraph();};
$("listMode").onclick=()=>{listMode=true;refresh();};
$("mapMode").onclick=()=>{listMode=false;refresh();};
$("search").oninput=()=>refresh();
$("clear").onclick=()=>{resetFilters();refresh();$("search").focus();};
$("help").onclick=()=>$("helpTitle").closest("dialog").showModal();
$("close").onclick=()=>$("helpTitle").closest("dialog").close();
$("plus").onclick=()=>zoom(1.2);
$("minus").onclick=()=>zoom(1/1.2);
$("fit").onclick=fit;
new ResizeObserver(fit).observe(canvas);
canvas.addEventListener("wheel",e=>{
  if (e.ctrlKey || e.metaKey) return;
  e.preventDefault();
  const rect=canvas.getBoundingClientRect();
  zoom(e.deltaY<0?1.12:1/1.12,e.clientX-rect.left,e.clientY-rect.top);
},{passive:false});
let pan;
canvas.onpointerdown=e=>{
  if (e.button || !visible.length || e.target.closest("button")) return;
  canvas.setPointerCapture(e.pointerId);
  pan=[e.clientX-x,e.clientY-y];
};
canvas.onpointermove=e=>{
  if (pan && canvas.hasPointerCapture(e.pointerId)) {x=e.clientX-pan[0];y=e.clientY-pan[1];transform();}
};
canvas.onlostpointercapture=()=>{pan=null;};
document.addEventListener("keydown",e=>{
  if (e.ctrlKey || e.altKey || e.metaKey || document.querySelector("dialog[open]")) return;
  if (e.key==="Escape") {resetFilters();refresh();$("search").focus();return;}
  if (e.target===$("search")) {
    if(e.key==="Enter") focusSelection();
    return;
  }
  const key=e.key.toLowerCase();
  if (key==="/") {e.preventDefault();$("search").focus();}
  else if (key==="l") {listMode=!listMode;refresh();focusSelection();}
  else if (key==="e") document.querySelector("aside").focus();
  else if (key==="+" || key==="=") zoom(1.2);
  else if (key==="-") zoom(1/1.2);
  else if (key==="0") fit();
  else if (!listMode && visible.length && canvas.contains(e.target) && key.startsWith("arrow")) {
    e.preventDefault();
    x+=(key==="arrowleft"?45:key==="arrowright"?-45:0);
    y+=(key==="arrowup"?45:key==="arrowdown"?-45:0);
    transform();
  }
});
switchVersion(comparing ? order[1] : order[0], comparing);
