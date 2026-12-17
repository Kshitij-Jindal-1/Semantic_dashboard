(function () {
  var node = document.getElementById("chart-data");
  if (!node || !window.Chart) return;
  var charts = JSON.parse(node.textContent || "[]");
  charts.forEach(function (spec) {
    var canvas = document.getElementById(spec.canvas);
    if (!canvas) return;
    new window.Chart(canvas, {
      type: spec.type,
      data: {
        labels: spec.labels,
        datasets: [{
          label: spec.title,
          data: spec.values,
          borderColor: "#0c5f5b",
          backgroundColor: "rgba(12, 95, 91, 0.2)",
          tension: 0.25
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: {
          y: {
            beginAtZero: true,
            ticks: {
              callback: function (value) {
                return spec.percent ? value + "%" : value;
              }
            }
          }
        }
      }
    });
  });
})();
