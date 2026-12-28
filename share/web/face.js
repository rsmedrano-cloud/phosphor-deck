// The deck's face in a browser (lib/webface.py, #145). It draws
// /face/api/state, follows /face/api/events, and shows a pane's text from
// /face/api/pane/ID. With a login that may type (/face/api/me), what you
// type goes to that pane only (/face/api/pane/ID/keys, #147): no other
// screen moves. The pane takes each key as you press it: a click on a
// computer (#151), a tap on a phone, whose keyboard comes up (#166).
"use strict";
(function () {
  const $ = (id) => document.getElementById(id);
  let state = null, events = null, pane = null, paneId = null, paneTab = null, canType = false, refocus = false;
  let pick = null, pickTab = null;     // the pane a tab shows: its zellij id, or its place when zellij has none

  function el(tag, cls, text) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  function dot(st) { const d = el("span", "dot " + (st || "idle")); d.setAttribute("aria-hidden", "true"); return d; }
  function clear(e) { while (e.firstChild) e.removeChild(e.firstChild); return e; }

  // ── the look: the deck's theme, the CRT layer ────────────────
  // The tab's icon in the deck's colors, like the mark in the head.
  function paintIcon(ph, bg) {
    const svg = document.querySelector(".head .mark");
    const link = document.querySelector('link[rel~="icon"]');
    if (!svg || !link || !ph) return;
    const inner = svg.innerHTML.replace(/currentColor/g, ph);
    link.href = "data:image/svg+xml," + encodeURIComponent(
      '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96" fill="none"><rect width="96" height="96" rx="18" fill="' +
      (bg || "#000") + '"/>' + inner + "</svg>");
  }
  function applyLook(look) {
    const r = document.documentElement.style;
    for (const [k, v] of Object.entries(look.palette || {})) r.setProperty("--" + k, v);
    document.body.classList.toggle("paper", look.theme === "paper");
    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta && look.palette) meta.content = look.palette.bg;
    if (look.palette) paintIcon(look.palette.ph, look.palette.bg);
    const own = localStorage.getItem("phosphor-crt");
    const crt = own === null ? look.crt : own === "on";
    document.body.classList.toggle("flat", !crt || look.theme === "paper");
    $("crt-switch").setAttribute("aria-pressed", String(!document.body.classList.contains("flat")));
  }
  $("crt-switch").addEventListener("click", () => {
    const on = document.body.classList.contains("flat");
    localStorage.setItem("phosphor-crt", on ? "on" : "off");
    if (state) applyLook(state.look);
  });
  $("send").addEventListener("click", () => sendTab());
  $("ask-btn").addEventListener("click", () => askBox());
  $("mic").addEventListener("click", () => mic());
  if (!document.fonts || !document.fonts.check("16px PhosphorVT")) {
    document.fonts && document.fonts.ready.then(() => {
      document.body.classList.toggle("nofont", !document.fonts.check("16px PhosphorVT"));
    });
  }

  function tick() {
    const d = new Date(), two = (n) => String(n).padStart(2, "0");
    $("clock").textContent = two(d.getHours()) + ":" + two(d.getMinutes()) + ":" + two(d.getSeconds());
  }
  setInterval(tick, 1000); tick();

  // ── which tab: the address says (#NAME, #NAME/terminal for its real
  // pane), so Back works on a phone ──
  function wanted() {            // a hand-typed #%E0 is no tab, not an exception (#203)
    const h = location.hash.slice(1).split("/")[0];
    try { return decodeURIComponent(h); } catch (e) { return h; }
  }
  function terminal() { return location.hash.slice(1).split("/")[1] === "terminal"; }
  function paneKey(p, i) { return p.id != null ? "z" + p.id : "i" + i; }
  function chosen(t) {          // the pane a tab shows: the one picked, else the first that shows anything
    const panes = t.panes || [], ok = (p) => p.id != null || !!p.draws;
    let i = pickTab === t.name ? panes.findIndex((p, j) => paneKey(p, j) === pick && ok(p)) : -1;
    if (i < 0) i = panes.findIndex(ok);
    return i < 0 ? null : panes[i];
  }
  function drawn(t) {           // the web draws it: a door down to its pane
    if (t.kind === "deck" || t.kind === "notes") return true;
    const p = chosen(t);
    return !!(p && p.draws);
  }
  function narrow() { return window.matchMedia("(max-width: 759px)").matches; }
  // LAB, the lab's front page (#182), is the face's own page, not a tab of
  // the profile: its address can't be a tab's name.
  const LAB = "~lab";
  function labOn() { return !!(state && (state.look || {}).lab && state.lab); }
  const labTab = {name: LAB, kind: "lab", panes: [], views: [], what: ""};
  const SETUP = "~setup";
  const setupTab = {name: SETUP, kind: "setup", panes: [], views: [], what: ""};
  function current() {
    if (!state) return null;
    const w = wanted();
    if (w === LAB && labOn()) return labTab;
    if (w === SETUP) return setupTab;
    const t = state.tabs.find((t) => t.name === w);
    if (t) return t;
    if (narrow()) return null;
    return state.tabs.find((t) => t.name === (state.look || {}).land) || (labOn() ? labTab : state.tabs[0] || null);
  }

  // ── the rail ─────────────────────────────────────────────────
  // Each readout and alert is a door to the tab that shows what it counts
  // (#154): the deck's cards, scrolled to that card. Nowhere to go, it stays text.
  let land = null;                                // the card to bring into view once its tab is drawn
  function doorTo(key) {
    const tabs = state.tabs || [];
    const t = key === "mentions"
      ? tabs.find((t) => (t.panes || []).some((p) => p.prog === "mentions" || p.prog === "matterhorn"))
      : tabs.find((t) => (t.views || []).some((w) => w.view === key || (w.cards || []).includes(key)))
        || tabs.find((t) => (t.views || []).some((w) => w.view === "panel"));
    return t ? {tab: t.name, card: key === "mentions" ? null : key} : null;
  }
  function door(node, key, says) {
    const d = doorTo(key);
    if (!d) return node;
    const a = el("a", node.className + " door");
    a.href = "#" + encodeURIComponent(d.tab);
    a.title = says;
    a.append(...node.childNodes);
    a.addEventListener("click", () => {
      land = d.card;
      if (wanted() === d.tab && !terminal()) render(true);    // the same address: no hashchange comes
    });
    return a;
  }
  function landed() {                             // after a draw: the card a door asked for, in view
    const s = land && $("card-" + land);
    land = null;
    if (!s) return;
    s.scrollIntoView({block: "start"});
    s.focus({preventScroll: true});
    s.classList.add("landed");
    setTimeout(() => s.classList.remove("landed"), 1600);
  }
  function readouts() {
    const c = state.cards || {}, out = [];
    const f = state.fleet || {};
    if (f.total) out.push(["fleet", "FLEET", f.ok + "/" + f.total, f.ok < f.total ? "warn" : "ok"]);
    for (const [k, label] of [["ci", "CI"], ["services", "SVC"], ["usage", "USAGE"], ["screens", "SCREENS"], ["web", "WEB"]]) {
      if (c[k] && c[k].short != null) out.push([k, label, c[k].short, c[k].why ? "warn" : "ok"]);
    }
    const box = clear($("readouts"));
    for (const [key, k, v, st] of out) {
      const s = el("span");
      s.append(el("span", "mute", k + " "), el("span", st === "warn" ? "warn" : "", v));
      box.append(door(s, key, k + ": open its card"));
    }
  }
  function labSum() {           // LAB's line in the rail: what wants you first
    const ag = state.lab.agents || [], sv = state.lab.services || [];
    const wait = ag.filter((a) => a.st === "waiting").length, down = sv.filter((s) => s.st === "bad").length;
    const what = [sv.length && sv.length + " service" + (sv.length === 1 ? "" : "s"),
                  ag.length && ag.length + " agent" + (ag.length === 1 ? "" : "s")].filter(Boolean).join(" · ");
    const last = wait ? wait + " waiting on you" : down ? down + " not answering"
      : sv.length ? "every service answers" : "services, the fleet, agents";
    return {what: what || "front page", last: last, light: down ? "bad" : wait ? "warn" : sv.length ? "ok" : "idle"};
  }
  function rail(cur) {
    const box = clear($("tabs"));
    if (labOn()) {
      const ls = labSum(), a = el("a", "tab lab");
      a.href = "#" + LAB;
      if (cur && cur.kind === "lab") a.setAttribute("aria-current", "page");
      const top = el("span", "top");
      top.append(el("span", "key", "~"), el("span", "name", "LAB"), el("span", "what", ls.what), dot(ls.light));
      const more = el("span", "more", "›"); more.setAttribute("aria-hidden", "true"); top.append(more);
      a.append(top, el("span", "last", ls.last));
      box.append(a);
    }
    state.tabs.forEach((t, i) => {
      const a = el("a", "tab");
      a.href = "#" + encodeURIComponent(t.name);
      if (cur && t.name === cur.name) a.setAttribute("aria-current", "page");
      const top = el("span", "top");
      top.append(el("span", "key", String(i + 1)), el("span", "name", t.name));
      if (t.web) { const w = el("span", "webonly", "WEB"); w.title = "only the web has this tab: the terminal deck doesn't"; top.append(w); }
      top.append(el("span", "what", t.what), dot(t.light));
      const more = el("span", "more", "›"); more.setAttribute("aria-hidden", "true"); top.append(more);
      a.append(top, el("span", "last", t.last || " "));
      box.append(a);
    });
    {                                  // SETUP (#189): the deck's own plumbing, after its tabs
      const a = el("a", "tab setup");
      a.href = "#" + SETUP;
      if (cur && cur.kind === "setup") a.setAttribute("aria-current", "page");
      const top = el("span", "top");
      top.append(el("span", "key", "~"), el("span", "name", "SETUP"), el("span", "what", "tunnels · clipboard · doctor · profile"));
      const more = el("span", "more", "›"); more.setAttribute("aria-hidden", "true"); top.append(more);
      a.append(top);
      box.append(a);
    }
    if (canType) {                     // + : a tab only the web has, from the + menu's entries (#181)
      const add = el("button", "tab add");
      add.type = "button"; add.title = "add a tab: only the web gets it";
      const top = el("span", "top");
      top.append(el("span", "key", "+"), el("span", "name", "ADD A TAB"), el("span", "what", "web only"));
      add.append(top);
      add.addEventListener("click", addTab);
      box.append(add);
    }
    const al = state.alerts || [];
    $("alerts-head").hidden = !al.length;
    $("alerts-head").textContent = "WANTS A LOOK · " + al.length;
    const ab = clear($("alerts"));
    for (const a of al) {
      const r = el("div", "alert");
      r.append(el("span", a.st, a.st === "bad" ? "✗" : "!"), el("span", "", a.who), el("span", "what", a.what));
      const key = a.who === "mentions" ? "mentions" : (state.cards || {})[a.who] ? a.who : "fleet";
      ab.append(door(r, key, a.who + ": open where it shows"));
    }
    $("link").textContent = state.up ? "" : "the engine is down: live terminals come back with it, on their own within a minute";
  }

  // ── a tab drawn natively: each pane the web can draw, in the
  // profile's order (#153): a row of cards, the fleet, the DECK's panel,
  // the latest events. What it can't draw is behind RAW PANE ›. ──
  function deckView(v, t) {
    const c = state.cards || {}, ids = new Set();
    const mark = (s, k) => { if (!ids.has(k)) { ids.add(k); s.id = "card-" + k; s.tabIndex = -1; } };
    for (const w of t.views || []) {
      if (w.view === "fleet") v.append(fleetView(c.fleet, mark));
      else if (w.view === "panel") v.append(panelView(state.panel || []));
      else if (w.view === "events") v.append(eventsView(state.events || []));
      else if (w.view === "cards") {
        const lists = el("div", "lists");
        for (const k of w.cards) {
          if (k === "fleet") { v.append(fleetView(c.fleet, mark)); continue; }
          lists.append(cardView(k, c[k], mark));
        }
        if (lists.children.length) v.append(lists);
      }
    }
    if (!v.children.length) v.append(el("p", "empty", "reading the deck's cards…"));
  }
  // The fleet's summary: the poller's absence when nobody wrote a reading
  // for a while (fleet --json's line, #178), else how many hosts and how
  // many want a look; "reading" only before the card's first answer.
  function fleetSum(card, well) {
    const rows = (card || {}).rows || [], bad = rows.filter((r) => r.st !== "ok").length;
    if (card && card.line) return [card.line, true];
    if (rows.length) return [rows.length + " hosts" + (bad ? " · " + bad + " want a look" : well), bad > 0];
    return [card && card.read ? "no hosts in the profile" : "reading the fleet…", false];
  }
  function fleetView(card, mark) {
    const rows = (card || {}).rows || [], [sum, warn] = fleetSum(card, "");
    const s = section("FLEET", sum, "fleet");
    mark(s, "fleet");
    if (warn) s.querySelector(".sum").classList.replace("mute", "warn");
    const grid = el("div", "hosts");
    const lim = [60, 90], dl = [80, 90];
    for (const r of rows) {
      const h = el("article", "hostcard " + r.st);
      const top = el("div", "who");
      top.append(dot(r.st), el("span", "name", r.name),
                 el("span", "mute small", [r.load && "load " + r.load, r.up && "up " + r.up].filter(Boolean).join(" · ")));
      if (canType) {                   // its hands (#184): what FLEET's u, b, f, a, c do, and ssh
        const act = el("button", "quiet hostact", "ACT ›");
        act.type = "button"; act.title = r.name + ": upgrade, reboot, units, containers, ssh, its runbooks";
        act.addEventListener("click", () => hostMenu(r));
        top.append(act);
      }
      h.append(top);
      if (r.st !== "ok" && r.pct == null) { h.append(el("p", "why small", r.note || "down"), sparks(r.name, "all")); grid.append(h); continue; }
      h.append(meter("cpu", r.pct, lim, ""), meter("mem", r.mem, lim, ""));     // "": a size's column, the disks' bars line up
      for (const d of r.disks || []) h.append(meter(d.mount, d.pct, dl, d.size, "disk"));
      for (const line of [r.ctr, r.gpu && "gpu " + r.gpu]) if (line) h.append(el("p", "mute small", line));
      if ((r.flags || []).length) h.append(el("p", "flags small", r.flags.join(" · ")));
      h.append(sparks(r.name, "all"));
      grid.append(h);
    }
    s.append(grid);
    wantHist();
    return s;
  }

  // ── the fleet's day (#185): history.json's last 24 hours (the deck's FLEET
  // records a peak every 5 minutes) as sparklines under each host, asked
  // at most once a minute while a FLEET view is on screen ──
  const hist = {data: null, at: 0, busy: false};
  function wantHist() {
    if (hist.busy || Date.now() - hist.at < 60000) return;
    hist.busy = true;
    fetch("/face/api/history?w=96", {credentials: "same-origin", cache: "no-store"})
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => { if (d && d.hosts) { hist.data = d; document.querySelectorAll(".sparks").forEach(fillSparks); } })
      .catch(() => { /* the face is restarting: the next look asks again */ })
      .finally(() => { hist.busy = false; hist.at = Date.now(); });
  }
  function sparks(name, mode) {         // "all": a line per series (a card); "one": CPU only (a tile)
    const box = el("div", "sparks " + mode);
    box.dataset.host = name;
    fillSparks(box);
    return box;
  }
  const SPARK_WHO = {cpu: "cpu", ram: "mem", temp: "temp", disk: "disk", lat: "lat"};
  function sparkTone(s) {
    const l = s.lines;
    return !l || s.peak == null ? "ok" : s.peak >= l[1] ? "bad" : s.peak >= l[0] ? "warn" : "ok";
  }
  function fillSparks(box) {
    const h = hist.data && (hist.data.hosts || {})[box.dataset.host], tile = box.classList.contains("one");
    clear(box);
    const series = h ? (h.series || []).filter((x) => !tile || x.key === "cpu") : [];
    box.hidden = !series.length;
    if (!series.length) return;
    if (!tile) box.append(el("div", "spk-head mute small", "last 24h · peak, when" + (h.down ? " · down about " + h.down + " min" : "")));
    for (const x of series) {
      const row = el("div", "spk " + sparkTone(x));
      const peak = x.peak + x.unit + " at " + x.at;
      row.append(el("span", "who", tile ? "24h" : SPARK_WHO[x.key] || x.key), sparkSvg(x, h.marks || ""));
      if (!tile) row.append(el("span", "note", x.peak + x.unit + " " + x.at));
      row.title = (SPARK_WHO[x.key] || x.key) + " over the last 24 hours: peak " + peak + ", now " + x.now + x.unit;
      row.setAttribute("aria-label", row.title + (h.down ? ", down about " + h.down + " minutes" : ""));
      box.append(row);
    }
  }
  function sparkSvg(x, marks) {         // a line per run of readings; a down column is a red tick on the floor
    const NS = "http://www.w3.org/2000/svg", vals = x.vals || [], n = Math.max(1, vals.length), H = 16;
    const seen = vals.filter((v) => v != null);
    const top = x.unit === "%" ? 100 : Math.max(x.unit === "°C" ? 90 : 1, ...seen);
    const svg = document.createElementNS(NS, "svg");
    svg.setAttribute("viewBox", "0 0 " + n + " " + H);
    svg.setAttribute("preserveAspectRatio", "none");
    svg.setAttribute("aria-hidden", "true");
    const runs = [];
    let run = null;
    vals.forEach((v, i) => {
      if (v == null) { run = null; return; }
      if (!run) runs.push(run = []);
      run.push((i + 0.5) + " " + (H - 1 - Math.min(v, top) / top * (H - 2)).toFixed(1));
    });
    const d = runs.map((r) => "M" + r.join("L") + (r.length === 1 ? "h0.9" : "")).join("");
    if (d) { const p = document.createElementNS(NS, "path"); p.setAttribute("d", d); svg.append(p); }
    for (let i = 0; i < marks.length; i++) {
      if (marks[i] !== "x") continue;
      const t = document.createElementNS(NS, "rect");
      t.setAttribute("x", i); t.setAttribute("y", H - 5); t.setAttribute("width", 1); t.setAttribute("height", 5);
      t.setAttribute("class", "down");
      svg.append(t);
    }
    return svg;
  }
  function cardView(k, card, mark) {
    const title = k.toUpperCase();
    if (!card || (card.short == null && !card.rows.length && !card.line)) {    // an action, or not read yet
      const s = section(title, "", "card small-card");
      s.append(el("p", "mute small", "phosphor " + k));
      mark(s, k);
      return s;
    }
    const s = section(title, card.short || "", "card");
    mark(s, k);
    if (card.why) s.querySelector(".sum").classList.replace("mute", "warn");
    for (const r of card.rows) {
      if (r.windows && r.windows.length) {            // a plan: each window a bar, when it resets
        const head = el("div", "row " + r.st);
        head.append(dot(r.st), el("span", "name", r.name));
        s.append(head);
        for (const w of r.windows) {
          const left = w.resets ? w.resets - Date.now() / 1000 : null;
          s.append(meter(w.label, w.used, [70, 90], left > 0 ? "resets in " + since(left) : null, "window"));
        }
        continue;
      }
      const row = el("div", "row " + r.st);
      row.append(dot(r.st), el("span", "name", r.name), el("span", "note", r.note || ""));
      s.append(row);
    }
    if (!card.rows.length && card.line) s.append(el("p", "mute small", card.line));
    const said = card.why && card.rows.some((r) => r.st !== "ok" && r.note && card.why.includes(r.note));
    if (card.why && !said) s.append(el("p", "why small", card.why));      // a row that says it already
    return s;
  }
  // ── LAB: the lab's front page (#182) ─────────────────────────
  // Services (each check's tile opens its UI), the assistants in the tabs
  // (a click goes in) and the fleet, compact: one screen, little scrolling.
  function labView(v) {
    const lab = state.lab || {}, sv = lab.services || [], ag = lab.agents || [];
    const down = sv.filter((s) => s.st === "bad").length;
    const s1 = section("SERVICES", sv.length ? (down ? down + " of " + sv.length + " not answering" : sv.length + " · all answer") : "", "lab-services");
    if (down) s1.querySelector(".sum").classList.replace("mute", "warn");
    if (!sv.length) s1.append(el("p", "mute small", "None yet: a [[hosts.checks]] block (a url or a port) under a host, or [services] extra for a systemd unit, and each gets a tile here."));
    const tiles = el("div", "tiles");
    for (const x of sv) {
      const t = el(x.open ? "a" : "div", "tile " + x.st);
      if (x.open) { t.href = x.open; t.target = "_blank"; t.rel = "noopener"; t.title = "open " + x.open; }
      const top = el("div", "who");
      top.append(dot(x.st), el("span", "name", x.name));
      top.append(el("span", x.st === "bad" ? "warn small" : "mute small",
        x.st === "bad" ? (x.why || "no answer") : x.ms != null ? x.ms + " ms" : x.st === "idle" ? (x.why || "not checked yet") : x.kind === "unit" ? "active" : "up"));
      t.append(top, el("span", "where mute small", x.kind === "unit" ? x.unit : x.host + (x.port ? " · :" + x.port : x.open ? " · " + x.open.replace(/^https?:\/\//, "").replace(/\/$/, "") : "")));
      tiles.append(t);
    }
    if (sv.length) s1.append(tiles);
    const fbox = el("div", "found");             // containers no check covers yet (#191)
    s1.append(fbox);
    discover(fbox);
    v.append(s1);

    const wait = ag.filter((a) => a.st === "waiting").length, work = ag.filter((a) => a.st === "working").length;
    const s2 = section("AGENTS", ag.length ? [wait && wait + " waiting on you", work && work + " working", ag.length + " in all"].filter(Boolean).join(" · ") : "", "lab-agents");
    if (wait) s2.querySelector(".sum").classList.replace("mute", "warn");
    if (!ag.length) s2.append(el("p", "mute small", "No assistant in any tab: phosphor workspace new NAME opens one in a folder of its own."));
    const at = el("div", "tiles agents");
    const now = Date.now() / 1000;
    for (const a of ag) {
      const st = {waiting: "warn", working: "ok", idle: "idle", off: "bad"}[a.st] || "idle";
      const t = el("a", "tile agent " + st);
      const wst = (state.tabs || []).some((x) => x.name === a.tab && x.ws);   // a workspace's: its pane, not its screen (#188)
      t.href = "#" + encodeURIComponent(a.tab) + (wst ? "/live" : "");
      t.title = "go into " + a.tab;
      const top = el("div", "who");
      top.append(dot(st), el("span", "name", a.tab), el("span", st === "warn" ? "warn small" : "mute small",
        a.st === "waiting" ? "waiting on you" : a.st === "working" ? "working" : a.st === "off" ? "not running"
          : "idle" + (a.changed ? " " + since(Math.max(60, now - a.changed)) : "")));
      t.append(top, el("span", "where mute small", a.agent + (a.folder ? " · " + a.folder : "") + (a.web ? " · web only" : "")));
      if (a.last && a.st !== "off") t.append(el("span", "last mute small", a.last));
      at.append(t);
    }
    if (ag.length) s2.append(at);
    v.append(s2);

    const fc = (state.cards || {}).fleet, rows = (fc || {}).rows || [], [fsum, fwarn] = fleetSum(fc, " · all well");
    const s3 = section("FLEET", fsum, "lab-fleet");
    if (fwarn) s3.querySelector(".sum").classList.replace("mute", "warn");
    const ft = el("div", "tiles fleet");
    const lim = [60, 90], dl = [80, 90];
    for (const r of rows) {
      const t = el("div", "tile machine " + r.st);
      const top = el("div", "who");
      top.append(dot(r.st), el("span", "name", r.name), el("span", "mute small", r.up ? "up " + r.up : ""));
      t.append(top);
      if (r.st !== "ok" && r.pct == null) { t.append(el("span", "why small", r.note || "down"), sparks(r.name, "one")); ft.append(t); continue; }
      const disk = (r.disks || []).reduce((m, d) => (d.pct != null && (!m || d.pct > m.pct) ? d : m), null);
      t.append(meter("cpu", r.pct, lim, null), meter("mem", r.mem, lim, null));
      if (disk) t.append(meter(disk.mount, disk.pct, dl, null, "disk"));
      if ((r.flags || []).length) t.append(el("span", "flags small", r.flags.join(" · ")));
      t.append(sparks(r.name, "one"));
      ft.append(t);
    }
    if (rows.length) wantHist();
    if (rows.length) s3.append(ft);
    const all = door(el("span", "small", "ALL ›"), "fleet", "the fleet's card: every disk, containers, what wants a look");
    if (all.tagName === "A") s3.querySelector("h3").append(all);
    v.append(s3);
  }

  // LAB's FOUND (#191): a container with a published port no check covers
  // yet, on the brain or the fleet. Asked only while LAB is on screen; ADD
  // writes the check into the profile (a .bak first).
  let disc = null;
  const FOUND = "/face/api/lab/found", FOUND_EVERY = 20000;
  function stopDisc() { if (disc) { disc.dead = true; clearTimeout(disc.timer); disc = null; } }
  function discover(box) {
    stopDisc();
    const me = disc = {dead: false, timer: null};
    if (seen[FOUND]) drawFound(box, seen[FOUND]);
    const go = async () => {
      if (me.dead) return;
      try {
        const r = await fetch(FOUND, {credentials: "same-origin", cache: "no-store"});
        if (r.status === 401) { out(); return; }
        if (r.ok) { seen[FOUND] = await r.json(); seen[FOUND].at = Date.now(); if (!me.dead) drawFound(box, seen[FOUND]); }
      } catch (_) { /* the next look tells */ }
      if (!me.dead) me.timer = setTimeout(go, document.hidden ? 3 * FOUND_EVERY : FOUND_EVERY);
    };
    me.timer = setTimeout(go, seen[FOUND] ? Math.max(0, FOUND_EVERY - (Date.now() - seen[FOUND].at)) : 0);
  }
  function drawFound(box, j) {
    clear(box);
    const fs = j.found || [];
    if (!fs.length && !(j.problems || []).length && j.brain !== false) return;
    box.append(el("span", "label", "FOUND · published ports no check covers yet"));
    const tiles = el("div", "tiles");
    for (const f of fs) {
      const t = el("div", "tile found idle");
      const top = el("div", "who");
      top.append(dot("idle"), el("span", "name", f.name), el("span", "mute small", "not checked"));
      t.append(top, el("span", "where mute small", f.host + " · :" + f.port));
      if (canType) {
        const add = el("button", "", "ADD"); add.type = "button";
        add.title = "a [[hosts.checks]] for it under " + f.host + " in the profile (deck.toml.bak first)";
        add.addEventListener("click", () => addFound(f, t, add));
        t.append(add);
      }
      tiles.append(t);
    }
    if (fs.length) box.append(tiles);
    for (const p of j.problems || []) box.append(el("p", "mute small", p.host + ": " + p.why));
    if (j.brain === false) box.append(el("p", "mute small", "The brain isn't a [[hosts]] entry, so its containers can't get a check: phosphor setup adds it."));
  }
  async function addFound(f, tile, btn) {
    if (!await ask("Add a check for " + f.name + " (:" + f.port + ") under " + f.host + " in the profile? deck.toml.bak keeps the old one.", "ADD")) return;
    btn.disabled = true;
    const {r, m} = await post("/face/api/lab/add", "lab", {host: f.host, port: f.port});
    if (!r) { btn.disabled = false; await ask("the deck isn't answering", "OK"); return; }
    if (!r.ok) { btn.disabled = false; await ask(m.error || "the deck said " + r.status, "OK"); return; }
    const c = m.check || {};
    btn.remove();
    tile.querySelector(".who .small").textContent = "added";
    tile.append(el("span", "mute small", (c.url ? "a url check" : "a port check") + ": the next round says up or down"));
    if (seen[FOUND]) seen[FOUND].found = seen[FOUND].found.filter((x) => !(x.host === f.host && x.port === f.port));
  }

  // ── SETUP (#189): tunnels, the shared clipboard, doctor, the profile ──
  let su = null, clipDraft = "", profDraft = null;
  function stopSetup() { if (su) { su.dead = true; for (const t of su.timers) clearTimeout(t); su = null; } }
  async function jget(url) {        // {r, m}; {r: null} when the deck doesn't answer
    try {
      const r = await fetch(url, {credentials: "same-origin", cache: "no-store"});
      if (r.status === 401) { out(); return {r: null, m: {}}; }
      let m = {}; try { m = await r.json(); } catch (_) { /* not JSON */ }
      return {r, m};
    } catch (_) { return {r: null, m: {}}; }
  }
  function every(me, fn, ms) {      // fn now, then again every ms while SETUP is on screen
    const go = async () => { if (me.dead) return; await fn(); if (!me.dead) me.timers.push(setTimeout(go, document.hidden ? ms * 3 : ms)); };
    go();
  }
  function setupView(v, sub) {
    stopSetup();
    const me = su = {dead: false, timers: []};
    if (sub === "profile") { profileView(v, me); return; }
    const head = el("div", "fbar wshead"), tools = el("div", "ftools");
    const ed = el("a", "btn", "PROFILE ›"); ed.href = "#" + SETUP + "/profile";
    ed.title = canType ? "deck.toml: edit it, check it, save and apply" : "a full login edits the profile";
    tools.append(ed); head.append(el("span", "mute", "what the deck runs on, from here"), tools);
    const grid = el("div", "wspace");
    const tu = section("TUNNELS", "", "wbox"), cl = section("CLIPBOARD", "", "wbox"),
          dr = section("DOCTOR", "", "wbox"), pr = section("PROFILE", "", "wbox");
    grid.append(tu, cl, dr, pr);
    v.append(head, grid);
    tunnelsBox(tu, me); clipBox(cl, me); doctorBox(dr, me, false); profileBox(pr);
  }
  function setSum(box, text, cls) {
    const h = box.querySelector("h3"), s = h.querySelector(".sum") || h.appendChild(el("span", "sum"));
    s.className = "sum " + (cls || "mute"); s.textContent = text;
  }
  function tunnelsBox(box, me) {
    const list = el("div", "wlist"), said = el("p", "small mute");
    box.append(list, said);
    let busy = false;
    const load = async () => {
      if (busy) return;
      const {r, m} = await jget("/face/api/setup/tunnels");
      if (me.dead || !r) return;
      const ts = m.tunnels || [];
      const up = ts.filter((t) => t.state === "up").length, kept = ts.filter((t) => t.state !== "off").length;
      setSum(box, kept ? up + " of " + kept + " up" : "", up < kept ? "warn" : "mute");
      clear(list);
      if (!ts.length) list.append(el("p", "empty", "No LocalForward lines in ~/.ssh/config: nothing to keep up."));
      for (const t of ts) {
        const row = el("div", "surow");
        const line = el("div", "line");
        line.append(dot(t.state === "up" ? "ok" : t.state === "down" ? "bad" : "idle"), el("span", "name", t.host),
                    el("span", t.state === "down" ? "warn" : "mute", t.state === "off" ? "off" : t.state));
        if (canType) {
          const b = el("button", "", t.state === "off" ? "ON" : "OFF"); b.type = "button";
          b.title = t.state === "off" ? "keep its tunnels up: a unit of its own runs ssh -N " + t.host : "stop its tunnels and forget them";
          b.addEventListener("click", async () => {
            const on = t.state === "off";
            if (!await ask(on ? "Keep " + t.host + "'s tunnels up? The forwards listen on the brain's 127.0.0.1 (its other users can reach them), and the brain keeps a key that logs into " + t.host + "."
                              : "Stop " + t.host + "'s tunnels and take it out of the profile?", on ? "ON" : "OFF")) return;
            busy = true; b.disabled = true; said.textContent = (on ? "starting " : "stopping ") + t.host + "…";
            const res = await post("/face/api/setup/tunnel", "setup", {host: t.host, on});
            busy = false;
            said.textContent = res.r ? res.m.said || res.m.error || "" : "the deck isn't answering";
            said.className = "small " + (res.r && res.r.ok ? "mute" : "warn");
            load();
          });
          line.append(b);
        }
        row.append(line);
        for (const f of t.forwards || [])
          row.append(el("div", "fwd small " + (f.listening === false ? "warn" : "mute"),
            (f.listening == null ? "  " : f.listening ? "✓ " : "✗ ") + f.local + " → " + f.target + (f.label ? "  " + f.label : "")));
        list.append(row);
      }
    };
    every(me, load, 10000);
  }
  function clipBox(box, me) {
    const info = el("p", "small mute"), got = el("pre", "clipgot"), tools = el("div", "say-row");
    const copy = el("button", "", "COPY"); copy.type = "button"; copy.title = "onto this device's clipboard";
    tools.append(copy);
    const ta = el("textarea", "say"); ta.rows = 3; ta.value = clipDraft;
    ta.placeholder = "paste or type here: SEND puts it on every linked screen's clipboard · drop a file: it goes into ~/received, its path on the clipboard";
    ta.setAttribute("aria-label", "Text for every screen's clipboard");
    const row = el("div", "say-row");
    const pick = el("input"); pick.type = "file"; pick.hidden = true;
    const file = el("button", "", "+ FILE"); file.type = "button"; file.title = "a file into ~/received on the brain, its path onto the clipboard";
    const send = el("button", "send", "SEND TO EVERY SCREEN"); send.type = "button";
    const said = el("p", "small mute"); said.setAttribute("role", "status");
    row.append(file, pick, send);
    box.append(info, got, tools, ta, row, said);
    got.hidden = copy.hidden = true;
    ta.hidden = row.hidden = !canType;
    ta.addEventListener("input", () => { clipDraft = ta.value; });
    let last = null;
    copy.addEventListener("click", async () => {
      try { await navigator.clipboard.writeText(last || ""); said.textContent = "on this device's clipboard"; }
      catch (_) { said.textContent = "this browser won't write its clipboard here: select the text and copy it"; }
    });
    const tell = (t, ok) => { said.textContent = t; said.className = "small " + (ok ? "mute" : "warn"); };
    send.addEventListener("click", async () => {
      if (!ta.value) return;
      send.disabled = true;
      const {r, m} = await post("/face/api/setup/clip", "setup", {text: ta.value});
      send.disabled = false;
      if (!r || !r.ok) return tell(r ? m.error || "the deck said " + r.status : "the deck isn't answering", false);
      tell("on every linked screen's clipboard", true); ta.value = clipDraft = "";
    });
    async function drop(f) {
      tell("sending " + f.name + "…", true);
      try {
        const r = await fetch("/face/api/setup/drop", {method: "POST", credentials: "same-origin", body: f,
          headers: {"Content-Type": "application/octet-stream", "X-Phosphor-Face": "setup", "X-File-Name": encodeURIComponent(f.name || "")}});
        let m = {}; try { m = await r.json(); } catch (_) { /* not JSON */ }
        if (!r.ok) return tell(f.name + ": " + (m.error || "the deck said " + r.status), false);
        tell(m.path + (m.clip ? " · its path is on every linked screen's clipboard" : " · " + (m.why || "")), true);
      } catch (_) { tell("the deck isn't answering", false); }
    }
    file.addEventListener("click", () => pick.click());
    pick.addEventListener("change", () => { [...pick.files].forEach(drop); pick.value = ""; });
    if (canType) {
      box.addEventListener("dragover", (e) => { if (e.dataTransfer && [...e.dataTransfer.types].includes("Files")) { e.preventDefault(); box.classList.add("over"); } });
      box.addEventListener("dragleave", () => box.classList.remove("over"));
      box.addEventListener("drop", (e) => {
        box.classList.remove("over");
        if (!e.dataTransfer || !e.dataTransfer.files.length) return;
        e.preventDefault(); [...e.dataTransfer.files].forEach(drop);
      });
    }
    every(me, async () => {
      const {r, m} = await jget("/face/api/setup/clip");
      if (me.dead || !r || !r.ok) return;
      info.textContent = !m.on ? "Not shared: [clipboard] sync = true in the profile links every screen's clipboard (clipboard manual)."
        : (m.screens.length ? "linked: " + m.screens.join(", ") : "no screen linked right now") + " · up to " + Math.round(m.max / 1024) + " KB of text";
      send.disabled = !m.on;
      if (m.clip != null && m.clip !== last) {
        last = m.clip;
        got.textContent = m.clip.length > 4000 ? m.clip.slice(0, 4000) + "…" : m.clip;
        got.hidden = copy.hidden = false;
      }
    }, 3000);
  }
  function doctorBox(box, me, again) {
    const wl = el("div", "wlist"), foot = el("div", "say-row");
    const run = el("button", "", "RUN AGAIN"); run.type = "button"; run.title = "phosphor doctor, now";
    foot.append(run);
    for (const c of [...box.children]) if (c.tagName !== "H3") c.remove();
    box.append(wl, foot);
    wl.append(el("p", "empty", "running phosphor doctor… (up to a minute: it reaches every host)"));
    run.disabled = true;
    run.addEventListener("click", () => doctorBox(box, me, true));
    (async () => {
      const {r, m} = await jget("/face/api/setup/doctor" + (again ? "?again=1" : ""));
      if (me.dead) return;
      run.disabled = false;
      clear(wl);
      if (!r || !r.ok) { wl.append(el("p", "warn", "the deck isn't answering")); return; }
      setSum(box, (m.blockers.length ? m.blockers.length + " blocking · " : "") + (m.issues.length ? m.issues.length + " to look at" : m.blockers.length ? "" : "all good"),
             m.blockers.length ? "bad" : m.issues.length ? "warn" : "mute");
      const issue = (it, cls) => {
        const row = el("div", "surow");
        const line = el("div", "line");
        line.append(el("span", cls, cls === "bad" ? "✗" : "!"), el("span", "", it.text));
        if (it.fix && canType) {
          const b = el("button", "", "FIX"); b.type = "button"; b.title = "runs " + it.fix + " here, in a console of its own";
          b.addEventListener("click", async () => {
            const res = await post("/face/api/setup/fix", "setup", {fix: it.fix});
            if (!res.r || !res.r.ok) { await ask(res.r ? res.m.error || "the deck said " + res.r.status : "the deck isn't answering", "OK"); return; }
            openConsole({name: it.fix}, res.m.id);
          });
          line.append(b);
        }
        row.append(line); wl.append(row);
      };
      m.blockers.forEach((b) => issue(b, "bad"));
      m.issues.forEach((i) => issue(i, "warn"));
      for (const sec of m.sections || []) {
        const d = el("details", "dsec");
        const bad = sec.rows.filter((x) => x.st === "bad").length, warn = sec.rows.filter((x) => x.st === "warn").length;
        const smry = el("summary", "", sec.title);
        smry.append(el("span", bad ? "bad small" : warn ? "warn small" : "mute small", bad ? " · " + bad + " ✗" : warn ? " · " + warn + " !" : " · ok"));
        d.append(smry);
        for (const x of sec.rows) {
          const l = el("div", "drow small");
          l.append(el("span", x.st === "ok" ? "" : x.st, x.st === "ok" ? "✓" : x.st === "bad" ? "✗" : x.st === "warn" ? "!" : "·"),
                   el("span", "name", x.label), el("span", "mute", x.value + (x.note ? " · " + x.note : "")));
          d.append(l);
        }
        wl.append(d);
      }
      wl.append(el("p", "mute small", "read " + new Date(m.when * 1000).toLocaleTimeString()));
    })();
  }
  function profileBox(box) {
    box.append(el("p", "", "deck.toml: every tab, host, check and setting the deck runs on."));
    box.append(el("p", "mute small", canType ? "PROFILE › opens it: CHECK says what's wrong and what applying it would change, before SAVE & APPLY writes it (the old one kept as deck.toml.bak)."
                                             : "A full login edits it: this one only watches, and the profile may hold a token."));
    if (canType) { const t = el("div", "ftools"), a = el("a", "btn", "EDIT ›"); a.href = "#" + SETUP + "/profile"; t.append(a); box.append(t); }
  }
  function planLines(p) {
    if (!p) return ["apply couldn't say what changes: the deck may not be running"];
    const out = [];
    if (p.reload.length) out.push("reloads in place: " + p.reload.join(", "));
    if (p.add.length) out.push("opens: " + p.add.join(", "));
    if (p.remove.length) out.push("closes: " + p.remove.join(", "));
    if (p.order.length) out.push("puts the tabs in a new order");
    if (p.units.length) out.push("restarts its units: " + p.units.join(", "));
    if (p.screens.length) out.push("screens that take it when they restart: " + p.screens.join(", "));
    if (p.restart.length) out.push("needs a restart, which only phosphor restart (or DECK's own) does: " + p.restart.join("; "));
    return out.length ? out : ["nothing changes in the running deck"];
  }
  function profileView(v, me) {
    const head = el("div", "fbar wshead"), tools = el("div", "ftools");
    const where = el("span", "mute", "deck.toml");
    const back = el("a", "btn", "‹ SETUP"); back.href = "#" + SETUP;
    const chk = el("button", "", "CHECK"), sv = el("button", "go", "SAVE & APPLY");
    chk.type = sv.type = "button";
    chk.title = "it parses, what's wrong in it, and what applying it would change: nothing written";
    sv.title = "written (the old one kept as deck.toml.bak), then applied: tabs reload; a restart is never done from here";
    tools.append(chk, sv, back); head.append(where, tools);
    const ta = el("textarea", "proftext"); ta.spellcheck = false; ta.setAttribute("aria-label", "The profile, deck.toml");
    ta.wrap = "off";
    const res = el("div", "profres small"); res.setAttribute("aria-live", "polite");
    v.append(head, ta, res);
    if (!canType) { ta.hidden = chk.hidden = sv.hidden = true; res.append(el("p", "mute", "A full login edits the profile: this one only watches, and the profile may hold a token.")); return; }
    ta.disabled = chk.disabled = sv.disabled = true;
    ta.addEventListener("input", () => { if (profDraft) profDraft.text = ta.value; });
    const say = (lines, cls) => { clear(res); for (const l of [].concat(lines)) res.append(el("p", cls || "mute", l)); };
    (async () => {
      const {r, m} = await jget("/face/api/setup/profile");
      if (me.dead) return;
      if (!r || !r.ok) { say(r ? m.error || "the deck said " + r.status : "the deck isn't answering", "warn"); return; }
      where.textContent = m.path;
      if (!profDraft || profDraft.base !== m.text) profDraft = {text: m.text, base: m.text};
      ta.value = profDraft.text;
      ta.disabled = chk.disabled = sv.disabled = false;
      if (profDraft.text !== profDraft.base) say("your changes from before, not saved yet");
    })();
    async function checked() {
      say("checking… (apply's dry run reads the running deck)");
      const {r, m} = await post("/face/api/setup/profile/check", "setup", {text: ta.value});
      if (me.dead) return null;
      if (!r || !r.ok) { say(r ? m.error || "the deck said " + r.status : "the deck isn't answering", "warn"); return null; }
      clear(res);
      if (!m.ok) { res.append(el("p", "bad", "it doesn't parse: " + m.error)); return m; }
      if (m.problems.length) {
        res.append(el("p", "warn", m.problems.length + " to look at:"));
        for (const [w, x] of m.problems) res.append(el("p", "warn", "  " + w + ": " + x));
      } else res.append(el("p", "", "✓ it parses, and nothing in it looks wrong"));
      res.append(el("p", "label", "APPLYING IT"));
      for (const l of planLines(m.plan)) res.append(el("p", "mute", "  " + l));
      return m;
    }
    chk.addEventListener("click", () => checked());
    sv.addEventListener("click", async () => {
      if (ta.value === profDraft.base) { say("nothing changed"); return; }
      const m = await checked();
      if (!m || !m.ok) return;
      if (!await ask("Save the profile and apply it? " + planLines(m.plan).join(" · ") + (m.problems.length ? " · " + m.problems.length + " problems shown below" : "")
                     + " · the old one stays as deck.toml.bak.", "SAVE & APPLY")) return;
      sv.disabled = chk.disabled = true;
      say("saving, then applying…");
      const {r, m: got} = await post("/face/api/setup/profile/save", "setup", {text: ta.value, base: profDraft.base});
      sv.disabled = chk.disabled = false;
      if (me.dead) return;
      if (!r || !r.ok) { say(r ? got.error || "the deck said " + r.status : "the deck isn't answering", "warn"); return; }
      profDraft = {text: ta.value, base: ta.value};
      const a = got.applied || {}, lines = ["✓ saved · the old one is deck.toml.bak"];
      if (!a.ok) lines.push("apply didn't finish: phosphor apply in a terminal says why");
      else {
        if ((a.reloaded || []).length) lines.push("reloaded: " + a.reloaded.join(", "));
        if ((a.opened || []).length) lines.push("opened: " + a.opened.join(", "));
        if ((a.closed || []).length) lines.push("closed: " + a.closed.join(", "));
        const pd = a.pending || {};
        if ((pd.tabs || []).length) lines.push("left as they are (they hold something): " + pd.tabs.join(", ") + " · f in the DECK tab asks again");
        if ((pd.restart || []).length) lines.push("a restart is pending: " + pd.restart.join("; "));
        if (lines.length === 1) lines.push("nothing else to do: the running deck already matches");
      }
      say(lines);
    });
  }

  // ── the DECK's actions, run from here (#148) ─────────────────
  // Each runs on the brain in a session of its own, never in the terminal
  // deck, and shows in a console over the view: its pickers and questions
  // take the keys there. r and u ask their yes/no here first.
  function ask(text, yes) {
    return new Promise((done) => {
      const d = el("dialog", "ask");
      const s = section("CONFIRM", "", "pane");
      s.append(el("p", "", text));
      const row = el("div", "choices");
      const no = el("button", "", "NO"), ok = el("button", "go", yes || "YES");
      no.type = ok.type = "button";
      row.append(no, ok); s.append(row); d.append(s);
      const end = (v) => { d.close(); d.remove(); done(v); };
      no.addEventListener("click", () => end(false));
      ok.addEventListener("click", () => end(true));
      d.addEventListener("cancel", (e) => { e.preventDefault(); end(false); });
      d.addEventListener("keydown", (e) => {
        if (e.key === "y" || e.key === "Y") { e.preventDefault(); end(true); }
        else if (e.key === "n" || e.key === "N") { e.preventDefault(); end(false); }
      });
      document.body.append(d); d.showModal(); no.focus();
    });
  }
  // ── + : a tab only the web has (#181). The page sends only which entry;
  // what it runs is the + menu's own, on the brain. ──
  async function addTab() {
    let list = [];
    try {
      const r = await fetch("/face/api/catalog", {credentials: "same-origin"});
      if (r.status === 401) { out(); return; }
      list = (await r.json()).entries || [];
    } catch (_) { await ask("the deck isn't answering", "OK"); return; }
    const d = el("dialog", "ask picker");
    d.setAttribute("aria-label", "add a tab");
    const s = section("ADD A TAB", "web only", "pane");
    const shut = el("button", "shut quiet", "✕ CLOSE");
    shut.type = "button";
    s.querySelector("h3").append(shut);
    s.append(el("p", "mute small", "the new tab is the web's only: the terminal deck doesn't get it"));
    const ul = el("div", "entries");
    const end = () => { d.close(); d.remove(); };
    const wsb = el("button", "act");              // a tab per idea (#188): its own form
    wsb.type = "button";
    wsb.append(el("span", "name", "◆ WORKSPACE"), el("span", "mute", " a new idea: its folder, its assistants, its notebook; or one with no tab"));
    wsb.addEventListener("click", () => { end(); wsDialog(); });
    ul.append(wsb);
    for (const e of list) {
      const b = el("button", "act");
      b.type = "button";
      b.append(el("span", "name", e.label), el("span", "mute", " " + e.note));
      b.addEventListener("click", async () => {
        let m = {};
        try {
          const r = await fetch("/face/api/tabs", {method: "POST", credentials: "same-origin",
            headers: {"Content-Type": "application/json", "X-Phosphor-Face": "tab"},
            body: JSON.stringify({label: e.label, note: e.note})});
          if (r.status === 401) { end(); out(); return; }
          try { m = await r.json(); } catch (_) { /* not JSON */ }
          if (!r.ok) { end(); await ask(m.error || "the deck said " + r.status, "OK"); return; }
        } catch (_) { end(); await ask("the deck isn't answering", "OK"); return; }
        end();
        location.hash = "#" + encodeURIComponent(m.name);
      });
      ul.append(b);
    }
    if (!list.length) ul.append(el("p", "mute", "nothing to add"));
    s.append(ul); d.append(s);
    shut.addEventListener("click", end);
    d.addEventListener("cancel", (e) => { e.preventDefault(); end(); });
    document.body.append(d); d.showModal();
    (ul.querySelector("button") || shut).focus();
  }

  // ── ASK and MIC (#148): the deck's Alt-q and Alt-m, over the tab on
  // screen. The brain asks and writes down; the page only sends words and sound. ──
  function onScreen() {         // the live pane the view streams: {pane, web, tab}, or null
    const cur = current();
    if (!cur || paneId == null || paneTab !== cur.name) return null;
    const p = (cur.panes || []).find((q) => q.id === paneId);
    if (!p) return null;
    return {pane: p.id, web: p.src ? p.src.split("/")[4] : null, tab: cur.name};
  }
  function stripActs(cur) {
    const at = cur && onScreen();
    $("ask-btn").hidden = !(cur && canType && state.ask);
    $("ask-btn").title = at ? "a question about this pane, for " + state.ask : "a question for " + state.ask;
    $("mic").hidden = !rec && !(at && canType && state.mic);
    $("mic").title = "talk into this pane: the words land at its prompt, without Enter";
  }
  async function post(url, face, body, ctype) {   // {r, m}, or {r: null} when the deck doesn't answer
    try {
      const r = await fetch(url, {method: "POST", credentials: "same-origin",
                                  headers: {"Content-Type": ctype || "application/json", "X-Phosphor-Face": face},
                                  body: ctype ? body : JSON.stringify(body)});
      let m = {}; try { m = await r.json(); } catch (_) { /* not JSON */ }
      return {r, m};
    } catch (_) { return {r: null, m: {}}; }
  }
  function askBox() {
    const at = onScreen(), d = el("dialog", "ask asking");
    const s = section("ASK", at ? at.tab : "", "pane");
    s.append(el("p", "mute small", at ? "about this pane: its last lines and its tab's profile entry go to " + state.ask + "'s provider"
                                       : "a question for " + state.ask + " (its provider): nothing on screen goes along"));
    const q = el("textarea"); q.rows = 3; q.maxLength = 4096; q.spellcheck = true;
    q.setAttribute("aria-label", "Your question");
    const ans = el("pre", "answer"); ans.hidden = true; ans.setAttribute("aria-live", "polite");
    const why = el("p", "warn small");
    const row = el("div", "choices");
    const no = el("button", "", "CLOSE"), go = el("button", "go", "ASK");
    no.type = go.type = "button";
    row.append(no, go); s.append(q, ans, why, row); d.append(s);
    const end = () => { d.close(); d.remove(); };
    no.addEventListener("click", end);
    d.addEventListener("cancel", (e) => { e.preventDefault(); end(); });
    q.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); go.click(); } });
    go.addEventListener("click", async () => {
      const text = q.value.trim();
      if (!text || go.disabled) return;
      go.disabled = true; why.textContent = ""; ans.hidden = false;
      ans.textContent = "asking " + state.ask + (at ? " about " + at.tab : "") + "…";
      row.querySelectorAll(".save").forEach((b) => b.remove());
      const {r, m} = await post("/face/api/ask", "ask", {question: text, pane: at ? at.pane : null, web: at ? at.web : null});
      go.disabled = false;
      if (r && r.status === 401) { end(); out(); return; }
      if (!r || !r.ok) { ans.hidden = true; why.textContent = r ? m.error || "the deck said " + r.status : "the deck isn't answering"; return; }
      ans.textContent = (m.answer || "").trim() || "(" + m.assistant + " said nothing)";
      go.textContent = "ASK AGAIN"; q.select();
      if (!m.request) return;
      why.textContent = "Phosphor can't do this yet: " + m.request;
      const sv = el("button", "save", "SAVE AS REQUEST"); sv.type = "button";
      sv.title = "an idea in the notebook (#phosphor), the question and the answer under it: a maintainer session picks it up";
      sv.addEventListener("click", async () => {
        sv.disabled = true;
        const res = await post("/face/api/ask/request", "ask", {id: m.id});
        if (res.r && res.r.ok) { sv.remove(); why.className = "mute small"; why.textContent = "saved to the notebook (an idea, #phosphor)"; }
        else { sv.disabled = false; why.textContent = res.r ? res.m.error || "the deck said " + res.r.status : "the deck isn't answering"; }
      });
      row.prepend(sv);
    });
    document.body.append(d); d.showModal(); q.focus();
  }
  let rec = null;
  async function mic() {
    if (rec) { rec.stop(); return; }
    const at = onScreen(), b = $("mic");
    if (!at) return;
    let stream;
    try { stream = await navigator.mediaDevices.getUserMedia({audio: true}); }
    catch (e) {
      await ask("The browser didn't give the microphone (" + (e.name || e) + ")"
                + (window.isSecureContext ? "." : ": it needs the face's https:// address."), "OK");
      return;
    }
    const chunks = [], mr = new MediaRecorder(stream), t0 = Date.now(), cap = state.mic || 60;
    rec = mr;
    const clock = () => { const n = Math.floor((Date.now() - t0) / 1000);
                          b.textContent = "● " + Math.floor(n / 60) + ":" + String(n % 60).padStart(2, "0") + " STOP";
                          if (n >= cap && mr.state === "recording") mr.stop(); };
    const timer = setInterval(clock, 250);
    clock(); b.classList.add("rec"); b.setAttribute("aria-pressed", "true");
    mr.ondataavailable = (e) => { if (e.data.size) chunks.push(e.data); };
    mr.onstop = async () => {
      clearInterval(timer); stream.getTracks().forEach((t) => t.stop());
      b.classList.remove("rec"); b.setAttribute("aria-pressed", "false");
      b.textContent = "… WRITING"; b.disabled = true;
      const blob = new Blob(chunks, {type: mr.mimeType || "audio/webm"});
      const {r, m} = await post("/face/api/voice?pane=" + at.pane + (at.web ? "&web=" + encodeURIComponent(at.web) : ""),
                                "voice", blob, (blob.type || "audio/webm").split(";")[0]);
      rec = null; b.disabled = false; b.textContent = "◉ MIC"; stripActs(current());
      if (r && r.status === 401) { out(); return; }
      if (!r || !r.ok) {
        await ask("MIC: " + (r ? m.error || "the deck said " + r.status : "the deck isn't answering")
                  + (m.text ? ". It heard: " + m.text : ""), "OK");
      } else if (!m.text) await ask("MIC: it heard nothing.", "OK");
    };
    mr.start();
  }
  // ── SEND TO TERMINAL: a web-only tab into the terminal deck's tabs
  // (#180). The brain moves its block in the profile and applies. ──
  async function sendTab() {
    const cur = current();
    if (!cur || !cur.web || !canType) return;
    if (!await ask("Send " + cur.name + " to the terminal deck? It moves into the terminal's tabs in the profile "
                   + "(deck.toml.bak first) and leaves the web's own. What runs in it starts again there, "
                   + "in the same folder: a shell's or an assistant's session stays behind.", "SEND")) return;
    let m = {};
    try {
      const r = await fetch("/face/api/tabs/send", {method: "POST", credentials: "same-origin",
        headers: {"Content-Type": "application/json", "X-Phosphor-Face": "tab"},
        body: JSON.stringify({name: cur.name})});
      if (r.status === 401) { out(); return; }
      try { m = await r.json(); } catch (_) { /* not JSON */ }
      if (!r.ok) { await ask(m.error || "the deck said " + r.status, "OK"); return; }
    } catch (_) { await ask("the deck isn't answering", "OK"); return; }
    await ask(cur.name + ": " + (m.said || "sent"), "OK");
  }

  let consoleOpen = null;
  async function runAction(r) {
    if (consoleOpen) { consoleOpen.focus(); return; }
    if (r.confirm && !await ask(r.confirm, r.name.toUpperCase())) return;
    let m = {};
    try {
      const res = await fetch("/face/api/run", {method: "POST", credentials: "same-origin",
        headers: {"Content-Type": "application/json", "X-Phosphor-Face": "run"},
        body: JSON.stringify({key: r.key, confirmed: !!r.confirm})});
      if (res.status === 401) { out(); return; }
      try { m = await res.json(); } catch (_) { /* not JSON */ }
      if (!res.ok) { await ask(m.error || "the deck said " + res.status, "OK"); return; }
    } catch (_) { await ask("the deck isn't answering", "OK"); return; }
    openConsole(r, m.id);
  }
  function openConsole(r, id) {
    const d = el("dialog", "console");
    d.setAttribute("aria-label", r.name);
    const s = section(r.name.toUpperCase(), r.cmd || "", "pane");
    const shut = el("button", "shut quiet", "✕ CLOSE");
    shut.type = "button"; shut.title = "close: an action still running stops";
    s.querySelector("h3").append(shut);
    const term = el("pre", "term"); term.setAttribute("aria-label", "The action, as a terminal shows it");
    term.append(el("div", "mute", "starting " + (r.cmd || r.name) + "…"));
    s.append(term);
    const parts = direct(term, {keys: "/face/api/run/" + id + "/keys"});
    s.append(...parts);
    const tail = el("p", "mute small", "runs on the brain, in a session of its own: the terminal deck doesn't move");
    s.append(tail);
    d.append(s);
    let src = new EventSource("/face/api/run/" + id), ended = false;
    src.onmessage = (e) => {
      let msg; try { msg = JSON.parse(e.data); } catch (_) { return; }
      if (msg.viewport) draw(term, msg.viewport, {});
    };
    src.addEventListener("gone", () => {
      ended = true; src.close(); src = null;
      tail.textContent = "done · Esc or ✕ closes";
      term.classList.remove("takes", "typing");
      parts.forEach((x) => x.classList && x.classList.contains("sink") && x.blur());
      d.focus();
    });
    src.onerror = () => { if (src && src.readyState === 2) tail.textContent = "lost the action: it comes back if it still runs"; };
    const close = () => {
      if (src) src.close();
      if (!ended) fetch("/face/api/run/" + id + "/stop", {method: "POST", credentials: "same-origin",
        headers: {"Content-Type": "application/json", "X-Phosphor-Face": "run"}, body: "{}"}).catch(() => {});
      d.close(); d.remove(); consoleOpen = null;
      state && render(true);
    };
    shut.addEventListener("click", close);
    d.addEventListener("cancel", (e) => {     // Esc belongs to the action while it runs; once it's done, it closes
      e.preventDefault();
      if (ended) close();
    });
    d.tabIndex = -1;
    document.body.append(d); d.showModal();
    consoleOpen = d;
    parts[parts.length - 1].focus({preventScroll: true});
  }
  // ── a fleet host's hands (#184): what the terminal's FLEET does with u,
  // b, f, a and c, and ssh. Whatever may want sudo is `phosphor upkeep` in a
  // console, where it asks its own question; the page only says which. ──
  async function fleetRun(body) {
    if (consoleOpen) { consoleOpen.focus(); return; }
    let m = {};
    try {
      const r = await fetch("/face/api/fleet/run", {method: "POST", credentials: "same-origin",
        headers: {"Content-Type": "application/json", "X-Phosphor-Face": "fleet"}, body: JSON.stringify(body)});
      if (r.status === 401) { out(); return; }
      try { m = await r.json(); } catch (_) { /* not JSON */ }
      if (!r.ok) { await ask(m.error || "the deck said " + r.status, "OK"); return; }
    } catch (_) { await ask("the deck isn't answering", "OK"); return; }
    openConsole({name: m.label || body.what}, m.id);
  }
  function hostActs(r, menu) {          // [label, note, what]: a run's body, or "ctr" for the containers
    const flag = (re) => (r.flags || []).find((f) => re.test(f));
    const failed = flag(/ failed: /), ups = flag(/ updates/), boot = flag(/^reboot pending$/), acts = [];
    if (failed) acts.push(["FAILED UNITS", failed + " · the journal, then a restart", {what: "units"}]);
    acts.push(["UPGRADE", (ups ? ups + " · " : "") + "its package manager, asking as usual", {what: "upgrade"}]);
    acts.push(["REBOOT", (boot ? "it asks for one · " : "") + "you type its name first", {what: "reboot"}]);
    if (r.ctr) acts.push(["CONTAINERS", r.ctr + " · restart, stop, start, logs", "ctr"]);
    if (!menu.brain) acts.push(["SSH", "a terminal on " + r.name, {what: "ssh"}]);
    for (const a of menu.actions || []) acts.push([a.name, a.run, {what: "run", action: a.name}]);
    return acts;
  }
  async function hostMenu(r) {
    let menu;
    try {
      const res = await fetch("/face/api/fleet/menu?host=" + encodeURIComponent(r.name), {credentials: "same-origin"});
      if (res.status === 401) { out(); return; }
      if (!res.ok) { await ask(r.name + " isn't a machine the fleet watches", "OK"); return; }
      menu = await res.json();
    } catch (_) { await ask("the deck isn't answering", "OK"); return; }
    const d = el("dialog", "ask picker");
    d.setAttribute("aria-label", r.name + ": its actions");
    const s = section(r.name.toUpperCase(), menu.brain ? "the brain" : "over ssh", "pane");
    const shut = el("button", "shut quiet", "✕ CLOSE");
    shut.type = "button";
    s.querySelector("h3").append(shut);
    s.append(el("p", "mute small", "each opens a console: it says what it runs on " + r.name + " and waits for you"));
    const ul = el("div", "entries");
    const end = () => { d.close(); d.remove(); };
    for (const [label, note, what] of hostActs(r, menu)) {
      const b = el("button", "act");
      b.type = "button";
      b.append(el("span", "name", label), el("span", "mute", " " + note));
      b.addEventListener("click", () => { end(); if (what === "ctr") ctrDialog(r.name); else fleetRun(Object.assign({host: r.name}, what)); });
      ul.append(b);
    }
    s.append(ul); d.append(s);
    shut.addEventListener("click", end);
    d.addEventListener("cancel", (e) => { e.preventDefault(); end(); });
    document.body.append(d); d.showModal();
    (ul.querySelector("button") || shut).focus();
  }
  function ctrDialog(host) {            // a host's containers over the page, their buttons on each row
    const d = el("dialog", "console ctrbox");
    d.setAttribute("aria-label", host + ": its containers");
    const me = {box: el("div", "sys"), timer: null, dead: false};
    const end = () => { me.dead = true; clearTimeout(me.timer); d.close(); d.remove(); };
    const shut = el("button", "shut quiet", "✕ CLOSE");
    shut.type = "button";
    shut.addEventListener("click", end);
    me.box.append(el("p", "empty", "reading the containers…"));
    d.append(me.box);
    d.addEventListener("cancel", (e) => { e.preventDefault(); end(); });
    const url = "/face/api/containers?host=" + encodeURIComponent(host);
    if (seen[url]) drawCtr(me.box, seen[url], host);
    me.box.prepend(shut);
    poll(me, url, (box, data) => { drawCtr(box, data, host); box.prepend(shut); }, 5000, 15000);
    document.body.append(d); d.showModal();
    shut.focus();
  }
  const ctrSaid = {};                   // host -> {text, cls, at}: what the last restart/stop/start said
  async function ctrAct(host, c, verb, box) {
    if (!await ask(verb + " " + c.name + " on " + (host || "the brain") + "?", verb.toUpperCase())) return;
    const key = host || "", tell = (text, cls) => {
      ctrSaid[key] = {text, cls, at: Date.now()};
      const p = box.querySelector(".ctrsaid");
      if (p) { p.className = "ctrsaid small " + cls; p.textContent = text; }
    };
    tell(verb + " " + c.name + "…", "mute");
    let m = {};
    try {
      const r = await fetch("/face/api/containers/act", {method: "POST", credentials: "same-origin",
        headers: {"Content-Type": "application/json", "X-Phosphor-Face": "fleet"},
        body: JSON.stringify({host: host || "", name: c.name, verb})});
      if (r.status === 401) { out(); return; }
      try { m = await r.json(); } catch (_) { /* not JSON */ }
      tell(m.said || "the deck said " + r.status, m.ok ? "ok" : "why");
    } catch (_) { tell("the deck isn't answering", "why"); }
  }
  function panelView(groups) {
    const box = el("div", "lists panel");
    if (!groups.length) { box.append(el("p", "empty", "reading the deck…")); return box; }
    for (const g of groups) {
      const s = section(g.title.toUpperCase(), "", "group");
      for (const r of g.rows) {
        const runs = canType && r.key && r.st !== "done";
        const row = el(runs ? "button" : "div", "act " + r.st);
        if (runs) {           // a tap runs it, as its key does in the DECK tab (#148)
          row.type = "button";
          row.title = r.cmd ? "runs here, as " + r.cmd + " would" : "runs here";
          row.addEventListener("click", () => runAction(r));
        }
        const head = el("div", "line");
        if (r.st === "done" || r.st === "todo") head.append(el("span", "key", r.st === "done" ? "✓" : "·"));
        else head.append(el("span", "key", r.key || ""));
        head.append(el("span", "name", r.name));
        if (r.value != null) head.append(el("span", "value" + (r.st === "warn" ? " warn" : ""), r.value));
        row.append(head);
        if (r.note || r.cmd) {
          const more = el("div", "more small");
          if (r.note) more.append(el("span", "mute", r.note));
          if (r.cmd) more.append(el("code", "cmd", r.cmd));
          row.append(more);
        }
        s.append(row);
      }
      box.append(s);
    }
    return box;
  }
  function eventsView(evs) {
    const s = section("LATEST", evs.length ? "what the adjutant announced" : "nothing announced this week", "events");
    for (const e of evs) {
      const row = el("div", "row");
      row.append(el("span", "mute when", since(Date.now() / 1000 - e.when) + " ago"), el("span", "name", e.what));
      if (e.tab) row.append(el("span", "note", e.tab));
      s.append(row);
    }
    return s;
  }

  // A note's body comes as the notebook's lines, wrapped at ~72 columns:
  // joined back into paragraphs, so they flow at any width; a blank line
  // and a list item still start a line of their own.
  function prose(lines) {
    const out = [];
    let open = false;
    for (const l of Array.isArray(lines) ? lines : String(lines || "").split("\n")) {
      if (!l.trim()) { if (out.length) out.push(""); open = false; }
      else if (!open || /^\s*([-*•]|\d+[.)])\s/.test(l)) { out.push(l.trimEnd()); open = true; }
      else out[out.length - 1] += " " + l.trim();
    }
    return out.join("\n").replace(/\n{3,}/g, "\n\n").trim();
  }
  // ── NOTES (#156): the notebook filtered, written and exported. The filter
  // lives in the address (#NOTES/f?kind=done&q=…), so Back undoes one; the
  // words in the search box replace it as you type, without a new step. A
  // draft is kept here, so a note arriving (a re-draw) never loses it. ──
  let nb = null, nbDraft = {open: false, kind: "note", project: "", text: ""};
  const NB_DAYS = [["", "any day"], ["1", "today"], ["7", "7 days"], ["30", "30 days"], ["365", "a year"]];
  function nbParams() {
    const rest = location.hash.slice(1).split("/").slice(1).join("/");
    return new URLSearchParams(rest.startsWith("f?") ? rest.slice(2) : "");
  }
  function nbHash(name, p) { const s = p.toString(); return "#" + encodeURIComponent(name) + (s ? "/f?" + s : ""); }
  function nbQuery(p) {         // the address's filter as the API's: days → since
    const q = new URLSearchParams();
    for (const k of ["project", "kind", "by", "q", "since", "until", "archive"]) if (p.get(k)) q.set(k, p.get(k));
    const days = parseInt(p.get("days") || "", 10);
    if (days > 0 && !q.get("since")) {
      const d = new Date(Date.now() - (days - 1) * 86400000), two = (n) => String(n).padStart(2, "0");
      q.set("since", d.getFullYear() + "-" + two(d.getMonth() + 1) + "-" + two(d.getDate()));
    }
    return q;
  }
  function nbSelect(label, opts, value, onpick) {
    const s = el("select"); s.setAttribute("aria-label", label);
    for (const [v, t] of opts) { const o = el("option", "", t); o.value = v; s.append(o); }
    if (value && !opts.some(([v]) => v === value)) { const o = el("option", "", value); o.value = value; s.append(o); }
    s.value = value || "";
    s.addEventListener("change", () => onpick(s.value));
    return s;
  }
  function notesView(v, cur) {
    const p = nbParams(), name = cur.name;
    const me = nb = {name, seq: 0, head: JSON.stringify((state.notes || [])[0] || null), facets: null, last: null};
    const go = (k, val) => {                      // one step back in the address per pick
      const n = nbParams();
      if (val) n.set(k, val); else n.delete(k);
      location.hash = nbHash(name, n);
    };
    const box = el("div", "notebook");
    const top = el("div", "fbar nbar");
    const find = el("input", "nfind"); find.type = "search"; find.placeholder = "search the notes";
    find.setAttribute("aria-label", "Search the notes"); find.value = p.get("q") || "";
    let typing = null;
    find.addEventListener("input", () => {
      clearTimeout(typing);
      typing = setTimeout(() => {
        const n = nbParams();
        if (find.value.trim()) n.set("q", find.value.trim()); else n.delete("q");
        history.replaceState(null, "", nbHash(name, n));
        me.load();
      }, 300);
    });
    const proj = el("span"), who = el("span");
    const days = nbSelect("Which days", NB_DAYS, p.get("days") || "", (x) => go("days", x));
    const tools = el("div", "ftools");
    const arch = el("button", "", "ARCHIVE"); arch.type = "button";
    arch.setAttribute("aria-pressed", p.get("archive") === "1" ? "true" : "false");
    arch.title = "the archived notes (notes-archive.md) instead of the notebook";
    arch.addEventListener("click", () => go("archive", p.get("archive") === "1" ? "" : "1"));
    const exp = el("a", "btn", "↓ EXPORT");
    exp.title = "what this filter shows, as a Markdown file";
    exp.setAttribute("download", "");
    const write = el("button", "", "+ WRITE"); write.type = "button";
    write.hidden = !canType;
    write.setAttribute("aria-expanded", nbDraft.open ? "true" : "false");
    tools.append(write, arch, exp);
    top.append(find, proj, who, days, tools);

    const kinds = el("div", "nkinds"); kinds.setAttribute("role", "group"); kinds.setAttribute("aria-label", "Kind");
    const form = el("form", "ncompose"); form.hidden = !(canType && nbDraft.open);
    const count = el("p", "mute small ncount", "reading the notebook…");
    const list = el("div", "nlist");
    box.append(top, kinds, form, count, list);
    v.append(box);

    function drawKinds(all) {
      clear(kinds);
      for (const k of [""].concat(all)) {
        const b = el("button", k ? "kind-" + k : "", k ? k.toUpperCase() : "ALL"); b.type = "button";
        b.setAttribute("aria-pressed", (p.get("kind") || "") === k ? "true" : "false");
        b.addEventListener("click", () => go("kind", k));
        kinds.append(b);
      }
    }
    function drawFacets(f) {
      const key = JSON.stringify([f.projects, f.by, f.none]);
      if (key === me.facets) return;
      me.facets = key;
      clear(proj).append(nbSelect("Project", [["", "every project"]].concat(f.none ? [["-", "no project"]] : [],
                                                f.projects.map((x) => [x, "#" + x])), p.get("project") || "", (x) => go("project", x)));
      clear(who).append(nbSelect("Written by", [["", "anyone"]].concat(f.by.map((x) => [x, x])), p.get("by") || "", (x) => go("by", x)));
    }
    function drawForm(j) {
      if (!canType || form.dataset.drawn) return;
      form.dataset.drawn = "1";
      const kind = nbSelect("Kind of note", (j.kinds || ["note"]).map((k) => [k, k]), nbDraft.kind, (x) => { nbDraft.kind = x; });
      const pj = el("input"); pj.setAttribute("list", "nb-projects"); pj.placeholder = j.require_project ? "project (needed)" : "project (optional)";
      pj.setAttribute("aria-label", "Project"); pj.value = nbDraft.project || p.get("project") && p.get("project") !== "-" && p.get("project") || "";
      pj.addEventListener("input", () => { nbDraft.project = pj.value; });
      const dl = el("datalist"); dl.id = "nb-projects";
      for (const x of [...new Set((j.facets.projects || []).concat(j.workspaces || []))]) { const o = el("option"); o.value = x; dl.append(o); }
      const ta = el("textarea"); ta.rows = 4; ta.maxLength = 20000; ta.spellcheck = true; ta.value = nbDraft.text;
      ta.placeholder = "the first line is its title";
      ta.setAttribute("aria-label", "The note");
      ta.addEventListener("input", () => { nbDraft.text = ta.value; });
      const said = el("p", "small mute nsaid");
      const ok = el("button", "go", "WRITE"); ok.type = "submit";
      const no = el("button", "", "CANCEL"); no.type = "button";
      const row = el("div", "choices"); row.append(ok, no);
      const head = el("div", "fbar"); head.append(kind, pj, dl);
      form.append(head, ta, row, said);
      ta.addEventListener("keydown", (e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); form.requestSubmit(); } });
      no.addEventListener("click", () => { nbDraft.open = false; form.hidden = true; write.setAttribute("aria-expanded", "false"); write.focus(); });
      form.addEventListener("submit", async (e) => {
        e.preventDefault();
        if (!ta.value.trim()) { said.textContent = "nothing to write"; ta.focus(); return; }
        ok.disabled = true; said.textContent = "writing…";
        const {r, m} = await post("/face/api/notes", "notes", {kind: nbDraft.kind, project: pj.value, text: ta.value});
        ok.disabled = false;
        if (r && r.status === 401) { out(); return; }
        if (!r || !r.ok) { said.textContent = (m && m.error) || "the deck isn't answering: the note is still here"; return; }
        nbDraft.text = ""; ta.value = ""; said.textContent = "written · " + m.said.replace(/^## /, "");
        me.load();
      });
      if (nbDraft.open) setTimeout(() => ta.focus(), 0);
    }
    write.addEventListener("click", () => {
      nbDraft.open = form.hidden; form.hidden = !nbDraft.open;
      write.setAttribute("aria-expanded", nbDraft.open ? "true" : "false");
      if (nbDraft.open) { const t = form.querySelector("textarea"); if (t) t.focus(); }
    });
    function drawList(j) {
      clear(list);
      const filtered = j.found !== j.total;
      count.textContent = (j.archive ? "the archive: " : "") + (filtered ? j.found + " of " + j.total + " notes" : j.total + " notes")
        + (j.shown < j.found ? " · the newest " + j.shown + " shown: narrow it, or export them all" : "");
      if (!j.notes.length) {
        list.append(el("p", "empty", j.total ? "no note matches: ALL, every project, anyone, any day shows them all"
                                            : j.archive ? "nothing archived yet" : "an empty notebook: + WRITE, or phosphor note \"…\""));
        return;
      }
      for (const n of j.notes) {
        const a = el("article", "note");
        const m = el("div", "meta");
        m.append(el("span", "kind-" + n.kind, (n.kind || "").toUpperCase()), el("span", "", n.when));
        if (n.project) {
          const pl = el("a", "", "#" + n.project); pl.href = nbHash(name, (() => { const x = nbParams(); x.set("project", n.project); return x; })());
          pl.title = "only " + n.project + "'s notes"; m.append(pl);
        }
        if (n.tab) m.append(el("span", "", "from " + n.tab));
        if (n.by) m.append(el("span", "", n.by));
        if (n.issue) {
          const il = el(n.issue.url ? "a" : "span", "issue", "#" + n.issue.n + (n.issue.url ? " ↗" : ""));
          if (n.issue.url) { il.href = n.issue.url; il.target = "_blank"; il.rel = "noopener noreferrer"; il.title = "the issue, at its forge"; }
          m.append(il);
        }
        a.append(m);
        if (n.title) a.append(el("p", "", n.title));
        const body = prose(n.body);
        if (body) a.append(el("p", "mute", body));
        list.append(a);
      }
    }
    me.load = async () => {
      const q = nbQuery(nbParams()), seq = ++me.seq;
      exp.href = "/face/api/notes/export" + (q.toString() ? "?" + q : "");
      let r, j = {};
      try { r = await fetch("/face/api/notes?" + q, {credentials: "same-origin", cache: "no-store"}); j = await r.json(); }
      catch (_) { r = null; }
      if (me !== nb || seq !== me.seq) return;      // a newer look, or another tab, by now
      if (r && r.status === 401) { out(); return; }
      if (!r || !r.ok) { count.textContent = (j && j.error) || "the deck isn't answering"; return; }
      me.last = j;
      drawKinds(j.kinds.filter((k) => j.facets.kinds.includes(k)).concat(j.facets.kinds.filter((k) => !j.kinds.includes(k))));
      drawFacets(j.facets);
      drawForm(j);
      drawList(j);
    };
    me.sync = () => {                               // a new note somewhere: the list again, nothing else
      const h = JSON.stringify((state.notes || [])[0] || null);
      if (h !== me.head) { me.head = h; me.load(); }
    };
    drawKinds(p.get("kind") ? [p.get("kind")] : []);
    me.load();
  }

  // ── a workspace's screen (#188): its agents, folder, notebook and issues
  // on one screen, each box scrolling inside, never the page. The address:
  // #TAB the screen, #TAB/live its agents' panes, #TAB/files its folder. ──
  function wsSub() { return location.hash.slice(1).split("/")[1] || ""; }
  let ws = null, wsDraft = "";
  function stopWs() { if (ws) { ws.dead = true; clearTimeout(ws.timer); ws = null; } }
  function noteRow(n) {
    const a = el("article", "note");
    const m = el("div", "meta");
    m.append(el("span", "kind-" + n.kind, (n.kind || "").toUpperCase()), el("span", "", n.when));
    if (n.by) m.append(el("span", "", n.by));
    if (n.issue) {
      const il = el(n.issue.url ? "a" : "span", "issue", "#" + n.issue.n + (n.issue.url ? " ↗" : ""));
      if (n.issue.url) { il.href = n.issue.url; il.target = "_blank"; il.rel = "noopener noreferrer"; il.title = "the issue, at its forge"; }
      m.append(il);
    }
    a.append(m);
    if (n.title) a.append(el("p", "", n.title));
    const body = prose(n.body || []);
    if (body) a.append(el("p", "mute", body));
    return a;
  }
  function wsGit(g) {
    if (!g) return "no git";
    const bits = (g.dirty ? ["dirty"] : []).concat(g.ahead ? ["↑" + g.ahead] : [], g.behind ? ["↓" + g.behind] : []);
    return bits.join(" ") || "clean";
  }
  function wsView(v, cur) {
    stopWs();
    const name = cur.ws, me = ws = {name, dead: false, timer: null, key: null};
    const head = el("div", "fbar wshead");
    const where = el("span", "mute", cur.ws_path || ""), gst = el("span", "wsgit", "");
    const tools = el("div", "ftools");
    const files = el("a", "btn", "FILES ›");
    files.href = "#" + encodeURIComponent(cur.name) + "/files"; files.title = "the folder, as yazi shows it";
    const shut = el("button", "", "CLOSE…"); shut.type = "button"; shut.hidden = !canType;
    shut.title = "a done note in your notebook, its tab out, its folder into the trash";
    tools.append(files, shut); head.append(where, gst, tools);
    const grid = el("div", "wspace");
    const ag = section("AGENTS", "", "wbox"), fo = section("FOLDER", "", "wbox"),
          bk = section("NOTEBOOK", "its NOTES.md", "wbox"), is = section("ISSUES", "", "wbox");
    grid.append(ag, fo, bk, is);
    v.append(head, grid);

    // AGENTS: from the deck's state, at once; a tap goes to that pane
    const panes = cur.panes || [];
    const al = el("div", "wlist");
    panes.forEach((p, j) => {
      const b = el("button", "act");
      b.type = "button";
      const line = el("span", "line");
      line.append(dot(p.id != null ? "ok" : "idle"), el("span", "name", p.prog),
                  el("span", "mute", p.part && p.part !== "." ? p.part + "/" : ""),
                  el("span", "mute", p.id != null ? "" : "not running"));
      b.append(line);
      b.title = "its pane, live" + (p.keeps ? ": type to it, paste, attach a file" : "");
      b.addEventListener("click", () => { stopPane(); pick = paneKey(p, j); pickTab = cur.name; location.hash = "#" + encodeURIComponent(cur.name) + "/live"; });
      al.append(b);
    });
    if (!panes.length) al.append(el("p", "empty", "no pane in this tab"));
    ag.append(al);
    me.lastEl = el("p", "mute small wlast", cur.last || "");
    ag.append(me.lastEl);

    // NOTEBOOK: BRIEF.md, a line into NOTES.md, its latest notes
    const brief = el("details", "wbrief"), book = el("div", "wlist");
    const form = el("form", "wnote"); form.hidden = !canType;
    const inp = el("input"); inp.type = "text"; inp.maxLength = 20000; inp.value = wsDraft;
    inp.placeholder = "a line in its NOTES.md, for its assistants"; inp.setAttribute("aria-label", "A note for the workspace's notebook");
    inp.addEventListener("input", () => { wsDraft = inp.value; });
    const go = el("button", "", "WRITE"); go.type = "submit";
    const said = el("p", "small mute");
    form.append(inp, go);
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      if (!inp.value.trim()) return;
      go.disabled = true;
      const {r, m} = await post("/face/api/workspaces/note", "workspace", {name, text: inp.value, kind: "note"});
      go.disabled = false;
      if (r && r.status === 401) { out(); return; }
      if (!r || !r.ok) { said.textContent = (m && m.error) || "the deck isn't answering"; return; }
      inp.value = wsDraft = ""; said.textContent = ""; me.key = null; load();
    });
    bk.append(brief, form, said, book);

    const fl = el("div", "wlist"), il = el("div", "wlist");
    fo.append(fl); is.append(il);
    const nbTab = (state.tabs || []).find((t) => t.kind === "notes");

    function draw(s) {
      gst.textContent = wsGit(s.git) + (s.git && s.git.branch ? " · " + s.git.branch : "");
      gst.className = "wsgit" + (s.git && (s.git.dirty || s.git.ahead || s.git.behind) ? " warn" : "");
      const key = JSON.stringify([s.git, s.brief, s.notebook, s.journal, s.issues]);
      if (key === me.key) return;
      me.key = key;
      // FOLDER: what changed since the last commit, what isn't pushed
      clear(fl);
      const g = s.git;
      fo.querySelector(".sum") || fo.querySelector("h3").append(el("span", "sum mute", ""));
      fo.querySelector(".sum").textContent = g ? (g.upstream ? "→ " + g.upstream : "no upstream") : "";
      if (!g) fl.append(el("p", "empty", "not a git repository"));
      else {
        if (g.last) fl.append(el("p", "mute small", "last commit " + g.last));
        if (!g.files.length) fl.append(el("p", "mute", "nothing changed since the last commit"));
        else {
          const pre = el("pre", "wfiles", g.files.join("\n") + (g.more ? "\n… and " + g.more + " more" : ""));
          fl.append(pre);
        }
        if (g.unpushed.length) fl.append(el("p", "small warn", "not pushed:"), el("pre", "wfiles", g.unpushed.join("\n")));
      }
      // NOTEBOOK
      clear(brief);
      if (s.brief) {
        brief.hidden = false;
        brief.append(el("summary", "", "BRIEF.md · " + ((s.brief.find((l) => l.trim()) || "").replace(/^#+\s*/, "") || "empty")));
        brief.append(el("pre", "wbriefs", s.brief.join("\n") + (s.brief_more ? "\n… " + s.brief_more + " more lines in BRIEF.md" : "")));
      } else brief.hidden = true;
      clear(book);
      for (const n of s.notebook.notes) book.append(noteRow(n));
      if (!s.notebook.notes.length) book.append(el("p", "empty", "nothing in its NOTES.md yet: its assistants hand work over here"));
      // ISSUES: what your notebook files under it, and the issues those notes name
      clear(il);
      is.querySelector(".sum") || is.querySelector("h3").append(el("span", "sum mute", ""));
      is.querySelector(".sum").textContent = s.journal.found ? s.journal.found + " notes #" + name : "";
      for (const i of s.issues) {
        const row = el("p", "wissue");
        const a = el(i.url ? "a" : "span", "issue", "#" + i.n + (i.url ? " ↗" : ""));
        if (i.url) { a.href = i.url; a.target = "_blank"; a.rel = "noopener noreferrer"; a.title = "the issue, at its forge"; }
        row.append(a, el("span", "", " " + i.title), el("span", "mute small", " · " + i.when.slice(0, 10)));
        il.append(row);
      }
      if (s.journal.notes.length) {
        if (s.issues.length) il.append(el("p", "small mute wsep", "in your notebook"));
        for (const n of s.journal.notes.slice(0, 12)) il.append(noteRow(n));
        if (nbTab) {
          const more = el("a", "small", "every note #" + name + " in " + nbTab.name + " ›");
          more.href = nbHash(nbTab.name, new URLSearchParams({project: name}));
          il.append(more);
        }
      } else il.append(el("p", "empty", "no note in your notebook is filed under #" + name + " yet: one written from its tab or folder is"));
    }
    async function load() {
      clearTimeout(me.timer);
      if (me.dead) return;
      try {
        const r = await fetch("/face/api/workspace/" + encodeURIComponent(name), {credentials: "same-origin", cache: "no-store"});
        if (r.status === 401) { out(); return; }
        if (me.dead) return;
        if (r.status === 404) { clear(fl).append(el("p", "empty", "its folder isn't there any more")); return; }
        if (r.ok) { const s = seen["ws:" + name] = await r.json(); if (!me.dead) draw(s); }
      } catch (_) { /* the face is restarting: the next look tells */ }
      if (!me.dead) me.timer = setTimeout(load, document.hidden ? 60000 : 8000);
    }
    shut.addEventListener("click", () => wsClose(name, seen["ws:" + name]));
    if (seen["ws:" + name]) draw(seen["ws:" + name]);
    load();
  }
  async function wsClose(name, s) {
    const g = s && s.git, d = el("dialog", "ask asking");
    const sec = section("CLOSE " + name.toUpperCase(), "", "pane");
    sec.append(el("p", "", "A done note goes into your notebook under #" + name + "; its tab leaves the profile; its folder goes into the trash (~/.local/share/phosphor/trash), not deleted."));
    if (g && (g.dirty || g.ahead)) sec.append(el("p", "warn", (g.dirty ? "It has changes not committed" : "") + (g.dirty && g.ahead ? ", and " : "") + (g.ahead ? g.ahead + " commits not pushed" : "") + ": they go into the trash with it."));
    const ta = el("textarea"); ta.rows = 4; ta.maxLength = 20000; ta.value = name + " closed\n";
    ta.setAttribute("aria-label", "The done note: its first line is its title");
    const said = el("p", "small mute", "the first line is the note's title");
    const row = el("div", "choices");
    const no = el("button", "", "KEEP IT"), ok = el("button", "go", "CLOSE IT");
    no.type = ok.type = "button";
    row.append(no, ok); sec.append(ta, said, row); d.append(sec);
    const end = () => { d.close(); d.remove(); };
    no.addEventListener("click", end);
    d.addEventListener("cancel", (e) => { e.preventDefault(); end(); });
    ok.addEventListener("click", async () => {
      ok.disabled = no.disabled = true; said.textContent = "closing…";
      const {r, m} = await post("/face/api/workspaces/close", "workspace", {name, text: ta.value});
      if (r && r.status === 401) { end(); out(); return; }
      if (!r || !r.ok) { ok.disabled = no.disabled = false; said.textContent = (m && m.error) || "the deck isn't answering"; return; }
      end(); stopWs();
      location.hash = "#";
      await ask("closed: " + m.said, "OK");
    });
    document.body.append(d); d.showModal(); ta.focus();
  }
  // ◆ WORKSPACE in +: a new idea as a web tab, or one with no tab opened
  async function wsDialog() {
    let j = {};
    try {
      const r = await fetch("/face/api/workspaces", {credentials: "same-origin", cache: "no-store"});
      if (r.status === 401) { out(); return; }
      j = await r.json();
    } catch (_) { await ask("the deck isn't answering", "OK"); return; }
    const d = el("dialog", "ask picker asking");
    d.setAttribute("aria-label", "workspaces");
    const s = section("WORKSPACES", j.root || "", "pane");
    const shut = el("button", "shut quiet", "✕ CLOSE"); shut.type = "button";
    s.querySelector("h3").append(shut);
    const end = () => { d.close(); d.remove(); };
    const goTo = (tab) => { end(); location.hash = "#" + encodeURIComponent(tab); };
    // a new one
    const f = el("form", "wsnew");
    const nm = el("input"); nm.placeholder = "name: a word or a few (my-idea)"; nm.setAttribute("aria-label", "Name"); nm.maxLength = 60; nm.required = true;
    let shape = "one", who = (j.assistants || [])[0] || "";
    const shapes = nbSelect("Shape", [["one", "one assistant"], ["two", "two side by side"], ["shell", "an assistant and a shell"]], shape, (x) => { shape = x; parts.hidden = x !== "two"; });
    const asst = nbSelect("Assistant", (j.assistants || []).map((a) => [a, a]), who, (x) => { who = x; });
    const parts = el("input"); parts.value = "frontend backend"; parts.hidden = true; parts.setAttribute("aria-label", "The two parts' folders");
    const brief = el("textarea"); brief.rows = 3; brief.maxLength = 20000; brief.placeholder = "what it's about (optional): its BRIEF.md";
    brief.setAttribute("aria-label", "Brief");
    const said = el("p", "small mute", "a folder in " + (j.root || "~/projects") + " with its git, AGENTS.md and NOTES.md, and a tab only the web has until you send it to the terminal");
    const make = el("button", "go", "MAKE IT"); make.type = "submit";
    f.append(nm, el("div", "wsrow"), parts, brief, said, make);
    f.querySelector(".wsrow").append(shapes, asst);
    if (!canType) { f.hidden = true; s.append(el("p", "mute small", "this login only watches: a full login makes workspaces")); }
    if (!(j.assistants || []).length) { make.disabled = true; said.textContent = "no assistant installed on the brain (claude, gemini, codex, opencode, aider, agy)"; }
    f.addEventListener("submit", async (e) => {
      e.preventDefault();
      make.disabled = true; said.textContent = "making it…";
      const {r, m} = await post("/face/api/workspaces/new", "workspace",
        {name: nm.value, shape, assistant: who, parts: shape === "two" ? parts.value.split(/\s+/).filter(Boolean) : [], brief: brief.value});
      make.disabled = false;
      if (r && r.status === 401) { end(); out(); return; }
      if (!r || !r.ok) { said.textContent = (m && m.error) || "the deck isn't answering"; said.className = "small warn"; return; }
      goTo(m.tab);
    });
    s.append(f);
    // the ones there are
    const ul = el("div", "entries");
    for (const w of j.workspaces || []) {
      const b = el("button", "act"); b.type = "button";
      b.append(el("span", "name", w.name), el("span", "mute", " " + wsGit(w.git) + " · " + (w.tab ? (w.where === "web" ? "web tab " : "tab ") + w.tab : "no tab: open it here") + (w.brief ? " · " + w.brief : "")));
      b.disabled = !w.tab && !canType;
      b.addEventListener("click", async () => {
        if (w.tab) { if ((state.tabs || []).some((t) => t.name === w.tab)) goTo(w.tab); else { end(); await ask(w.tab + " isn't shown here: [screens.web] tabs leaves it out", "OK"); } return; }
        const {r, m} = await post("/face/api/workspaces/open", "workspace", {name: w.name});
        if (r && r.status === 401) { end(); out(); return; }
        if (!r || !r.ok) { end(); await ask((m && m.error) || "the deck isn't answering", "OK"); return; }
        goTo(m.tab);
      });
      ul.append(b);
    }
    if ((j.workspaces || []).length) s.append(el("p", "small mute wsep", "the ones there are, the latest notebook first"), ul);
    d.append(s);
    shut.addEventListener("click", end);
    d.addEventListener("cancel", (e) => { e.preventDefault(); end(); });
    document.body.append(d); d.showModal();
    (canType ? nm : shut).focus();
  }

  // ── viewers drawn from data: btop's place (#159), ctop's (#160) ──
  // Asked every few seconds while on screen; the last reading of each is
  // drawn at once when the view comes back, so switching tabs never shows it empty.
  let sys = null;
  const seen = {};
  function stopSys() { if (sys) { clearTimeout(sys.timer); sys.dead = true; sys = null; } }
  function dataView(v, url, draw, wait, every, hidden) {
    stopSys();
    const me = sys = {box: el("div", "sys"), timer: null, dead: false};
    me.box.setAttribute("aria-live", "off");
    v.append(me.box);
    if (seen[url]) draw(me.box, seen[url]); else me.box.append(el("p", "empty", wait));
    poll(me, url, draw, every, hidden);
  }
  function poll(me, url, draw, every, hidden) {     // look again every few seconds, until me.dead
    const go = async () => {
      if (me.dead) return;
      try {
        const r = await fetch(url, {credentials: "same-origin", cache: "no-store"});
        if (r.status === 401) { out(); return; }
        if (r.status === 404) { clear(me.box).append(el("p", "empty", "that host isn't in the profile")); return; }
        if (r.ok) { seen[url] = await r.json(); if (!me.dead) draw(me.box, seen[url]); }
      } catch (_) { /* the face is restarting: the next look tells */ }
      if (!me.dead) me.timer = setTimeout(go, document.hidden ? hidden : every);
    };
    go();
  }
  function systemView(v) { dataView(v, "/face/api/system", drawSys, "reading the brain…", 2000, 10000); }
  function latencyView(v, p) {          // gping's place (#161): every second, the pane's own targets
    dataView(v, "/face/api/latency?on=" + encodeURIComponent(p.on), (box, s) => drawLat(box, s, p.span || 60),
             "pinging " + p.on.split(" ").join(", ") + "…", 1000, 10000);
  }
  function containersView(v, host) {
    dataView(v, "/face/api/containers" + (host ? "?host=" + encodeURIComponent(host) : ""), (box, s) => drawCtr(box, s, host),
             "reading the containers…", 5000, 15000);
  }
  // ── yazi's place (#162): parent | folder | preview, keys like yazi's.
  // Reads with any login; a file goes in only with one that may type, after
  // a confirm, never over one that's there. Each folder's place is kept.
  // Changing them (#170), with that login too and a confirm naming it:
  // space picks, d trashes, r renames, x then p moves, e edits a text.
  let fv = null;
  const fmem = {};
  function stopFiles() { if (fv) { fv.dead = true; fv = null; } }
  function fq(root, path) { return "root=" + encodeURIComponent(root) + "&path=" + encodeURIComponent(path); }
  function join(a, b) { return a ? a + "/" + b : b; }
  function upOf(path) { const i = path.lastIndexOf("/"); return i < 0 ? "" : path.slice(0, i); }
  async function fget(what, root, path) {
    const r = await fetch("/face/api/" + what + "?" + fq(root, path), {credentials: "same-origin", cache: "no-store"});
    if (r.status === 401) { out(); throw new Error("log in"); }
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(j.error || "the face said " + r.status);
    return j;
  }
  function when(t) {
    if (!t) return "";
    const d = new Date(t * 1000), two = (n) => String(n).padStart(2, "0");
    return d.getFullYear() + "-" + two(d.getMonth() + 1) + "-" + two(d.getDate()) + " " + two(d.getHours()) + ":" + two(d.getMinutes());
  }
  function filesView(v, root) {
    stopFiles();
    const m = fmem[root] || (fmem[root] = {path: "", sel: {}, hidden: false});
    const me = fv = {root, m, dead: false, list: null, items: [], i: 0, seq: 0, picked: new Set(), editing: false};
    const box = el("div", "files");
    const top = el("div", "fbar"), crumbs = el("nav", "crumbs"), tools = el("div", "ftools");
    crumbs.setAttribute("aria-label", "Folder");
    const dl = el("button", "", "↓ DOWNLOAD"), ul = el("button", "", "↑ UPLOAD"), hid = el("button", "", ". HIDDEN");
    for (const b of [dl, ul, hid]) b.type = "button";
    dl.title = "the selected file, to this device (Enter)";
    ul.title = canType ? "a file from this device into this folder: never over one that's there"
                       : "this login only watches: a full login sends files in";
    ul.disabled = !canType;
    hid.title = "show the files whose name starts with a dot (.)";
    const ed = el("button", "", "✎ EDIT"), rn = el("button", "", "RENAME"), cx = el("button", "", "✂ CUT"), tr = el("button", "", "⌫ TRASH");
    const watch = "this login only watches: a full login changes files";
    for (const b of [ed, rn, cx, tr]) { b.type = "button"; b.disabled = !canType; b.title = watch; }
    if (canType) {
      ed.title = "the selected text file, in an editor here (e)";
      rn.title = "a new name for the selected entry, never one that's taken (r)";
      cx.title = "the picked entries (space), or the selected one, to move: then PASTE in another folder (x, then p; Esc lets go)";
      tr.title = "the picked entries (space), or the selected one, into the trash: any desktop's trash brings them back (d)";
    }
    const pick = el("input"); pick.type = "file"; pick.multiple = true; pick.hidden = true;
    tools.append(dl, ul, ed, rn, cx, tr, hid, pick);
    top.append(crumbs, tools);
    const cols = el("div", "fcols");
    const par = el("ul", "fcol par"), cur = el("ul", "fcol cur"), prev = el("div", "fcol prev");
    cur.tabIndex = 0; cur.setAttribute("role", "listbox"); cur.setAttribute("aria-label", "Files");
    par.setAttribute("aria-hidden", "true");
    prev.setAttribute("aria-live", "polite");
    cols.append(par, cur, prev);
    const foot = el("p", "fstat mute small");
    box.append(top, cols, foot);
    v.append(box);
    hid.setAttribute("aria-pressed", String(m.hidden));

    const shown = (es) => es.filter((e) => m.hidden || !e.name.startsWith("."));
    function row(e, on) {
      const li = el("li", (e.dir ? "dir" : "file") + (e.out ? " out" : "") + (e.broken ? " broken" : "") + (on ? " on" : ""));
      li.append(el("span", "fn", e.name + (e.dir ? "/" : "") + (e.link ? " →" : "")),
                el("span", "fs", e.out ? "out" : e.dir || e.size == null ? "" : bytes(e.size)));
      if (e.out) li.title = "a link out of this tab's folders: not followed";
      return li;
    }
    function say(text, cls) { foot.className = "fstat small " + (cls || "mute"); foot.textContent = text; }
    function crumb() {
      clear(crumbs);
      const ps = m.path ? m.path.split("/") : [];
      const a = el("a", "", root); a.href = "#"; a.addEventListener("click", (e) => { e.preventDefault(); go(""); });
      crumbs.append(a);
      ps.forEach((p, i) => {
        const b = el("a", "", p); b.href = "#";
        b.addEventListener("click", (e) => { e.preventDefault(); go(ps.slice(0, i + 1).join("/")); });
        crumbs.append(el("span", "mute", " / "), b);
      });
    }
    function paint() {
      clear(cur);
      me.items = shown(me.list.entries);
      if (!me.items.length) cur.append(el("li", "mute", me.list.entries.length ? "only hidden files: ." : "an empty folder"));
      me.items.forEach((e, i) => {
        const li = row(e, i === me.i);
        if (me.picked.has(e.name)) li.classList.add("pick");
        li.setAttribute("role", "option"); li.setAttribute("aria-selected", String(i === me.i));
        li.addEventListener("click", () => { if (i === me.i) open(); else { me.i = i; mark(); } });
        cur.append(li);
      });
      if (me.list.more) cur.append(el("li", "mute", "… " + me.list.more + " more"));
      mark();
    }
    function mark() {
      [...cur.children].forEach((li, i) => {
        li.classList.toggle("on", i === me.i && !!me.items.length);
        if (li.getAttribute("role")) li.setAttribute("aria-selected", String(i === me.i));
      });
      const e = me.items[me.i];
      const li = cur.children[me.i];
      if (li && li.scrollIntoView) li.scrollIntoView({block: "nearest"});
      if (e) m.sel[m.path] = e.name;
      dl.disabled = !e || e.dir || e.out;
      const pk = picks();
      ed.disabled = !canType || !e || e.dir || e.out;
      rn.disabled = !canType || !e;
      tr.disabled = !canType || !pk.length;
      cx.textContent = m.cut ? "⇣ PASTE " + m.cut.paths.length : "✂ CUT";
      cx.disabled = !canType || (!m.cut && !pk.length);
      say((e ? [e.name, e.dir ? "folder" : e.size != null ? bytes(e.size) : "", when(e.mtime)].filter(Boolean).join(" · ")
            + (e.out ? " · a link out of this tab's folders" : "") : "")
          + (me.picked.size ? " · " + me.picked.size + " picked" : "")
          + (m.cut ? " · ✂ " + m.cut.paths.length + " to move: p pastes here, Esc lets go" : ""));
      look(e);
    }
    let lookT = null;
    function look(e) {                 // the third column, a moment after the cursor stops
      clearTimeout(lookT);
      const n = ++me.seq;
      clear(prev);
      if (!e) return;
      if (e.out) { prev.append(el("p", "mute", "a link out of this tab's folders: not followed")); return; }
      lookT = setTimeout(async () => {
        let r;
        try { r = await fget("preview", root, join(m.path, e.name)); }
        catch (err) { if (n === me.seq && !me.dead) clear(prev).append(el("p", "mute", err.message)); return; }
        if (n !== me.seq || me.dead) return;
        clear(prev);
        if (r.kind === "dir") {
          const ul2 = el("ul", "fcol in");
          const es = shown(r.entries);
          if (!es.length) ul2.append(el("li", "mute", "an empty folder"));
          for (const x of es.slice(0, 300)) ul2.append(row(x, false));
          prev.append(ul2);
        } else if (r.kind === "image") {
          const img = el("img"); img.alt = e.name;
          img.src = "/face/api/file?" + fq(root, r.path) + "&inline=1";
          prev.append(img);
        } else if (r.kind === "text") {
          prev.append(el("pre", "ftext", r.text));
          if (r.more) prev.append(el("p", "mute small", "… the first " + bytes(r.text.length) + " of " + bytes(r.size)));
        } else prev.append(el("p", "mute", "binary · " + bytes(r.size)));
      }, 120);
    }
    async function go(path, sel) {
      let r;
      try { r = await fget("files", root, path); }
      catch (err) { if (!me.dead) say(err.message, "warn"); return false; }
      if (me.dead) return false;
      if (r.path !== m.path) me.picked.clear();
      m.path = r.path; me.list = r;
      const want = sel != null ? sel : m.sel[m.path];
      const es = shown(r.entries);
      me.i = Math.max(0, es.findIndex((e) => e.name === want));
      crumb(); paint();
      clear(par);
      if (m.path) {
        const name = m.path.split("/").pop();
        fget("files", root, upOf(m.path)).then((pr) => {
          if (me.dead || me.list !== r) return;
          for (const x of shown(pr.entries)) {
            const li = row(x, x.name === name);
            if (x.dir && !x.out) li.addEventListener("click", () => go(join(upOf(m.path), x.name)));
            par.append(li);
          }
          const on = par.querySelector(".on"); if (on && on.scrollIntoView) on.scrollIntoView({block: "nearest"});
        }).catch(() => {});
      } else par.append(el("li", "mute", root));
      return true;
    }
    function open() {
      const e = me.items[me.i];
      if (!e || e.out) return;
      if (e.dir) go(join(m.path, e.name), null); else download(e);
    }
    function up() { if (m.path) go(upOf(m.path), m.path.split("/").pop()); }
    // ── changing them (#170) ──
    function picks() { const e = me.items[me.i]; return me.picked.size ? me.items.filter((x) => me.picked.has(x.name)) : e ? [e] : []; }
    function where(path) { path = path == null ? m.path : path; return root + (path ? "/" + path : ""); }
    function named(es) { return es.length === 1 ? es[0].name + (es[0].dir ? "/" : "") : es.length + " entries (" + es.slice(0, 3).map((x) => x.name).join(", ") + (es.length > 3 ? ", …" : "") + ")"; }
    async function change(body) {    // the answer, or {error}
      const {r, m: j} = await post("/face/api/files/change", "files", Object.assign({root}, body));
      if (r && r.status === 401) { out(); return {error: "log in"}; }
      if (!r) return {error: "the face isn't answering"};
      return r.ok ? j : {error: j.error || "the face said " + r.status};
    }
    async function trashIt() {
      const es = picks();
      if (!canType || !es.length) return;
      if (!confirm("Move " + named(es) + " from " + where() + " to the trash?\nAny desktop's trash (or trash-restore) brings it back.")) return;
      const gone = new Set(es.map((x) => x.name));
      const next = me.items.slice(me.i).concat(me.items.slice(0, me.i).reverse()).find((x) => !gone.has(x.name));
      let n = 0, j = {};
      for (const x of es) { j = await change({op: "trash", path: join(m.path, x.name)}); if (j.error || me.dead) break; n++; }
      if (me.dead) return;
      me.picked.clear();
      await go(m.path, next ? next.name : null);
      if (j.error) say("trash: " + j.error + (n ? " (" + n + " went before it)" : ""), "warn");
      else say("⌫ " + named(es) + " in the trash (" + j.trash + ")", "ok");
    }
    async function renameIt() {
      const e = me.items[me.i];
      if (!canType || !e) return;
      const n = prompt("A new name for " + e.name + " (in " + where() + "):", e.name);
      if (n == null || n === e.name) return;
      const j = await change({op: "rename", path: join(m.path, e.name), name: n});
      if (me.dead) return;
      if (j.error) { say("rename: " + j.error, "warn"); return; }
      me.picked.delete(e.name);
      await go(m.path, j.name);
      say("✎ " + e.name + " is now " + j.name, "ok");
    }
    function cutIt() {
      const es = picks();
      if (!canType || !es.length) return;
      m.cut = {paths: es.map((x) => join(m.path, x.name)), from: m.path};
      me.picked.clear(); paint();
    }
    async function pasteIt() {
      const c = m.cut;
      if (!canType || !c) return;
      if (c.from === m.path) { say("those are in this folder already: go to another one to paste", "warn"); return; }
      const n = c.paths.length;
      if (!confirm("Move " + (n === 1 ? c.paths[0].split("/").pop() : n + " entries") + " from " + where(c.from) + " into " + where()
                   + "?\nA name that's taken here gets -2, -3…: nothing is overwritten.")) return;
      const j = await change({op: "move", paths: c.paths, dest: m.path});
      if (me.dead) return;
      if (j.error) { say("move: " + j.error, "warn"); return; }
      m.cut = null;
      await go(m.path, j.moved.length ? j.moved[j.moved.length - 1].to : null);
      say("⇣ " + (n === 1 ? "moved here as " + j.moved[0].to : n + " entries moved here"), "ok");
    }
    async function editIt() {
      const e = me.items[me.i];
      if (!canType || !e || e.dir || e.out) return;
      let r;
      try { r = await fget("text", root, join(m.path, e.name)); }
      catch (err) { if (!me.dead) say("edit: " + err.message, "warn"); return; }
      if (!me.dead) editor({name: e.name, path: r.path, text: r.text, was: r.was, base: r.text});
    }
    function editor(dr) {              // the file's text, kept in m.draft until saved or closed
      m.draft = dr;
      const wrap = el("div", "fedit"), head = el("div", "fbar"), t2 = el("div", "ftools");
      const sv = el("button", "go", "SAVE"), cn = el("button", "", "CLOSE");
      sv.type = cn.type = "button";
      sv.title = "written over " + dr.name + " (Ctrl+S); refused if it changed since you opened it";
      cn.title = "back to the files (Esc)";
      t2.append(sv, cn); head.append(el("span", "", where(dr.path)), t2);
      const ta = el("textarea", "proftext"); ta.spellcheck = false; ta.wrap = "off"; ta.value = dr.text;
      ta.setAttribute("aria-label", dr.name);
      const st = el("p", "fstat small mute", dr.text !== dr.base ? "your changes from before, not saved yet" : "editing " + dr.name + " · Ctrl+S saves, Esc closes");
      st.setAttribute("aria-live", "polite");
      wrap.append(head, ta, st);
      top.hidden = cols.hidden = foot.hidden = true;
      box.append(wrap);
      me.editing = true;
      const tell = (t, cls) => { st.className = "fstat small " + (cls || "mute"); st.textContent = t; };
      ta.addEventListener("input", () => { dr.text = ta.value; });
      const close = () => {
        if (ta.value !== dr.base && !confirm("Close " + dr.name + " without saving your changes?")) return;
        m.draft = null; wrap.remove(); me.editing = false;
        top.hidden = cols.hidden = foot.hidden = false;
        mark(); cur.focus({preventScroll: true});
      };
      const save = async () => {
        if (ta.value === dr.base) { tell("nothing changed"); return; }
        sv.disabled = true; tell("saving…");
        const text = ta.value, j = await change({op: "save", path: dr.path, text, was: dr.was});
        sv.disabled = false;
        if (me.dead) return;
        if (j.error) { tell("not saved: " + j.error, "warn"); return; }
        dr.was = j.was; dr.base = text;
        tell("✓ saved " + dr.name, "ok");
      };
      sv.addEventListener("click", save);
      cn.addEventListener("click", close);
      ta.addEventListener("keydown", (ev) => {
        if ((ev.ctrlKey || ev.metaKey) && !ev.altKey && (ev.key === "s" || ev.key === "S")) { ev.preventDefault(); save(); }
        else if (ev.key === "Escape") { ev.preventDefault(); ev.stopPropagation(); close(); }
      });
      ta.focus({preventScroll: true});
    }
    ed.addEventListener("click", editIt);
    rn.addEventListener("click", renameIt);
    tr.addEventListener("click", trashIt);
    cx.addEventListener("click", () => { if (m.cut) pasteIt(); else cutIt(); });
    function download(e) {
      const a = el("a"); a.href = "/face/api/file?" + fq(root, join(m.path, e.name)); a.download = e.name;
      document.body.append(a); a.click(); a.remove();
      say("↓ " + e.name + " · to this device's downloads");
    }
    function send(f) {
      return new Promise((done) => {
        const x = new XMLHttpRequest();
        x.open("POST", "/face/api/upload?" + fq(root, m.path));
        x.setRequestHeader("Content-Type", "application/octet-stream");
        x.setRequestHeader("X-Phosphor-Face", "upload");
        x.setRequestHeader("X-File-Name", encodeURIComponent(f.name));
        x.upload.onprogress = (ev) => { if (ev.lengthComputable) say("↑ " + f.name + " · " + Math.round(100 * ev.loaded / ev.total) + "%"); };
        x.onload = () => {
          let j = {}; try { j = JSON.parse(x.responseText); } catch (_) { /* not JSON */ }
          if (x.status === 401) { out(); done(null); return; }
          done(x.status === 200 ? {ok: j.name} : {err: j.error || "the face said " + x.status});
        };
        x.onerror = () => done({err: "the face isn't answering"});
        x.send(f);
      });
    }
    async function upload(files) {
      files = [...files];
      if (!files.length || !canType) return;
      const where = root + (m.path ? "/" + m.path : "");
      if (!confirm("Send " + (files.length === 1 ? files[0].name + " (" + bytes(files[0].size) + ")" : files.length + " files")
                   + " into " + where + "?\nA name that's taken gets -2, -3…: nothing is overwritten.")) return;
      let last = null;
      for (const f of files) {
        const r = await send(f);
        if (!r || me.dead) return;
        if (r.err) { say("↑ " + f.name + ": " + r.err, "warn"); return; }
        last = r.ok;
      }
      await go(m.path, last);
      say("↑ " + (files.length === 1 ? "arrived as " + last : files.length + " files arrived") + " in " + where, "ok");
    }
    dl.addEventListener("click", () => { const e = me.items[me.i]; if (e && !e.dir && !e.out) download(e); });
    ul.addEventListener("click", () => pick.click());
    pick.addEventListener("change", () => { upload(pick.files); pick.value = ""; });
    hid.addEventListener("click", () => {
      const e = me.items[me.i];
      m.hidden = !m.hidden; hid.setAttribute("aria-pressed", String(m.hidden));
      me.i = Math.max(0, shown(me.list.entries).findIndex((x) => e && x.name === e.name));
      paint();
    });
    box.addEventListener("dragover", (e) => { if (canType && e.dataTransfer && [...e.dataTransfer.types].includes("Files")) { e.preventDefault(); box.classList.add("drop"); } });
    box.addEventListener("dragleave", (e) => { if (e.target === box) box.classList.remove("drop"); });
    box.addEventListener("drop", (e) => { box.classList.remove("drop"); if (!canType) return; e.preventDefault(); upload(e.dataTransfer.files); });
    me.key = (e) => {
      if (me.editing || !me.list) return false;
      const n = me.items.length, page = Math.max(1, Math.floor(cur.clientHeight / 30));
      const k = e.key;
      if (k === "j" || k === "ArrowDown") me.i = Math.min(n - 1, me.i + 1);
      else if (k === "k" || k === "ArrowUp") me.i = Math.max(0, me.i - 1);
      else if (k === "PageDown") me.i = Math.min(n - 1, me.i + page);
      else if (k === "PageUp") me.i = Math.max(0, me.i - page);
      else if (k === "g" || k === "Home") me.i = 0;
      else if (k === "G" || k === "End") me.i = Math.max(0, n - 1);
      else if (k === "l" || k === "ArrowRight" || k === "Enter") { open(); return true; }
      else if (k === "h" || k === "ArrowLeft" || k === "Backspace") { up(); return true; }
      else if (k === ".") { hid.click(); return true; }
      else if (k === " " && canType) {
        const x = me.items[me.i];
        if (x) { if (me.picked.has(x.name)) me.picked.delete(x.name); else me.picked.add(x.name); }
        me.i = Math.min(n - 1, me.i + 1); paint(); return true;
      }
      else if (k === "d") { trashIt(); return true; }
      else if (k === "r") { renameIt(); return true; }
      else if (k === "x") { cutIt(); return true; }
      else if (k === "p") { pasteIt(); return true; }
      else if (k === "e") { editIt(); return true; }
      else if ((k === "Escape" || k === "X") && (m.cut || me.picked.size)) { m.cut = null; me.picked.clear(); paint(); return true; }
      else return false;
      mark();
      return true;
    };
    go(m.path).then((ok) => { if (!ok && m.path && !me.dead) { m.path = ""; go(""); } });   // a folder that's gone: back to the top
    cur.focus({preventScroll: true});
    if (m.draft && canType) editor(m.draft);          // a text being edited when the view went away
  }
  document.addEventListener("keydown", (e) => {
    if (!fv || e.ctrlKey || e.metaKey || e.altKey || e.isComposing) return;
    const t = e.target;
    if (t && (["INPUT", "TEXTAREA", "BUTTON", "A"].includes(t.tagName) || t.isContentEditable)) return;
    if (fv.key(e)) e.preventDefault();
  });
  function bytes(n) {
    const u = ["B", "K", "M", "G", "T", "P"]; let i = 0;
    while (n >= 1024 && i < u.length - 1) { n /= 1024; i++; }
    return (n >= 100 || i === 0 ? Math.round(n) : n.toFixed(1)) + u[i];
  }
  function since(s) {
    if (s == null) return "";
    const d = Math.floor(s / 86400), h = Math.floor(s % 86400 / 3600), m = Math.floor(s % 3600 / 60);
    return d ? d + "d " + h + "h" : h ? h + "h " + m + "m" : m + "m";
  }
  function meter(label, pct, lim, note, cls) {      // label [▮▮▮▮    ] 42%  note
    const st = pct == null ? "idle" : pct >= lim[1] ? "bad" : pct >= lim[0] ? "warn" : "ok";
    const row = el("div", "host meter " + st + (cls ? " " + cls : ""));
    const bar = el("span", "bar"); bar.setAttribute("aria-hidden", "true");
    const fill = el("i"); fill.style.width = Math.max(0, Math.min(100, pct || 0)) + "%"; bar.append(fill);
    row.append(el("span", "who", label), bar, el("span", "pct", pct == null ? "—" : Math.round(pct) + "%"));
    if (note != null) row.append(el("span", "note", note));
    row.setAttribute("aria-label", label + " " + (pct == null ? "unknown" : Math.round(pct) + "%") + (note ? ", " + note : ""));
    return row;
  }
  function section(title, sum, cls) {
    const s = el("section", cls || ""); s.setAttribute("aria-label", title);
    const h = el("h3");
    h.append(el("span", "ttl", title));             // drawn in the panel's top edge, like a pane's title
    if (sum) h.append(el("span", "sum mute", sum));
    s.append(h);
    return s;
  }
  function drawSys(box, s) {
    const lim = s.limits || {cpu: [60, 90], ram: [60, 90], disk: [80, 90]};
    const frag = document.createDocumentFragment();
    const cpu = section("CPU", s.cores.length + " cores · load " + (s.load || []).map((x) => x.toFixed(2)).join(" ") +
                        " · " + s.tasks + " tasks · up " + since(s.uptime), "cpu");
    cpu.append(meter("all", s.cpu, lim.cpu));
    const cores = el("div", "cores");
    s.cores.forEach((c, i) => cores.append(meter("c" + i, c, lim.cpu)));
    cpu.append(cores);
    const m = s.memory;
    const mem = section("MEMORY", bytes(m.total) + " · " + bytes(m.cached) + " cache", "mem");
    mem.append(meter("ram", m.total ? 100 * m.used / m.total : null, lim.ram, bytes(m.used) + " / " + bytes(m.total)));
    if (m.swap_total) mem.append(meter("swap", 100 * m.swap_used / m.swap_total, lim.ram, bytes(m.swap_used) + " / " + bytes(m.swap_total)));
    else mem.append(el("p", "mute small", "no swap"));
    const dk = section("DISKS", s.disks.length + (s.disks.length === 1 ? " filesystem" : " filesystems"), "disks");
    for (const d of s.disks) dk.append(meter(d.mount, d.pct, lim.disk, bytes(d.used) + " / " + bytes(d.total)));
    if (!s.disks.length) dk.append(el("p", "mute small", "no disk this face can read"));
    const ps = section("PROCESSES", "busiest first", "procs");
    const tb = el("table");
    const hr = el("tr");
    for (const [t, c] of [["PID", "n"], ["NAME", ""], ["CPU", "n"], ["MEM", "n"], ["RSS", "n wide"]]) {
      const th = el("th", c, t); th.scope = "col"; hr.append(th);
    }
    const head = el("thead"); head.append(hr); tb.append(head);
    const body = el("tbody");
    for (const p of s.procs) {
      const tr = el("tr", p.cpu >= lim.cpu[1] ? "bad" : p.cpu >= lim.cpu[0] ? "warn" : "");
      tr.append(el("td", "n mute", String(p.pid)), el("td", "name", p.name), el("td", "n", p.cpu.toFixed(1) + "%"),
                el("td", "n", p.mem.toFixed(1) + "%"), el("td", "n wide mute", bytes(p.rss)));
      body.append(tr);
    }
    tb.append(body); ps.append(tb);
    frag.append(cpu, mem, dk, ps);
    clear(box).append(frag);
    box.dataset.host = s.host;
  }

  // One row per target on one time axis and one scale, as gping lays them
  // over each other: a lost reply is a gap and a red tick on the floor.
  function latStats(vals) {
    const got = vals.filter((v) => v != null);
    const st = {n: vals.length, got: got.length, last: vals.length ? vals[vals.length - 1] : null,
                loss: vals.length ? 100 * (vals.length - got.length) / vals.length : 0};
    if (got.length) {
      st.avg = got.reduce((a, b) => a + b, 0) / got.length;
      st.min = Math.min(...got); st.max = Math.max(...got);
      let d = 0; for (let i = 1; i < got.length; i++) d += Math.abs(got[i] - got[i - 1]);
      st.jitter = got.length > 1 ? d / (got.length - 1) : 0;
    }
    return st;
  }
  function msTxt(v) { return v == null ? "—" : v < 10 ? v.toFixed(2) : v < 100 ? v.toFixed(1) : String(Math.round(v)); }
  function niceTop(v) {
    const t = Math.max(1, v * 1.15), e = Math.pow(10, Math.floor(Math.log10(t)));
    return [1, 2, 2.5, 5, 10].map((m) => m * e).find((m) => m >= t);
  }
  function latSvg(vals, span, top) {
    const NS = "http://www.w3.org/2000/svg", H = 100;
    const svg = document.createElementNS(NS, "svg");
    svg.setAttribute("viewBox", "0 0 " + (span - 1 || 1) + " " + H);
    svg.setAttribute("preserveAspectRatio", "none");
    svg.setAttribute("aria-hidden", "true");
    const mid = document.createElementNS(NS, "path");
    mid.setAttribute("d", "M0 " + H / 2 + "H" + span); mid.setAttribute("class", "mid"); svg.append(mid);
    const off = span - vals.length;     // a target pinged for less than the window starts further right
    let d = "", pen = false;
    vals.forEach((v, i) => {
      const x = off + i;
      if (v == null) {
        pen = false;
        const r = document.createElementNS(NS, "rect");
        r.setAttribute("x", x - .5); r.setAttribute("y", H - 8); r.setAttribute("width", 1); r.setAttribute("height", 8);
        r.setAttribute("class", "lost"); svg.append(r);
        return;
      }
      const y = (H - 2 - (H - 4) * Math.min(v, top) / top).toFixed(1);
      d += (pen ? "L" : "M") + x + " " + y; pen = true;
      if (vals[i - 1] == null && vals[i + 1] == null) d += "h.01";       // a lone reply still shows
    });
    const line = document.createElementNS(NS, "path");
    line.setAttribute("d", d); line.setAttribute("class", "line"); svg.append(line);
    return svg;
  }
  function drawLat(box, s, span) {
    span = Math.max(10, Math.min(span, 300));
    const rows = (s.targets || []).map((t) => ({t, vals: (t.samples || []).slice(-span)}));
    const peak = Math.max(0, ...rows.flatMap((r) => r.vals.filter((v) => v != null)));
    const top = niceTop(peak);
    box.classList.add("lat");
    const sec = section("LATENCY", rows.length + (rows.length === 1 ? " target" : " targets") + " · last " +
                        (span % 60 ? span + " s" : span / 60 + " min"), "latbox");
    for (const {t, vals} of rows) {
      const st = latStats(vals);
      const tone = t.error || (st.n >= 3 && !st.got) ? "bad" : st.loss > 0 ? "warn" : "ok";
      const row = el("div", "latrow " + tone);
      const who = el("div", "who");
      who.append(el("span", "name", t.name || t.target));
      if (t.name && t.name !== t.target) who.append(el("span", "mute small", " " + t.target));
      const num = el("div", "nums");
      if (t.error) num.append(el("span", "why", t.error));
      else if (!st.n) num.append(el("span", "mute", "starting…"));
      else {
        num.append(el("span", "now", st.last == null ? "lost" : msTxt(st.last) + " ms"));
        for (const [k, v] of [["avg", msTxt(st.avg)], ["min", msTxt(st.min)], ["max", msTxt(st.max)],
                              ["jit", msTxt(st.jitter)], ["loss", Math.round(st.loss) + "%"]])
          num.append(el("span", "kv" + (k === "loss" && st.loss ? " " + tone : ""), k + " " + v));
      }
      const head = el("div", "lathead"); head.append(who, num);
      const g = el("div", "graph"); g.append(latSvg(vals, span, top), el("span", "top mute small", top + " ms"));
      row.append(head, g);
      row.setAttribute("aria-label", (t.name || t.target) + ": " + (t.error ? t.error : st.last == null ? "last reply lost" :
        msTxt(st.last) + " ms, average " + msTxt(st.avg) + ", loss " + Math.round(st.loss) + "%"));
      sec.append(row);
    }
    if (!rows.length) sec.append(el("p", "mute small", "this pane pings nothing the face can name"));
    clear(box).append(sec);
  }

  function drawCtr(box, s, host) {      // host: what the view asked for ("" or none: the brain)
    const frag = document.createDocumentFragment();
    const sum = s.engine ? s.running + " running of " + s.total + " · " + s.engine + " on " + s.host +
      (s.cpu != null ? " · " + s.cpu.toFixed(1) + "% cpu · " + bytes(s.mem) : "") : s.host;
    const sec = section("CONTAINERS", sum, "ctrs");
    if (s.problem) sec.append(el("p", "why", s.problem));
    else if (!s.containers.length) sec.append(el("p", "mute small", "no containers"));
    else {
      const tb = el("table");
      const hr = el("tr");
      for (const [t, c] of [["NAME", ""], ["STATE", ""], ["CPU", "n"], ["MEM", "n"], ["UP", "wide"], ["IMAGE", "wide"]]
           .concat(canType ? [["", "acts"]] : [])) {
        const th = el("th", c, t); th.scope = "col"; hr.append(th);
      }
      const head = el("thead"); head.append(hr); tb.append(head);
      const body = el("tbody");
      for (const c of s.containers) {
        const st = c.health === "unhealthy" || c.state === "dead" || (c.exit != null && c.exit !== 0) ? "bad"
          : c.tag !== "running" && c.tag !== "exited" || c.health === "starting" ? "warn"
          : c.tag === "exited" ? "idle" : "";
        const tr = el("tr", st);
        const run = c.state.toLowerCase() === "running";
        tr.append(el("td", "name", c.name),
                  el("td", "state", c.tag + (c.health && c.health !== "healthy" ? " · " + c.health : "")),
                  el("td", "n", c.cpu == null ? (run ? "—" : "") : c.cpu.toFixed(1) + "%"),
                  el("td", "n", c.mem == null ? (run ? "—" : "") : bytes(c.mem)),
                  el("td", "wide mute", c.since), el("td", "wide mute"));
        tr.lastChild.append(el("span", "image", c.image));
        if (canType) {          // its hands (#184): a yes/no first; logs followed in a console
          const td = el("td", "acts");
          const verbs = [["↻", "restart"], run ? ["■", "stop"] : ["▶", "start"]];
          for (const [g, verb] of verbs) {
            const b = el("button", "quiet", g);
            b.type = "button"; b.title = verb + " " + c.name; b.setAttribute("aria-label", b.title);
            b.addEventListener("click", () => ctrAct(host || "", c, verb, box));
            td.append(b);
          }
          const lg = el("button", "quiet", "LOGS");
          lg.type = "button"; lg.title = "follow " + c.name + "'s logs";
          lg.addEventListener("click", () => fleetRun({host: host || "", what: "logs", container: c.name}));
          td.append(lg);
          tr.append(td);
        }
        tr.title = c.status;
        body.append(tr);
      }
      tb.append(body); sec.append(tb);
    }
    const said = ctrSaid[host || ""];
    if (canType) sec.append(el("p", "ctrsaid small " + (said && Date.now() - said.at < 30000 ? said.cls : "mute"),
                               said && Date.now() - said.at < 30000 ? said.text : ""));
    frag.append(sec);
    clear(box).append(frag);
    box.dataset.host = s.host;
  }

  // ── a pane, read-only: zellij's own lines, ANSI colors kept ─
  const BASIC = ["bg", "bad", "ph", "warn", "mute", "mute", "mute", "fg"];
  function color(n) {
    if (state && state.look.theme === "ega") {
      const ega = ["#000", "#a00", "#0a0", "#a50", "#00a", "#a0a", "#0aa", "#aaa", "#555", "#f55", "#5f5", "#ff5", "#55f", "#f5f", "#5ff", "#fff"];
      return ega[n];
    }
    if (n === 8) return "var(--dim)";
    return "var(--" + BASIC[n % 8] + ")";
  }
  function c256(n) {
    if (n < 16) return color(n);
    if (n >= 232) { const g = 8 + (n - 232) * 10; return "rgb(" + g + "," + g + "," + g + ")"; }
    n -= 16; const s = [0, 95, 135, 175, 215, 255];
    return "rgb(" + s[Math.floor(n / 36)] + "," + s[Math.floor(n / 6) % 6] + "," + s[n % 6] + ")";
  }
  function sgr(codes, st) {
    for (let i = 0; i < codes.length; i++) {
      const c = codes[i];
      if (c === 0) { st.fg = st.bg = null; st.b = st.d = st.i = st.u = st.r = false; }
      else if (c === 1) st.b = true; else if (c === 2) st.d = true; else if (c === 3) st.i = true;
      else if (c === 4) st.u = true; else if (c === 7) st.r = true;
      else if (c === 22) st.b = st.d = false; else if (c === 23) st.i = false; else if (c === 24) st.u = false;
      else if (c === 27) st.r = false;
      else if (c >= 30 && c <= 37) st.fg = color(c - 30); else if (c === 39) st.fg = null;
      else if (c >= 40 && c <= 47) st.bg = color(c - 40); else if (c === 49) st.bg = null;
      else if (c >= 90 && c <= 97) st.fg = color(c - 82); else if (c >= 100 && c <= 107) st.bg = color(c - 92);
      else if (c === 38 || c === 48) {
        let v = null;
        if (codes[i + 1] === 5) { v = c256(codes[i + 2]); i += 2; }
        else if (codes[i + 1] === 2) { v = "rgb(" + codes[i + 2] + "," + codes[i + 3] + "," + codes[i + 4] + ")"; i += 4; }
        if (c === 38) st.fg = v; else st.bg = v;
      }
    }
  }
  function line(text) {
    const out = el("div"), st = {};
    const re = /\x1b\[([0-9;]*)m|\x1b\[[0-9;?]*[A-Za-z]|\x1b\][^\x07]*\x07/g;
    let last = 0, m;
    const put = (s) => {
      if (!s) return;
      const sp = el("span", [st.b && "b", st.d && "d", st.i && "i", st.u && "u"].filter(Boolean).join(" "), s);
      const fg = st.r ? (st.bg || "var(--bg)") : st.fg, bg = st.r ? (st.fg || "var(--fg)") : st.bg;
      if (fg) sp.style.color = fg;
      if (bg) sp.style.background = bg;
      out.append(sp);
    };
    while ((m = re.exec(text))) {
      put(text.slice(last, m.index));
      if (m[1] !== undefined) sgr(m[1] === "" ? [0] : m[1].split(";").map(Number), st);
      last = re.lastIndex;
    }
    put(text.slice(last));
    if (!out.firstChild) out.textContent = " ";
    return out;
  }
  function fit(term, cols) {
    const probe = el("span", "", "MMMMMMMMMM");
    probe.style.font = "100px " + getComputedStyle(term).fontFamily;
    probe.style.position = "absolute"; probe.style.visibility = "hidden";
    document.body.append(probe);
    const per = probe.getBoundingClientRect().width / 1000;
    probe.remove();
    const size = Math.max(12, Math.min(22, (term.clientWidth - 4) / (Math.max(cols, 40) * per)));
    term.style.fontSize = size.toFixed(1) + "px";
  }
  // ── typing into the pane it shows (#147) ──────────────────────
  const KEYROW = [["Esc", "Esc"], ["Tab", "Tab"], ["↑", "Up"], ["↓", "Down"], ["←", "Left"], ["→", "Right"],
                  ["⌫", "Backspace"], ["^C", "Ctrl c"], ["^D", "Ctrl d"]];
  const PHYS = {Escape: "Esc", Tab: "Tab", ArrowUp: "Up", ArrowDown: "Down", ArrowLeft: "Left", ArrowRight: "Right",
                Backspace: "Backspace", PageUp: "PageUp", PageDown: "PageDown"};
  async function typeInto(id, text, keys, why) {   // id: a pane's, or a run's keys address (#148)
    try {
      const r = await fetch(typeof id === "string" ? id : "/face/api/pane/" + id + "/keys", {method: "POST", credentials: "same-origin",
        headers: {"Content-Type": "application/json", "X-Phosphor-Face": "type"}, body: JSON.stringify({text, keys})});
      if (r.status === 401) { out(); return false; }
      if (!r.ok) {
        let m = {}; try { m = await r.json(); } catch (_) { /* not JSON */ }
        why.textContent = m.error || "the deck said " + r.status;
        return false;
      }
      why.textContent = "";
      return true;
    } catch (_) { why.textContent = "the deck isn't answering"; return false; }
  }
  // On a computer (#151) the pane takes the keys itself, as you press them:
  // click it and type. A hidden text box catches them, so dead keys, compose
  // and IME still make their letters; everything else is a key from the list.
  function computer() { return window.matchMedia("(hover: hover) and (pointer: fine)").matches; }
  const NAMED = Object.assign({Enter: "Enter", Delete: "Delete", Insert: "Insert", Home: "Home", End: "End"}, PHYS);
  function sent(id, why) {      // a queue that keeps the order and rides a burst of keys in one request
    const q = []; let busy = false;
    async function pump() {
      if (busy) return; busy = true;
      while (q.length) {
        const m = q.shift();
        if (!await typeInto(id, m.text, m.keys, why)) q.length = 0;
      }
      busy = false;
    }
    return {
      text(t) {
        t = t.replace(/[\x00-\x1f\x7f-\x9f]/g, "");
        if (!t) return;
        const last = q[q.length - 1];
        if (last && !last.keys.length && last.text.length + t.length <= 4096) last.text += t;
        else q.push({text: t.slice(0, 4096), keys: []});
        pump();
      },
      key(k) {
        const last = q[q.length - 1];
        if (last && last.keys.length < 32) last.keys.push(k); else q.push({text: "", keys: [k]});
        pump();
      },
    };
  }
  function keyOf(e) {
    if (e.isComposing || e.metaKey) return null;
    const k = e.key, letter = /^[a-z]$/i.test(k) ? k.toLowerCase() : null;
    if (e.ctrlKey && e.altKey) return null;                      // AltGr on some systems: its character comes as text
    if (e.ctrlKey && e.shiftKey && letter) return null;          // the browser's (and a terminal's copy/paste)
    if (e.ctrlKey && letter) {
      if (letter === "v") return null;                           // paste: the paste event has it
      if (letter === "c" && !getSelection().isCollapsed) return null;   // copy what's selected
      return "Ctrl " + letter;
    }
    if (e.ctrlKey && (k === "ArrowLeft" || k === "ArrowRight")) return "Ctrl " + k.slice(5);
    if (e.altKey && letter) return "Alt " + letter;
    if (k === "Tab" && e.shiftKey) return "Shift Tab";
    if (/^F([1-9]|1[0-2])$/.test(k)) return k;
    return NAMED[k] || null;
  }
  function busy(a, sink) {                         // another field someone is typing in
    return !!a && a !== sink && (a.isContentEditable || a.tagName === "TEXTAREA" || a.tagName === "SELECT" ||
      (a.tagName === "INPUT" && !/^(button|submit|reset|checkbox|radio|range|color|file|image)$/i.test(a.type)));
  }
  // A phone (#166): a tap does the same and its keyboard comes up. Its keys
  // come as input events, not keydown, and a word as it's composed; the keys
  // it lacks are a row under the pane. The sink keeps one space in it: a
  // Backspace on an empty box sends no event at all.
  function direct(term, p) {
    const touch = !computer(), pad = touch ? " " : "";
    const idle = touch ? "tap the pane to type into it" : "point at the pane to type into it";
    const hint = el("p", "hint small", idle);
    const why = el("p", "warn small"); why.setAttribute("role", "alert");
    const sink = el("textarea", "sink");
    sink.setAttribute("aria-label", "Keys for the pane: each one goes to it as you press it");
    sink.autocomplete = "off"; sink.spellcheck = false;
    sink.setAttribute("autocapitalize", "off"); sink.setAttribute("autocorrect", "off");
    sink.value = pad;
    const q = sent(p.keys || (p.src ? p.src + "/keys" : p.id), why);
    const put = (t) => {                           // a newline is Enter, a tab Tab
      const lines = t.replace(/\r\n?/g, "\n").split("\n");
      lines.forEach((l, i) => {
        l.split("\t").forEach((part, j) => { if (j) q.key("Tab"); q.text(part); });
        if (i < lines.length - 1) q.key("Enter");
      });
    };
    const flush = () => {
      if (sink.value === pad) return;
      put(pad && sink.value.startsWith(pad) ? sink.value.slice(pad.length) : sink.value);
      sink.value = pad; sink.setSelectionRange(pad.length, pad.length);
    };
    sink.addEventListener("keydown", (e) => {
      const key = keyOf(e);
      if (!key) return;
      e.preventDefault();
      flush();
      q.key(key);
    });
    sink.addEventListener("beforeinput", (e) => {  // a phone's keyboard: no keydown says which key
      const key = !e.isComposing && {insertLineBreak: "Enter", insertParagraph: "Enter",
                                     deleteContentBackward: "Backspace", deleteContentForward: "Delete"}[e.inputType];
      if (!key) return;
      e.preventDefault();
      flush();
      q.key(key);
    });
    sink.addEventListener("input", (e) => { if (!e.isComposing) flush(); });
    sink.addEventListener("compositionupdate", (e) => {   // the word reaches the pane when it ends: show it meanwhile
      if (e.data) hint.textContent = "› " + e.data + " · goes to the pane when the word ends";
    });
    sink.addEventListener("compositionend", () => { flush(); on(document.activeElement === sink); });
    sink.addEventListener("paste", (e) => {
      e.preventDefault();
      put(e.clipboardData.getData("text/plain") || "");
    });
    const on = (yes) => {
      term.classList.toggle("typing", yes);
      hint.textContent = !yes ? idle : touch ? "typing into the pane · tap outside it to stop"
                                             : "typing into the pane · every key goes to it · click outside to stop";
    };
    sink.addEventListener("focus", () => on(true));
    sink.addEventListener("blur", () => on(false));
    let pressed = false;
    term.tabIndex = 0;                             // Tab gets to it too
    term.addEventListener("mousedown", () => { pressed = true; });
    term.addEventListener("focus", () => { if (!pressed) sink.focus({preventScroll: true}); });
    const take = () => {                           // a click or a tap types; a drag selects, to copy
      pressed = false;
      if (getSelection().isCollapsed) sink.focus({preventScroll: true});
    };
    term.addEventListener("mouseup", take);
    term.addEventListener("click", take);          // iOS opens its keyboard only from the tap itself
    // resting the pointer on it is enough (#157); leaving it isn't, so a nudge
    // of the mouse never drops keys mid-word: a click elsewhere stops
    term.addEventListener("pointerenter", (e) => {
      if (e.pointerType !== "mouse" || e.buttons || !getSelection().isCollapsed) return;
      if (busy(document.activeElement, sink)) return;    // never steals typing from the login, a search
      sink.focus({preventScroll: true});
    });
    term.classList.add("takes");
    if (!touch) return [hint, why, sink];
    const row = el("div", "keys"); row.setAttribute("role", "group");
    row.setAttribute("aria-label", "Keys a phone's keyboard lacks");
    for (const [label, key] of KEYROW) {
      const b = el("button", "", label);
      b.type = "button"; b.setAttribute("aria-label", key);
      b.addEventListener("mousedown", (e) => e.preventDefault());   // the sink keeps the focus: the keyboard stays up
      b.addEventListener("click", () => { flush(); q.key(key); });
      row.append(b);
    }
    return [row, hint, why, sink];
  }
  // iOS keeps the focus on a tap that lands on nothing focusable: a tap
  // outside the pane and its keys stops typing there too (#166)
  document.addEventListener("pointerdown", (e) => {
    const a = document.activeElement;
    if (a && a.classList.contains("sink") && !(e.target.closest && e.target.closest(".term, .keys"))) a.blur();
  });
  // the keyboard takes a phone's bottom: the screen fits what's left (#166)
  if (window.visualViewport) {
    const vv = window.visualViewport, root = document.documentElement.style;
    const fitView = () => { root.setProperty("--vvh", vv.height + "px"); root.setProperty("--vvt", vv.offsetTop + "px"); };
    vv.addEventListener("resize", fitView); vv.addEventListener("scroll", fitView); fitView();
  }
  function stopPane() { if (pane) { pane.close(); pane = null; } paneId = null; stopAgent(); }

  // ── an assistant in the pane (#183): a box to write to it, a picture
  // pasted or a file sent into its folder's inbox/, the choices of its
  // prompts as buttons. The brain says whether one runs there, and where. ──
  const drafts = {};                 // what was being written, per pane: a redraw keeps it
  let agentUI = null;                // the box under the pane on screen
  function stopAgent() { if (agentUI) { clearTimeout(agentUI.timer); agentUI.dead = true; agentUI = null; } }
  function slugOf(p) { return p.src ? p.src.split("/")[4] : null; }
  function agentBox(term, p) {
    stopAgent();
    const key = "pane=" + p.id + (p.src ? "&web=" + encodeURIComponent(slugOf(p)) : "");
    const ui = agentUI = {key, dead: false, agent: null, keysAt: p.src ? p.src + "/keys" : p.id};
    const choices = ui.choices = el("div", "prompt-choices");
    choices.setAttribute("role", "group"); choices.setAttribute("aria-label", "The prompt's choices");
    choices.hidden = true;
    const box = el("div", "agent"); box.hidden = true;
    const ta = el("textarea", "say"); ta.rows = 2; ta.value = drafts[key] || "";
    ta.spellcheck = true;
    const file = el("input"); file.type = "file"; file.multiple = true; file.hidden = true;
    const att = el("button", "", "+ FILE"); att.type = "button";
    att.title = "a file from this device into the agent's folder (inbox/): its path goes in the message";
    const send = el("button", "send", "SEND ⏎"); send.type = "button";
    const why = el("p", "note small"); why.setAttribute("role", "status");
    const row = el("div", "say-row"); row.append(att, file, send);
    box.append(ta, row, why);
    term.after(choices, box);
    const grow = () => { ta.style.height = "auto"; ta.style.height = Math.min(ta.scrollHeight + 2, 220) + "px"; };
    const tell = (t, ok) => { why.textContent = t || ""; why.classList.toggle("warn", !ok); };
    ta.addEventListener("input", () => { drafts[key] = ta.value; grow(); });
    async function say() {
      const text = ta.value;
      if (!text.trim() || send.disabled) return;
      send.disabled = true; tell("");
      const {r, m} = await post("/face/api/say", "say", {pane: p.id, web: slugOf(p), text});
      send.disabled = false;
      if (r && r.status === 401) return out();
      if (!r || !r.ok) return tell(r ? m.error || "the deck said " + r.status : "the deck isn't answering");
      ta.value = ""; delete drafts[key]; grow();
    }
    send.addEventListener("click", say);
    ta.addEventListener("keydown", (e) => {     // a computer: Enter sends, Shift+Enter a new line; Ctrl+Enter anywhere
      if (e.key !== "Enter" || e.isComposing || e.shiftKey) return;
      if (e.ctrlKey || e.metaKey || computer()) { e.preventDefault(); say(); }
    });
    function insert(path) {
      if (/\s/.test(path)) path = '"' + path + '"';
      const a = ta.selectionStart == null ? ta.value.length : ta.selectionStart, b = ta.selectionEnd == null ? a : ta.selectionEnd;
      const before = ta.value.slice(0, a), after = ta.value.slice(b);
      const t = (before && !/\s$/.test(before) ? " " : "") + path + (/^\s/.test(after) ? "" : " ");
      ta.value = before + t + after;
      ta.selectionStart = ta.selectionEnd = (before + t).length;
      drafts[key] = ta.value; grow();
    }
    let sending = 0;
    async function upload(f) {
      let name = f.name || "";
      if (!name || /^image\.\w+$/.test(name)) {     // a pasted picture: named by when
        const d = new Date(), z = (n) => String(n).padStart(2, "0");
        name = "paste-" + d.getFullYear() + z(d.getMonth() + 1) + z(d.getDate()) + "-" + z(d.getHours()) + z(d.getMinutes())
          + z(d.getSeconds()) + "." + ((f.type || "").split("/")[1] || "png").replace("jpeg", "jpg").replace(/\W.*/, "");
      }
      sending++; tell("sending " + name + "…", true);
      let said, ok = false;
      try {
        const r = await fetch("/face/api/attach?" + key, {method: "POST", credentials: "same-origin", body: f,
          headers: {"Content-Type": "application/octet-stream", "X-Phosphor-Face": "attach", "X-File-Name": encodeURIComponent(name)}});
        if (r.status === 401) return out();
        let m = {}; try { m = await r.json(); } catch (_) { /* not JSON */ }
        if (!r.ok) said = name + ": " + (m.error || "the deck said " + r.status);
        else {
          if (!ui.dead) insert(m.path);
          said = "in " + (m.host ? m.host + ":" : "") + (ui.folder || "its folder") + "/" + m.path + " · the agent reads it from the message"; ok = true;
        }
      } catch (_) { said = "the deck isn't answering"; }
      finally { sending--; }
      if (!ui.dead) tell(said, ok);
    }
    att.addEventListener("click", () => file.click());
    file.addEventListener("change", () => { [...file.files].forEach(upload); file.value = ""; });
    ta.addEventListener("paste", (e) => {        // a picture (or a file) pasted: into its inbox, its path here
      const fs = [...((e.clipboardData && e.clipboardData.files) || [])];
      if (!fs.length) return;                    // text: the box takes it
      e.preventDefault(); fs.forEach(upload);
    });
    box.addEventListener("dragover", (e) => { if (e.dataTransfer && [...e.dataTransfer.types].includes("Files")) { e.preventDefault(); box.classList.add("over"); } });
    box.addEventListener("dragleave", () => box.classList.remove("over"));
    box.addEventListener("drop", (e) => {
      box.classList.remove("over");
      if (!e.dataTransfer || !e.dataTransfer.files.length) return;
      e.preventDefault(); [...e.dataTransfer.files].forEach(upload);
    });
    async function look() {                      // an agent may start, or end, in a shell: asked now and then
      if (ui.dead) return;
      if (!document.hidden) {
        try {
          const r = await fetch("/face/api/agent?" + key, {credentials: "same-origin"});
          const m = r.ok ? await r.json() : {};
          if (ui.dead) return;
          const was = ui.agent;
          ui.agent = m.agent || null; ui.folder = m.folder || null; ui.host = m.host || null;
          box.hidden = !ui.agent;
          if (ui.agent !== was) {
            ta.placeholder = "write to " + ui.agent + (ui.host ? " on " + ui.host : "") + (computer() ? " · Enter sends, Shift+Enter a new line" : "")
              + " · paste a picture or drop a file: it lands in its folder";
            ta.setAttribute("aria-label", "A message for " + ui.agent);
            grow();
          }
        } catch (_) { /* the next look */ }
      }
      if (!ui.dead) ui.timer = setTimeout(look, 10000);
    }
    look();
    if (pane && pane.choices) showChoices(pane.choices);
  }
  function showChoices(list) {                   // the prompt on screen, as buttons that type its numbers
    if (pane) pane.choices = list;
    const ui = agentUI;
    if (!ui) return;
    const k = JSON.stringify(list);
    if (ui.ck === k) return;
    ui.ck = k;
    clear(ui.choices);
    ui.choices.hidden = !list.length;
    if (!list.length) return;
    const why = el("span", "warn small"); why.setAttribute("role", "alert");
    for (const c of list) {
      const b = el("button", "", c.n + " · " + c.text); b.type = "button";
      b.title = "types " + c.n + " into the pane";
      b.addEventListener("click", () => typeInto(ui.keysAt, c.n, [], why));
      ui.choices.append(b);
    }
    const esc = el("button", "", "ESC"); esc.type = "button"; esc.title = "Esc: cancel the prompt";
    esc.addEventListener("click", () => typeInto(ui.keysAt, "", ["Esc"], why));
    ui.choices.append(esc, why);
  }
  function paneView(v, t) {
    const panes = t.panes || [];
    if (!panes.length) { v.append(el("p", "empty", "no pane in this tab")); return; }
    const p = chosen(t);
    if (pane && (paneId !== (p && p.id) || paneTab !== t.name)) stopPane();
    if (!p) {               // the profile has it; zellij, the engine behind live panes, doesn't (#158)
      v.append(el("p", "empty", state.up ? "this tab isn't in the running deck yet: phosphor apply brings it"
                                          : "the engine is down: this pane comes back when the deck does"));
      return;
    }
    pick = paneKey(p, panes.indexOf(p)); pickTab = t.name;
    if (panes.length > 1) {
      const bar = el("div", "panes"); bar.setAttribute("role", "group"); bar.setAttribute("aria-label", "Panes");
      panes.forEach((q, j) => {
        const b = el("button", "", q.prog + (q.keeps ? " ✎" : ""));
        b.type = "button";
        b.setAttribute("aria-pressed", String(q === p));
        if (q.id == null && !q.draws) { b.disabled = true; b.title = "not running"; }
        b.addEventListener("click", () => {
          stopPane(); pick = paneKey(q, j); pickTab = t.name;
          if (terminal()) location.hash = "#" + encodeURIComponent(t.name);   // a pick starts on its own view
          else shift("magnify", () => render(true));
        });
        bar.append(b);
      });
      v.append(bar);
    }
    if (p.draws && !terminal()) {
      stopPane();
      if (p.draws === "containers") containersView(v, p.on);
      else if (p.draws === "files") filesView(v, p.on);
      else if (p.draws === "latency") latencyView(v, p);
      else systemView(v);
      return;
    }
    if (p.id == null) {
      v.append(el("p", "empty", state.up ? "this pane isn't in the running deck yet: phosphor apply brings it"
                                          : "the engine is down: this pane comes back when the deck does"));
      return;
    }
    const term = el("pre", "term"); term.setAttribute("aria-label", "What the pane shows" + (canType ? "" : ", read-only"));
    term.append(el("div", "mute", "reading the pane…"));
    v.append(term);
    if (canType) {
      const parts = direct(term, p), sink = parts[parts.length - 1];
      v.append(...parts);
      if (refocus) sink.focus({preventScroll: true});
    }
    const keep = paneId === p.id && pane;
    if (canType) agentBox(term, p);            // under it, for an assistant (#183)
    if (keep) { if (pane.last) draw(term, pane.last, p); pane.term = term; showChoices(pane.choices || []); return; }
    paneId = p.id; paneTab = t.name;
    pane = new EventSource(p.src || "/face/api/pane/" + p.id);
    pane.term = term;
    pane.onmessage = (e) => {
      let m; try { m = JSON.parse(e.data); } catch (_) { return; }
      if (!m.viewport) return;
      pane.last = m.viewport;
      draw(pane.term, m.viewport, p);
      if (m.choices) showChoices(m.choices);
    };
    pane.addEventListener("gone", () => { clear(pane.term).append(el("div", "mute", "the pane closed")); stopPane(); });
    pane.onerror = () => { if (pane && pane.readyState === 2) clear(pane.term).append(el("div", "mute", "lost the pane: it comes back with the tab")); };
  }
  function draw(term, lines, p) {
    let end = lines.length;
    while (end > 0 && !lines[end - 1].replace(/\x1b\[[0-9;]*m/g, "").trim()) end--;
    const frag = document.createDocumentFragment();
    let wide = 0;
    for (const l of lines.slice(0, Math.max(end, 1))) {
      frag.append(line(l));
      wide = Math.max(wide, l.replace(/\x1b\[[0-9;?]*[A-Za-z]/g, "").trimEnd().length);
    }
    clear(term).append(frag);
    term.cols = Math.min(wide, p.cols || wide);
    fit(term, term.cols);   // what it shows, not the pane's width: wider scrolls
  }

  // ── drawing it all, only what changed ────────────────────────
  // A state comes every few seconds; rebuilding everything each time threw
  // away the scroll, the pane's text box and a tap landing mid-rebuild (#150).
  let railKey = null, viewKey = null;
  function render(force) {
    if (!state) return;
    applyLook(state.look || {});
    const cur = current();
    document.body.classList.toggle("open", !!(cur && wanted()));
    const rk = JSON.stringify([state.tabs.map((t) => [t.name, t.what, t.light, t.last]), state.alerts, labOn() && labSum(),
                               state.cards && Object.values(state.cards).map((c) => [c.short, c.why]),
                               state.fleet, state.up, cur && cur.name]);
    if (force || rk !== railKey) { railKey = rk; readouts(); rail(cur); }
    if (!force && viewKeyOf(cur) === viewKey) {
      if (nb && cur && cur.kind === "notes" && nb.name === cur.name && !(drawn(cur) && terminal())) nb.sync();
      if (ws && ws.lastEl && cur && cur.ws === ws.name) ws.lastEl.textContent = cur.last || "";
      stripActs(cur); return;
    }
    refocus = !!(document.activeElement && document.activeElement.classList.contains("sink"));
    const v = clear($("view"));
    stopSys(); stopFiles(); stopAgent(); stopWs(); stopDisc(); stopSetup(); nb = null;
    if (!cur) { stopPane(); viewKey = ""; $("tab-name").textContent = ""; $("tab-where").textContent = ""; $("down").hidden = $("send").hidden = true; stripActs(null); return; }
    const low = drawn(cur) && terminal();
    $("send").hidden = !(cur.web && canType);   // a web-only tab can go to the terminal deck (#180)
    const dn = $("down");     // every tab the web draws has a door down to its real pane, and back
    dn.hidden = !drawn(cur);
    dn.textContent = low ? "‹ DRAWN" : "RAW PANE ›";
    dn.href = "#" + encodeURIComponent(cur.name) + (low ? "" : "/terminal");
    dn.title = low ? "back to the view the web draws" : "the pane itself, as a terminal shows it: the terminal deck doesn't move";
    const wsAt = cur.ws && !low ? wsSub() : null;  // a workspace's tab (#188): "" its screen, "live" its agents, "files" its folder
    if (wsAt !== null) {
      const home = wsAt === "";
      dn.hidden = false;
      dn.textContent = home ? "AGENTS ›" : "‹ WORKSPACE";
      dn.href = "#" + encodeURIComponent(cur.name) + (home ? "/live" : "");
      dn.title = home ? "its assistants' panes, live" : "back to the workspace's screen";
    }
    $("tab-name").textContent = cur.kind === "lab" ? "LAB" : cur.kind === "setup" ? "SETUP" : cur.name;
    $("tab-where").textContent = {deck: (cur.views || []).length && cur.views.every((w) => w.view === "panel")
                                   ? (canType ? "the deck's own state: tap an action to run it here" : "the deck's own state, every action and its command") : "drawn from the deck's cards", notes: "the deck's notebook",
                                  lab: "the lab at a glance: services, agents, the fleet",
                                  setup: wsSub() === "profile" ? "deck.toml: check it, then save and apply" : "tunnels, the shared clipboard, doctor, the profile",
                                  live: cur.what + (canType ? "" : " · read-only here"), view: cur.what}[cur.kind] || cur.what;
    document.title = (cur.kind === "lab" ? "LAB" : cur.kind === "setup" ? "SETUP" : cur.name) + " · Phosphor";
    if (low) $("tab-where").textContent = "the pane itself, as a terminal shows it";
    else if (drawn(cur) && cur.kind !== "deck" && cur.kind !== "notes") {
      const p = chosen(cur);
      $("tab-where").textContent = p.draws === "containers"
        ? "drawn from " + (p.on ? p.on + "'s" : "the brain's") + " containers"
        : p.draws === "files" ? "the files under " + p.on + (canType ? "" : " · read-only here")
        : p.draws === "latency" ? "the latency to " + p.on.split(" ").join(", ") + ", pinged from the brain"
        : "drawn from the brain's own readings";
    }
    if (lastTab !== null && lastTab !== cur.name && !shifting) sweep();
    lastTab = cur.name; lastSub = subView();
    if (wsAt === "") $("tab-where").textContent = "workspace " + cur.ws + ": its agents, folder, notebook and issues";
    else if (wsAt === "files") $("tab-where").textContent = "the files under " + cur.ws_path + (canType ? "" : " · read-only here");
    if (low) paneView(v, cur);
    else if (cur.kind === "lab") { stopPane(); labView(v); }
    else if (cur.kind === "setup") { stopPane(); setupView(v, wsSub()); }
    else if (wsAt === "") { stopPane(); wsView(v, cur); }
    else if (wsAt === "files") { stopPane(); filesView(v, cur.ws_path); }
    else if (cur.kind === "deck") { stopPane(); deckView(v, cur); landed(); }
    else if (cur.kind === "notes") { stopPane(); notesView(v, cur); }
    else paneView(v, cur);
    viewKey = viewKeyOf(cur);              // after: paneView may have just picked the pane
    stripActs(cur);                         // after too: ASK and MIC go by the pane it streams
  }
  // ── an app (#187): installed, ringing while it's open, Ctrl+K, the deck's keys ──
  if ("serviceWorker" in navigator && window.isSecureContext) {
    navigator.serviceWorker.register("/face/sw.js", {scope: "/"}).catch(() => {});
    navigator.serviceWorker.addEventListener("message", (e) => {     // a tap on a notice: its tab
      if (e.data && e.data.tab) location.hash = "#" + encodeURIComponent(e.data.tab);
    });
  }
  let offer = null;                 // the browser's install offer, kept for ⤓ INSTALL
  window.addEventListener("beforeinstallprompt", (e) => { e.preventDefault(); offer = e; $("install").hidden = false; });
  window.addEventListener("appinstalled", () => { offer = null; $("install").hidden = true; });
  $("install").addEventListener("click", async () => {
    if (!offer) return;
    offer.prompt();
    try { await offer.userChoice; } catch (_) { /* dismissed */ }
    offer = null; $("install").hidden = true;
  });

  // Notices: a new line in the events feed (a host down or back, a mention:
  // whatever phosphor notify sends) and a tab whose bell rings (an agent
  // waiting on you), while the face is open but not looked at. Closed, the
  // face can't ring: [push] (ntfy) does.
  let rang = null;
  function notifying() {
    return localStorage.getItem("phosphor-notify") === "on" && "Notification" in window && Notification.permission === "granted";
  }
  function bellState() { $("bell").setAttribute("aria-pressed", String(notifying())); }
  async function notice(title, body, tab, tag) {
    const opt = {body, tag: "phosphor-" + tag, data: {tab}, icon: "/face/icon.svg"};
    try {
      const reg = navigator.serviceWorker && await navigator.serviceWorker.getRegistration("/");
      if (reg) await reg.showNotification(title, opt); else new Notification(title, opt);
    } catch (_) { /* the browser said no */ }
  }
  function notices() {
    const news = state.news || [];
    const top = news.length ? news[0].when : 0;
    const seen = localStorage.getItem("phosphor-news");
    const bells = new Set(state.tabs.filter((t) => t.kind !== "deck" && t.light === "warn").map((t) => t.name));
    if (seen !== null && notifying() && (document.hidden || !document.hasFocus())) {
      for (const n of news.filter((n) => n.when > +seen).slice(0, 3).reverse())
        notice(n.tab || "Phosphor", n.what, n.tab, n.when + n.what.slice(0, 40));
      if (rang) for (const b of bells) if (!rang.has(b)) notice(b, "waiting on you", b, "bell-" + b);
    }
    if (seen === null || top > +seen) localStorage.setItem("phosphor-news", String(Math.max(top, +seen || 0)));
    rang = bells;
  }
  $("bell").addEventListener("click", async () => {
    if (!("Notification" in window)) { await ask("this browser has no notifications", "OK"); return; }
    if (notifying()) { localStorage.setItem("phosphor-notify", "off"); bellState(); return; }
    const p = Notification.permission === "default" ? await Notification.requestPermission() : Notification.permission;
    if (p !== "granted") { await ask("the browser blocks notifications for this page: allow them in its site settings", "OK"); bellState(); return; }
    localStorage.setItem("phosphor-notify", "on"); bellState();
    let push = {};
    try { push = await (await fetch("/face/api/push", {credentials: "same-origin"})).json(); } catch (_) { /* unknown */ }
    await ask("This browser rings while the face is open, even in the background: a host down or back, a mention, an agent waiting on you. "
      + (push.on ? "Closed, [push] still sends them to " + push.server + "." : "Closed, it can't: turn on [push] (phosphor push) for the phone."), "OK");
  });

  // Ctrl+K: every tab, DECK action, host, note and file, by a few letters.
  let palette = null;
  function palItems() {
    const out = [], go = (name) => () => { location.hash = "#" + encodeURIComponent(name); };
    if (labOn()) out.push({kind: "tab", label: "LAB", note: "the lab at a glance", go: go(LAB)});
    state.tabs.forEach((t) => out.push({kind: "tab", label: t.name, note: t.what || "", go: go(t.name)}));
    out.push({kind: "tab", label: "SETUP", note: "tunnels, the clipboard, doctor, the profile", go: go(SETUP)});
    for (const g of state.panel || [])
      for (const r of g.rows) if (canType && r.key && r.st !== "done")
        out.push({kind: "action", label: r.name, note: g.title + (r.cmd ? " · " + r.cmd : ""), go: () => runAction(r)});
    const fd = doorTo("fleet");
    for (const r of ((state.cards || {}).fleet || {}).rows || [])
      out.push({kind: "host", label: r.name, note: (r.flags || []).slice(0, 2).join(" · ") || r.st,
                go: canType ? () => hostMenu(r) : () => { if (fd) { land = fd.card; go(fd.tab)(); } }});
    const nt = state.tabs.find((t) => t.kind === "notes");
    if (nt) for (const n of state.notes || [])
      out.push({kind: "note", label: n.title, note: n.kind + " · " + n.by, go: () => { location.hash = nbHash(nt.name, new URLSearchParams({q: n.title})); }});
    return out;
  }
  function palFind(items, q) {          // every word in the label or note; the label's own matches first
    const ws = q.toLowerCase().split(/\s+/).filter(Boolean);
    if (!ws.length) return items.filter((i) => i.kind === "tab" || i.kind === "action");
    const l = q.toLowerCase().trim();
    const rank = (i) => { const a = i.label.toLowerCase(); return a === l ? 0 : a.startsWith(l) ? 1 : a.includes(l) ? 2 : 3; };
    return items.filter((i) => ws.every((w) => (i.label + " " + i.note).toLowerCase().includes(w)))
      .sort((a, b) => rank(a) - rank(b));
  }
  function openPalette() {
    if (palette || !state) { if (palette) palette.q.focus(); return; }
    const d = el("dialog", "ask asking palette");
    const s = section("GO TO", "tabs, actions, hosts, notes, files", "pane");
    const q = el("input"); q.type = "text"; q.placeholder = "a few letters"; q.setAttribute("aria-label", "Go to");
    q.autocomplete = "off"; q.spellcheck = false;
    const list = el("ul", "palist"); list.setAttribute("role", "listbox");
    s.append(q, list); d.append(s);
    const me = palette = {d, q, items: palItems(), shown: [], i: 0, files: [], seq: 0, timer: null};
    const end = () => { clearTimeout(me.timer); d.close(); d.remove(); palette = null; };
    function draw() {
      me.shown = palFind(me.items, q.value).slice(0, 30).concat(me.files);
      me.i = Math.min(me.i, Math.max(0, me.shown.length - 1));
      clear(list);
      if (!me.shown.length) list.append(el("li", "mute", q.value.trim() ? "nothing by that name" : "type to find"));
      me.shown.forEach((it, i) => {
        const li = el("li", i === me.i ? "on" : "");
        li.setAttribute("role", "option"); li.setAttribute("aria-selected", String(i === me.i));
        li.append(el("span", "kind mute", it.kind.toUpperCase()), el("span", "name", it.label), el("span", "note mute", it.note));
        li.addEventListener("click", () => { me.i = i; pickIt(); });
        list.append(li);
      });
      const on = list.children[me.i];
      if (on && on.scrollIntoView) on.scrollIntoView({block: "nearest"});
    }
    function pickIt() { const it = me.shown[me.i]; if (!it) return; end(); it.go(); }
    async function files() {
      const v = q.value.trim(), seq = ++me.seq;
      if (v.length < 2) { me.files = []; draw(); return; }
      try {
        const r = await fetch("/face/api/find?q=" + encodeURIComponent(v), {credentials: "same-origin"});
        const j = r.ok ? await r.json() : {found: []};
        if (seq !== me.seq || palette !== me) return;
        me.files = j.found.slice(0, 20).map((f) => ({kind: f.dir ? "folder" : "file", label: f.name, note: f.root + "/" + f.path,
          go: () => openFile(f)}));
        draw();
      } catch (_) { /* no files, then */ }
    }
    q.addEventListener("input", () => { me.i = 0; draw(); clearTimeout(me.timer); me.timer = setTimeout(files, 250); });
    q.addEventListener("keydown", (e) => {
      if (e.key === "ArrowDown" || (e.key === "n" && e.ctrlKey)) { e.preventDefault(); me.i = Math.min(me.i + 1, me.shown.length - 1); draw(); }
      else if (e.key === "ArrowUp" || (e.key === "p" && e.ctrlKey)) { e.preventDefault(); me.i = Math.max(me.i - 1, 0); draw(); }
      else if (e.key === "Enter" && !e.isComposing) { e.preventDefault(); pickIt(); }
      else if (e.key === "Escape") { e.preventDefault(); end(); }      // a field may keep Esc for itself
    });
    d.addEventListener("cancel", (e) => { e.preventDefault(); end(); });
    d.addEventListener("click", (e) => { if (e.target === d) end(); });
    document.body.append(d); d.showModal(); q.focus(); draw();
  }
  function openFile(f) {                // the tab that shows its root, its folder open, the file picked
    const parts = f.path.split("/"), name = f.dir ? null : parts.pop(), dir = parts.join("/");
    const m = fmem[f.root] || (fmem[f.root] = {path: "", sel: {}, hidden: false});
    m.path = f.dir ? f.path : dir;
    if (name) m.sel[m.path] = name;
    if (name && name.startsWith(".")) m.hidden = true;
    const t = state.tabs.find((t) => (t.panes || []).some((p) => p.draws === "files" && p.on === f.root));
    const w = !t && state.tabs.find((t) => t.ws_path === f.root);
    if (t) location.hash = "#" + encodeURIComponent(t.name);
    else if (w) location.hash = "#" + encodeURIComponent(w.name) + "/files";
    render(true);
  }
  const KEYS = [["Ctrl-k", "go to: a tab, an action, a host, a note, a file"], ["Alt-1 … Alt-9", "a tab, in the order of your profile"],
                ["Alt-← →", "the previous or next tab"], ["Alt-n", "+ : a tab only the web has"], ["Alt-q", "? ASK about the tab on screen"],
                ["Alt-m", "◉ MIC into the pane on screen"], ["Esc", "back to the tabs, on a phone"], ["?", "these keys"]];
  function keyList() {
    const d = el("dialog", "ask");
    const s = section("KEYS", "when no pane has them", "pane");
    const t = el("table", "keylist");
    for (const [k, w] of KEYS) { const tr = el("tr"); tr.append(el("td", "key", k), el("td", "", w)); t.append(tr); }
    const ok = el("button", "go", "OK"); ok.type = "button";
    const row = el("div", "choices"); row.append(ok);
    s.append(t, el("p", "mute small", "A pane you clicked or tapped takes every key, these too: click outside it first."), row);
    d.append(s);
    const end = () => { d.close(); d.remove(); };
    ok.addEventListener("click", end);
    d.addEventListener("close", () => d.remove());
    document.body.append(d); d.showModal(); ok.focus();
  }
  document.addEventListener("keydown", (e) => {       // the deck's keys, when no pane and no field has them
    if (!state || e.defaultPrevented || e.isComposing || document.querySelector("dialog[open]") || document.body.classList.contains("out")) return;
    const a = document.activeElement;
    if (a && (a.classList.contains("sink") || busy(a, null))) return;
    const k = e.key, tabs = state.tabs;
    let did = true;
    if ((e.ctrlKey || e.metaKey) && !e.altKey && (k === "k" || k === "K")) openPalette();
    else if (e.altKey && !e.ctrlKey && !e.metaKey && /^Digit[1-9]$/.test(e.code)) {
      const t = tabs[+e.code.slice(5) - 1];
      if (t) location.hash = "#" + encodeURIComponent(t.name); else did = false;
    } else if (e.altKey && !e.ctrlKey && (k === "ArrowLeft" || k === "ArrowRight")) {
      const names = (labOn() ? [LAB] : []).concat(tabs.map((t) => t.name)), c = current();
      const i = names.indexOf(c ? c.name : ""), n = names[(i + (k === "ArrowLeft" ? -1 : 1) + names.length) % names.length];
      if (n != null) location.hash = "#" + encodeURIComponent(n);
    } else if (e.altKey && !e.ctrlKey && e.code === "KeyN" && canType) addTab();
    else if (e.altKey && !e.ctrlKey && e.code === "KeyQ" && !$("ask-btn").hidden) askBox();
    else if (e.altKey && !e.ctrlKey && e.code === "KeyM" && !$("mic").hidden) mic();
    else if (k === "?" && !e.ctrlKey && !e.altKey && !e.metaKey && !fv) keyList();
    else if (k === "Escape" && narrow() && wanted()) location.hash = "";
    else did = false;
    if (did) { e.preventDefault(); e.stopPropagation(); }
  });

  // ── powering on (#186): the terminal's splash (#47), once a browser session;
  // a CRT sweep when the tab changes. Reduced motion, or paper, turns both off.
  let lastTab = null, lastSub = "", shifting = false;     // what render() showed last; a transition (#200) under way
  function still() { return window.matchMedia("(prefers-reduced-motion: reduce)").matches; }
  const GLYPHS = {P: ["█▀█", "█▀▀", "▀  "], H: ["█ █", "█▀█", "▀ ▀"], O: ["█▀█", "█ █", "▀▀▀"],
                  S: ["█▀▀", "▀▀█", "▀▀▀"], R: ["█▀█", "█▀▄", "▀ ▀"]};
  function boot() {
    let seen = true;
    try { seen = !!sessionStorage.getItem("phosphor-booted"); sessionStorage.setItem("phosphor-booted", "1"); } catch (_) {}
    if (seen || still() || document.body.classList.contains("paper")) return;
    const b = $("boot");
    b.querySelector(".logo").textContent = [0, 1, 2].map((r) => [..."PHOSPHOR"].map((c) => GLYPHS[c][r]).join(" ")).join("\n");
    const bits = [state.session || "deck"];
    if (state.version) bits.push("v" + state.version);
    bits.push(state.tabs.length + " tabs");
    if (state.fleet && state.fleet.total) bits.push(state.fleet.ok + "/" + state.fleet.total + " up");
    b.querySelector(".bootline").textContent = bits.join(" · ");
    b.hidden = false;
    let done = false;
    const end = () => {
      if (done) return;
      done = true; b.hidden = true;
      window.removeEventListener("keydown", skip, true);
    };
    const skip = (e) => { e.preventDefault(); e.stopPropagation(); end(); };   // the key that skips goes nowhere else
    window.addEventListener("keydown", skip, true);
    b.addEventListener("pointerdown", end, {once: true});
    setTimeout(end, 1500);
  }
  function sweep() {
    if (still() || document.body.classList.contains("flat")) return;
    restart($("view"), "sweep");
  }
  function restart(v, cls) { v.classList.remove("sweep", "fade", "magnify"); void v.offsetWidth; v.classList.add(cls); }
  $("view").addEventListener("animationend", (e) => {
    if (e.target === $("view")) { $("view").classList.remove("sweep", "fade", "magnify"); $("view").style.transformOrigin = ""; }
  });

  // ── transitions (#200), each in its place: a crossfade when the tab
  // changes with the CRT off (on, the sweep above); a shared element when a
  // tile leads to a tab, its name travelling into the title; magnification
  // when the same tab shows something else (a pane, RAW PANE, AGENTS),
  // grown from the tap; blur under every dialog (face.css). The View
  // Transitions API where the browser has it, a CSS fade where not; none
  // with reduced motion. render() runs at once either way.
  let tapAt = null, sharedFrom = null;
  document.addEventListener("pointerdown", (e) => { tapAt = {x: e.clientX, y: e.clientY, t: Date.now()}; sharedFrom = null; }, true);
  document.addEventListener("click", (e) => {
    const tile = e.target.closest && e.target.closest("a.tile[href^='#']");
    sharedFrom = tile ? (tile.querySelector(".name") || tile) : null;
  }, true);
  function subView() {         // what a tab shows besides its own view; NOTES' filters aren't one
    const s = (location.hash.slice(1).split("/")[1] || "").split("?")[0];
    return ["terminal", "live", "files"].includes(s) ? s : "";
  }
  function crtOn() { return !document.body.classList.contains("flat"); }
  function magnify() {
    const v = $("view"), r = v.getBoundingClientRect(), fresh = tapAt && Date.now() - tapAt.t < 1500;
    v.style.transformOrigin = fresh ? Math.round(tapAt.x - r.left) + "px " + Math.round(tapAt.y - r.top) + "px" : "50% 0";
    restart(v, "magnify");
  }
  function shift(kind, update) {
    const from = sharedFrom; sharedFrom = null;
    if (!kind || still()) return update();
    if (kind === "magnify") { update(); return magnify(); }
    if (!document.startViewTransition) { update(); return restart($("view"), "fade"); }
    if (kind === "shared" && from && from.isConnected) from.style.viewTransitionName = "ph-shared";
    else kind = "fade";
    const t = document.startViewTransition(() => {
      shifting = true;
      try { if (from) from.style.viewTransitionName = ""; update(); }
      finally { shifting = false; }
      if (kind === "shared") $("tab-name").style.viewTransitionName = "ph-shared";
    });
    t.finished.finally(() => { $("tab-name").style.viewTransitionName = ""; });
  }
  function shiftKind() {
    const to = wanted(), sub = subView();
    if (!to || lastTab === null) return null;
    if (to !== lastTab) return sharedFrom ? "shared" : crtOn() ? null : "fade";
    return sub !== lastSub ? "magnify" : null;
  }

  function viewKeyOf(cur) {
    if (cur && cur.kind === "setup") return JSON.stringify([SETUP, wsSub(), canType]);
    const low = drawn(cur || {}) && terminal();
    if (cur && cur.ws && !low && wsSub() !== "live")
      return JSON.stringify([cur.name, "ws", wsSub(), cur.ws_path, cur.panes.map((p) => [p.id, p.prog, p.part]), canType]);
    return !cur ? "" : JSON.stringify([cur.name, cur.kind, low, state.up,
      low ? [cur.panes.map((p) => [p.id, p.prog, p.keeps, p.draws, p.on]), pickTab === cur.name && pick, canType]
        : cur.kind === "lab" ? [state.lab, (state.cards || {}).fleet, Math.floor(Date.now() / 30000)]
        : cur.kind === "deck" ? [cur.views, state.cards, state.fleet, state.panel, state.events] : cur.kind === "notes" ? [nbParams().toString().replace(/(^|&)q=[^&]*/, ""), canType]
        : [cur.panes.map((p) => [p.id, p.prog, p.keeps, p.draws, p.on]), pickTab === cur.name && pick, canType]]);
  }
  window.addEventListener("hashchange", () => shift(shiftKind(), () => render(true)));
  setInterval(() => { const c = state && current(); if (c && c.kind === "lab") render(); }, 30000);   // its idle times
  setInterval(() => { if (!document.hidden && document.querySelector(".sparks")) wantHist(); }, 60000);   // the fleet's day
  window.addEventListener("resize", () => { if (pane && pane.term && pane.term.cols) fit(pane.term, pane.term.cols); });

  // ── logging in: zellij's own login, Remember me on ──────────
  function out(why) {
    if (events) { events.close(); events = null; }
    stopPane();
    // every viewer's timer too: logged out, they only fetch 401s (#203)
    stopSetup(); stopSys(); stopFiles(); stopWs(); stopDisc();
    document.body.classList.add("out");
    $("login").hidden = false;
    $("login-why").textContent = why || "";
    $("token").focus();
  }
  $("login").addEventListener("submit", async (e) => {
    e.preventDefault();
    $("login-why").textContent = "";
    try {
      const r = await fetch("/command/login", {method: "POST", headers: {"Content-Type": "application/json"},
        body: JSON.stringify({auth_token: $("token").value.trim(), remember_me: true}), credentials: "same-origin"});
      if (!r.ok) throw new Error(r.status === 401 ? "that token isn't one the deck knows" : "the deck said " + r.status);
      $("token").value = "";
      start();
    } catch (err) {
      $("login-why").textContent = err.message.includes("token") || err.message.includes("deck") ? err.message : "the deck isn't answering";
    }
  });

  async function start() {
    let r;
    try { r = await fetch("/face/api/state", {credentials: "same-origin"}); }
    catch (_) { setTimeout(start, 5000); return; }
    if (r.status === 401) { out(); return; }
    if (!r.ok) { setTimeout(start, 5000); return; }
    state = await r.json();
    try { canType = !!(await (await fetch("/face/api/me", {credentials: "same-origin"})).json()).types; }
    catch (_) { canType = false; }
    document.body.classList.remove("out");
    $("login").hidden = true;
    render(true);
    boot();
    bellState();
    notices();
    if (events) events.close();
    events = new EventSource("/face/api/events");
    events.addEventListener("state", (e) => { state = JSON.parse(e.data); render(); notices(); });
    events.onerror = () => {
      if (events && events.readyState === 2) { events = null; setTimeout(start, 3000); }
    };
  }
  start();
})();
