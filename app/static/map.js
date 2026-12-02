// LEA map. Progressive enhancement: the search results table works without it.
(function () {
  const el = document.getElementById("map");
  if (!el || typeof L === "undefined") return;
  const map = L.map(el).setView([31.2, -99.3], 6);
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 12,
    attribution: "&copy; OpenStreetMap contributors",
  }).addTo(map);
  const params = new URLSearchParams(window.location.search);
  fetch("/api/leas?" + params.toString())
    .then((r) => r.json())
    .then((leas) => {
      const bounds = [];
      leas.forEach((l) => {
        const marker = L.circleMarker([l.lat, l.lon], {
          radius: 6,
          color: l.type === "charter" ? "#7a4b00" : "#00507a",
        }).addTo(map);
        const a = document.createElement("a");
        a.href = "/lea/" + encodeURIComponent(l.cdn);
        a.textContent = l.name;
        marker.bindPopup(a);
        bounds.push([l.lat, l.lon]);
      });
      if (bounds.length && (params.get("q") || params.get("region"))) map.fitBounds(bounds, { padding: [20, 20] });
    });
})();
