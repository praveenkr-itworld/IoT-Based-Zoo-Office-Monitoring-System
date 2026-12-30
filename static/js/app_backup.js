document.addEventListener("DOMContentLoaded", () => {
  const canvas = document.getElementById("trendChart");
  if (!canvas || typeof Chart === "undefined") return;
  let rows = [];
  try { rows = JSON.parse(document.getElementById("chart-data")?.textContent || "[]"); } catch (_) {}
  const labels = rows.length ? rows.map(r => (r.recorded_at || "").slice(11,16)) : ["No data"];
  const temps = rows.length ? rows.map(r => r.temperature) : [0];
  const humidity = rows.length ? rows.map(r => r.humidity) : [0];
  new Chart(canvas, {
    type: "line",
    data: { labels, datasets: [{ label: "Temperature", data: temps, borderColor: "#e68b50", backgroundColor: "rgba(230,139,80,.12)", fill: true, tension: .38, pointRadius: 2 }, { label: "Humidity", data: humidity, borderColor: "#5898cf", backgroundColor: "transparent", tension: .38, pointRadius: 2 }] },
    options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false } }, scales: { y: { grid: { color: "#edf0f3" }, ticks: { color: "#87909a" } }, x: { grid: { display: false }, ticks: { color: "#87909a", maxTicksLimit: 6 } } } }
  });
});
