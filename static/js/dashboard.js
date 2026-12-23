(function () {
  const { apiFetch, showAlert, escapeHtml, formatDate, scoreBadgeClass } = window.IntelliView;
  let trendChart = null;

  async function loadDashboard() {
    try {
      const data = await apiFetch("/api/dashboard");
      const stats = data.stats || {};

      document.getElementById("statTotalInterviews").textContent = stats.total_interviews ?? 0;
      document.getElementById("statEvaluatedCount").textContent = stats.evaluated_interviews ?? 0;
      document.getElementById("statAvgScore").textContent = stats.average_score != null ? `${stats.average_score}%` : "—";
      document.getElementById("statBestScore").textContent = stats.best_score != null ? `${stats.best_score}%` : "—";

      if ((stats.total_interviews || 0) === 0) {
        document.getElementById("dashEmptyState").classList.remove("d-none");
      }

      renderTrendChart(data.score_trend || []);
      renderRecommendedSkills(data.recommended_skills || []);
      renderRecentHistory(data.recent_interviews || []);
    } catch (err) {
      showAlert("dashboardAlert", err.message);
    }
  }

  function renderTrendChart(trend) {
    const canvas = document.getElementById("scoreTrendChart");
    const emptyMsg = document.getElementById("trendEmptyMsg");
    if (!trend.length) {
      canvas.parentElement.classList.add("d-none");
      emptyMsg.classList.remove("d-none");
      return;
    }

    canvas.parentElement.classList.remove("d-none");
    emptyMsg.classList.add("d-none");

    if (trendChart) trendChart.destroy();
    trendChart = new Chart(canvas, {
      type: "line",
      data: {
        labels: trend.map((t) => t.label),
        datasets: [
          {
            label: "Overall Score (%)",
            data: trend.map((t) => t.score),
            borderColor: "#4f46e5",
            backgroundColor: "rgba(79, 70, 229, 0.14)",
            borderWidth: 3,
            fill: true,
            tension: 0.35,
            pointRadius: 5,
            pointBackgroundColor: "#7c3aed",
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: {
          y: { min: 0, max: 100, ticks: { callback: (v) => v + "%" } },
        },
        plugins: {
          legend: { display: false },
        },
      },
    });
  }

  function renderRecommendedSkills(skills) {
    const container = document.getElementById("recommendedSkillsList");
    if (!skills.length) {
      container.innerHTML = `
        <div class="text-secondary small">
          No skill gaps identified yet. Complete an evaluated interview or upload your resume to receive evidence-based skill recommendations.
        </div>`;
      return;
    }
    container.innerHTML = skills
      .map((item) => {
        const badgeCls =
          item.status === "Needs Improvement"
            ? "bg-danger-subtle text-danger"
            : item.status === "Average"
            ? "bg-warning-subtle text-warning"
            : "bg-primary-subtle text-primary";
        return `
          <div class="p-3 rounded-3 border" style="background: var(--iv-surface-alt);">
            <div class="d-flex justify-content-between align-items-center mb-1">
              <span class="fw-semibold">${escapeHtml(item.skill)}</span>
              <span class="badge ${badgeCls}">${escapeHtml(item.status)}</span>
            </div>
            <div class="small text-secondary">${escapeHtml(item.evidence)}</div>
          </div>`;
      })
      .join("");
  }

  function renderRecentHistory(items) {
    const tbody = document.getElementById("recentHistoryBody");
    if (!items.length) {
      tbody.innerHTML = `<tr><td colspan="7" class="text-center text-secondary py-4">No interviews started yet.</td></tr>`;
      return;
    }
    tbody.innerHTML = items
      .map((iv) => {
        const modeSlug = iv.interview_mode === "Voice-Based Interview" ? "voice" : "text";
        let actionHtml = "";
        if (iv.has_report) {
          actionHtml = `<a href="/report/${iv.id}" class="btn btn-iv-outline btn-sm">View Report</a>`;
        } else if (iv.status === "completed") {
          actionHtml = `<a href="/interview/${iv.id}/evaluation" class="btn btn-iv-primary btn-sm">Evaluate</a>`;
        } else {
          actionHtml = `<a href="/interview/${iv.id}/${modeSlug}" class="btn btn-iv-outline btn-sm">Continue</a>`;
        }
        const scoreText = iv.overall_score != null ? `${iv.overall_score}%` : iv.status;
        return `
          <tr>
            <td class="small text-secondary">${formatDate(iv.created_at)}</td>
            <td class="fw-semibold">${escapeHtml(iv.job_role)}</td>
            <td>${escapeHtml(iv.interview_type)}</td>
            <td><span class="badge bg-secondary-subtle text-secondary">${escapeHtml(iv.difficulty)}</span></td>
            <td class="small">${escapeHtml(iv.interview_mode)}</td>
            <td><span class="badge ${scoreBadgeClass(iv.overall_score)}">${escapeHtml(scoreText)}</span></td>
            <td class="text-end">${actionHtml}</td>
          </tr>`;
      })
      .join("");
  }

  document.addEventListener("DOMContentLoaded", loadDashboard);
})();
