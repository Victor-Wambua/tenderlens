(function () {
  "use strict";
  // theme
  var root = document.documentElement;
  try { var t = localStorage.getItem("tl-theme"); if (t === "light" || t === "dark") root.setAttribute("data-theme", t); } catch (e) { /* storage blocked */ }
  var tb = document.getElementById("theme-btn");
  if (tb) tb.addEventListener("click", function () {
    var dark = root.getAttribute("data-theme") === "dark" ||
      (!root.getAttribute("data-theme") && window.matchMedia("(prefers-color-scheme: dark)").matches);
    var next = dark ? "light" : "dark";
    root.setAttribute("data-theme", next);
    try { localStorage.setItem("tl-theme", next); } catch (e) { /* ignore */ }
    tb.setAttribute("aria-pressed", String(next === "dark"));
  });
  // filter sheet (tablet/phone)
  var ft = document.getElementById("filter-toggle"), fp = document.getElementById("filters"), bg = document.getElementById("sheet-bg");
  var FOCUSABLE = "a[href],button:not([disabled]),input:not([disabled]):not([type=hidden]),select:not([disabled]),textarea:not([disabled]),[tabindex]:not([tabindex='-1'])";
  function sheet(open) {
    if (!fp) return;
    var was = fp.classList.contains("open");
    fp.classList.toggle("open", open); if (bg) bg.classList.toggle("open", open); if (ft) ft.setAttribute("aria-expanded", String(open));
    if (open && !was) {
      fp.setAttribute("role", "dialog"); fp.setAttribute("aria-modal", "true");
      var first = fp.querySelector(FOCUSABLE); if (first) first.focus();
    } else if (!open && was) {
      fp.removeAttribute("role"); fp.removeAttribute("aria-modal");
      if (ft && ft.offsetParent !== null) ft.focus();
    }
  }
  if (ft && fp) {
    ft.addEventListener("click", function () { sheet(!fp.classList.contains("open")); });
    if (bg) bg.addEventListener("click", function () { sheet(false); });
    document.addEventListener("keydown", function (e) {
      if (!fp.classList.contains("open")) return;
      if (e.key === "Escape") { sheet(false); return; }
      if (e.key === "Tab") {   // keep Tab inside the open sheet
        var items = Array.prototype.filter.call(fp.querySelectorAll(FOCUSABLE), function (n) { return n.offsetParent !== null; });
        if (!items.length) return;
        var a = items[0], z = items[items.length - 1];
        if (e.shiftKey && document.activeElement === a) { e.preventDefault(); z.focus(); }
        else if (!e.shiftKey && document.activeElement === z) { e.preventDefault(); a.focus(); }
        else if (!fp.contains(document.activeElement)) { e.preventDefault(); a.focus(); }
      }
    });
    var done = document.getElementById("filters-done");
    if (done) done.addEventListener("click", function () { sheet(false); });
  }
  // menu: close on Escape (focus returns to its button) and when focus or a click leaves it
  var mn = document.getElementById("more-nav");
  if (mn) {
    document.addEventListener("keydown", function (e) { if (e.key === "Escape" && mn.open) { mn.open = false; mn.querySelector("summary").focus(); } });
    document.addEventListener("click", function (e) { if (mn.open && !mn.contains(e.target)) mn.open = false; });
  }
  // dialogs
  document.querySelectorAll("[data-open-dialog]").forEach(function (b) {
    b.addEventListener("click", function () { var d = document.getElementById(b.getAttribute("data-open-dialog")); if (d && d.showModal) d.showModal(); });
  });
  document.querySelectorAll("[data-close-dialog]").forEach(function (b) {
    b.addEventListener("click", function () { var d = b.closest("dialog"); if (d) d.close(); });
  });
  // confirm destructive forms
  document.querySelectorAll("form[data-confirm]").forEach(function (f) {
    f.addEventListener("submit", function (e) { if (!window.confirm(f.getAttribute("data-confirm"))) e.preventDefault(); });
  });
  // wide tables scroll inside their wrapper: make that region keyboard-reachable and named
  function scrollRegions() {
    document.querySelectorAll(".tbl-wrap").forEach(function (w) {
      var scrolls = w.scrollWidth > w.clientWidth + 1;
      if (scrolls) {
        w.setAttribute("tabindex", "0"); w.setAttribute("role", "region");
        if (!w.getAttribute("aria-label")) {
          var cap = w.querySelector("caption"), h = w.previousElementSibling;
          var name = cap ? cap.textContent : (h && /^H[1-6]$/.test(h.tagName) ? h.textContent : "Data table");
          w.setAttribute("aria-label", name.trim() + " (scrolls sideways)");
        }
      } else if (w.getAttribute("role") === "region") { w.removeAttribute("tabindex"); w.removeAttribute("role"); w.removeAttribute("aria-label"); }
    });
  }
  scrollRegions(); window.addEventListener("resize", scrollRegions);
  // select-all in result table
  var all = document.getElementById("select-all");
  if (all) all.addEventListener("change", function () { document.querySelectorAll("input[name=ids]").forEach(function (c) { c.checked = all.checked; }); });
  // leaflet map (vendored; tiles only when a provider is configured)
  var mapEl = document.getElementById("leaflet-map");
  if (mapEl && window.L) {
    var pts = JSON.parse(mapEl.getAttribute("data-points") || "[]");
    var map = L.map(mapEl, { zoomControl: true, attributionControl: true }).setView([0.2, 37.9], 6);
    var tile = mapEl.getAttribute("data-tile");
    if (tile) L.tileLayer(tile, { maxZoom: 18, attribution: mapEl.getAttribute("data-attr") || "" }).addTo(map);
    else map.attributionControl.setPrefix("Leaflet"); map.attributionControl.addAttribution("No base map: third-party tiles are disabled by default");
    var group = [];
    pts.forEach(function (p) {
      var mk = L.circleMarker([p.lat, p.lon], { radius: 9, color: "#0B5A52", weight: 3, fillColor: "#ffffff", fillOpacity: 1 }).addTo(map);
      mk.bindPopup("<a href='" + p.url + "'>" + p.name.replace(/[<>&"']/g, "") + "</a><br>" + p.status.replace(/[<>&"']/g, ""));
      group.push([p.lat, p.lon]);
    });
    if (group.length) map.fitBounds(group, { padding: [30, 30], maxZoom: 9 });
  }
})();
