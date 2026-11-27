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
  function sheet(open) { if (!fp) return; fp.classList.toggle("open", open); if (bg) bg.classList.toggle("open", open); if (ft) ft.setAttribute("aria-expanded", String(open)); }
  if (ft && fp) {
    ft.addEventListener("click", function () { sheet(!fp.classList.contains("open")); });
    if (bg) bg.addEventListener("click", function () { sheet(false); });
    document.addEventListener("keydown", function (e) { if (e.key === "Escape") sheet(false); });
    var done = document.getElementById("filters-done");
    if (done) done.addEventListener("click", function () { sheet(false); });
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
