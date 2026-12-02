/* "When the Network Goes Dark" report pages (4.0.1). Everything here enhances static HTML; without it every page
   works: links still go where they point, every section is reachable, and the tables are plain tables. */
(function () {
  "use strict";
  var live = document.querySelector(".live-status");
  function say(msg) {
    if (!live) {
      live = document.createElement("p");
      live.className = "live-status visually-hidden";
      live.setAttribute("role", "status");
      live.setAttribute("aria-live", "polite");
      document.body.appendChild(live);
    }
    live.textContent = "";
    window.setTimeout(function () { live.textContent = msg; }, 50);
  }
  function copy(text) {
    if (navigator.clipboard && window.isSecureContext) return navigator.clipboard.writeText(text);
    var t = document.createElement("textarea");
    t.value = text; document.body.appendChild(t); t.select();
    try { document.execCommand("copy"); } finally { document.body.removeChild(t); }
    return Promise.resolve();
  }

  // Old links: a 4.0.0 anchor that moved to another page is sent there (the story page carries the map).
  var story = document.querySelector("[data-moved]");
  if (story) {
    var moved = {};
    try { moved = JSON.parse(story.getAttribute("data-moved") || "{}"); } catch (e) { moved = {}; }
    var follow = function () {
      var id = decodeURIComponent(location.hash.slice(1));
      if (!id || !moved[id]) return;
      var el = document.getElementById(id);
      if (!el || el.classList.contains("moved")) location.replace(moved[id]);
    };
    follow();
    window.addEventListener("hashchange", follow);
  }

  // Copy-link buttons on findings (without JavaScript they are plain links to the finding).
  document.querySelectorAll(".copy-link").forEach(function (a) {
    a.addEventListener("click", function (ev) {
      ev.preventDefault();
      copy(a.getAttribute("data-copy")).then(function () { say("Link copied"); });
      history.replaceState(null, "", a.getAttribute("href"));
    });
  });
  // Copy buttons for citations (hidden without JavaScript).
  document.querySelectorAll(".copy-cite").forEach(function (b) {
    b.hidden = false;
    b.addEventListener("click", function () {
      var el = document.getElementById(b.getAttribute("data-target"));
      copy(el.textContent.replace(/\s+/g, " ").trim()).then(function () { say("Citation copied"); });
    });
  });

  // A link into a closed section opens it.
  function openTarget() {
    var id = decodeURIComponent(location.hash.slice(1));
    var el = id && document.getElementById(id);
    if (!el) return;
    for (var p = el; p; p = p.parentElement) if (p.tagName === "DETAILS") p.open = true;
    if (el.tagName === "DETAILS") el.open = true;
    el.scrollIntoView();
  }
  openTarget();
  window.addEventListener("hashchange", openTarget);

  // Methods: Expand all / Collapse all.
  var controls = document.querySelector(".expand-controls");
  if (controls) {
    controls.hidden = false;
    var all = function (open) {
      document.querySelectorAll(".report-methods details").forEach(function (d) { d.open = open; });
      say(open ? "All sections expanded" : "All sections collapsed");
    };
    controls.querySelector(".expand-all").addEventListener("click", function () { all(true); });
    controls.querySelector(".collapse-all").addEventListener("click", function () { all(false); });
  }

  // Explore: sortable peak table (buttons in the column headings).
  document.querySelectorAll("table.sortable").forEach(function (table) {
    var ths = table.querySelectorAll("thead th");
    ths.forEach(function (th, col) {
      var b = document.createElement("button");
      b.type = "button"; b.className = "sort-button"; b.textContent = th.textContent;
      th.textContent = ""; th.appendChild(b);
      b.addEventListener("click", function () {
        var desc = th.getAttribute("aria-sort") !== "descending";
        ths.forEach(function (o) { o.removeAttribute("aria-sort"); });
        th.setAttribute("aria-sort", desc ? "descending" : "ascending");
        var rows = Array.prototype.slice.call(table.tBodies[0].rows);
        rows.sort(function (a, c) {
          var x = a.cells[col], y = c.cells[col];
          var vx = x.getAttribute("data-v"), vy = y.getAttribute("data-v");
          var r = (vx !== null && vy !== null) ? (parseFloat(vx) - parseFloat(vy))
            : x.textContent.localeCompare(y.textContent);
          return desc ? -r : r;
        });
        rows.forEach(function (row) { table.tBodies[0].appendChild(row); });
        say("Sorted by " + b.textContent + (desc ? ", highest first" : ", lowest first"));
      });
    });
  });

  // Explore: a filter over the counties-by-state tables (the type-ahead enhancement of the same tables).
  var filter = document.querySelector(".state-filter");
  if (filter) {
    filter.hidden = false;
    var input = filter.querySelector("input");
    input.addEventListener("input", function () {
      var q = input.value.trim().toLowerCase(), shown = 0;
      document.querySelectorAll(".state-table").forEach(function (d) {
        var any = false;
        d.querySelectorAll("tbody tr").forEach(function (tr) {
          var hit = !q || tr.cells[0].textContent.toLowerCase().indexOf(q) >= 0;
          tr.hidden = !hit; if (hit) { any = true; shown++; }
        });
        d.hidden = !any;
        if (q && any) d.open = true;
      });
      say(shown + " counties shown");
    });
  }

  // Print: every collapsed section opens first, and closes again afterwards.
  window.addEventListener("beforeprint", function () {
    document.querySelectorAll(".report details").forEach(function (d) {
      d.setAttribute("data-was", d.open ? "1" : "");
      d.open = true;
    });
  });
  window.addEventListener("afterprint", function () {
    document.querySelectorAll(".report details[data-was]").forEach(function (d) {
      d.open = !!d.getAttribute("data-was");
      d.removeAttribute("data-was");
    });
  });
})();
