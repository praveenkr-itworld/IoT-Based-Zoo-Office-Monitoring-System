document.addEventListener("DOMContentLoaded", () => {
  const chartElement = document.getElementById("trendChart");
  const chartDataElement = document.getElementById("chart-data");

  let initialRows = [];
  try {
    initialRows = JSON.parse(chartDataElement?.textContent || "[]");
  } catch (error) {
    console.error("Unable to read chart data", error);
  }

  let trendChart = null;

  if (chartElement && typeof Chart !== "undefined") {
    trendChart = new Chart(chartElement, {
      type: "line",
      data: {
        labels: initialRows.map(row => (row.recorded_at || "").slice(11, 19)),
        datasets: [
          {
            label: "Temperature °C",
            data: initialRows.map(row => row.temperature),
            borderColor: "#a47cdd",
            backgroundColor: "rgba(164,124,221,.12)",
            fill: true,
            tension: .35,
            pointRadius: 2,
            spanGaps: true
          },
          {
            label: "Humidity %",
            data: initialRows.map(row => row.humidity),
            borderColor: "#65a9d5",
            backgroundColor: "rgba(101,169,213,.06)",
            fill: false,
            tension: .35,
            pointRadius: 2,
            spanGaps: true
          }
        ]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { intersect: false, mode: "index" },
        plugins: {
          legend: { display: false }
        },
        scales: {
          x: {
            grid: { display: false },
            ticks: { color: "#9288a5", maxTicksLimit: 7 }
          },
          y: {
            grid: { color: "rgba(150,130,190,.12)" },
            ticks: { color: "#9288a5" }
          }
        }
      }
    });
  }

  const setText = (id, value) => {
    const element = document.getElementById(id);
    if (element) element.textContent = value;
  };

  const setBar = (id, value, maximum) => {
    const element = document.getElementById(id);
    if (element) {
      const percentage = Number.isFinite(Number(value))
        ? Math.max(0, Math.min(100, Number(value) / maximum * 100))
        : 0;
      element.style.width = percentage + "%";
    }
  };

  async function refreshDashboard() {
    try {
      const response = await fetch("/api/dashboard-data", {
        headers: { "Accept": "application/json" },
        cache: "no-store"
      });

      if (!response.ok) throw new Error("Dashboard API returned " + response.status);

      const data = await response.json();
      const latest = data.latest;

      const dot = document.getElementById("connectionDot");
      const connectionText = document.getElementById("connectionText");
      const deviceStatus = document.getElementById("deviceStatus");

      if (dot) dot.className = "connection-dot " + (data.online ? "connected" : "disconnected");

      setText("connectionText", data.online ? "ESP32 Connected" : "ESP32 Offline");
      setText("deviceStatus", data.online ? "ONLINE" : "OFFLINE");

      if (deviceStatus) {
        deviceStatus.className = "live-status " + (data.online ? "is-online" : "is-offline");
      }

      if (latest) {
        const temp = latest.temperature;
        const humidity = latest.humidity;
        const distance = latest.distance;

        setText("temperatureValue",
          temp !== null && temp !== undefined ? Number(temp).toFixed(1) : "Waiting");
        setText("humidityValue",
          humidity !== null && humidity !== undefined ? Number(humidity).toFixed(1) : "Waiting");
        setText("distanceValue",
          distance !== null && distance !== undefined ? Number(distance).toFixed(1) : "Waiting");

        setBar("temperatureBar", temp, 50);
        setBar("humidityBar", humidity, 100);

        if (latest.presence === 1 || latest.presence === true) {
          setText("presenceValue", "Presence detected");
        } else if (latest.presence === 0 || latest.presence === false) {
          setText("presenceValue", "No presence detected");
        } else {
          setText("presenceValue", "Waiting for presence data");
        }

        const relayState = latest.light_state || (data.light && data.light.state) || "—";
        setText("lightValue", relayState);
        setText("lightDescription",
          relayState === "—" ? "No relay state received" : "Latest reported relay state");

        setText("lastUpdated", "Last reading: " + latest.recorded_at);
      } else {
        setText("temperatureValue", "Waiting");
        setText("humidityValue", "Waiting");
        setText("distanceValue", "Waiting");
        setText("presenceValue", "Waiting for presence data");
        setText("lightValue", "—");
        setText("lastUpdated", "No readings received yet");
      }

      setText("peopleValue",
        data.people_count !== null && data.people_count !== undefined
          ? data.people_count : "—");
      setText("alertValue", data.alert_count ?? 0);

      if (trendChart && Array.isArray(data.readings)) {
        trendChart.data.labels = data.readings.map(
          row => (row.recorded_at || "").slice(11, 19)
        );
        trendChart.data.datasets[0].data = data.readings.map(row => row.temperature);
        trendChart.data.datasets[1].data = data.readings.map(row => row.humidity);
        trendChart.update("none");
      }

    } catch (error) {
      console.error("Live dashboard update failed:", error);
      setText("connectionText", "Dashboard API unavailable");
    }
  }

  if (document.getElementById("trendChart")) {
    refreshDashboard();
    setInterval(refreshDashboard, 5000);
  }
});
