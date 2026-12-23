(function () {
  const { apiFetch, showAlert, escapeHtml, formatDate, scoreBadgeClass } = window.IntelliView;

  async function loadHistory() {
    const role = document.getElementById("filterRole").value;
    const category = document.getElementById("filterCategory").value;
    const status = document.getElementById("filterStatus").value;

    const params = new URLSearchParams();
    if (role) params.set("role", role);
    if (category) params.set("category", category);
    if (status) params.set("status", status);

    const tbody = document.getElementById("historyTableBody");
    try {
      const data = await apiFetch(`/api/interview/history?${params.toString()}`);
      const list = data.interviews || [];
      if (!list.length) {
        tbody.innerHTML = `<tr><td colspan="8" class="text-center text-secondary py-4">No interviews match the selected filters.</td></tr>`;
        return;
      }

      tbody.innerHTML = list
        .map((iv) => {
          const modeSlug = iv.interview_mode === "Voice-Based Interview" ? "voice" : "text";
          let action = "";
          if (iv.has_report) {
            action = `<a href="/report/${iv.id}" class="btn btn-iv-primary btn-sm">View Report</a>`;
          } else if (iv.status === "completed") {
            action = `<a href="/interview/${iv.id}/evaluation" class="btn btn-iv-primary btn-sm">Evaluate Now</a>`;
          } else {
            action = `<a href="/interview/${iv.id}/${modeSlug}" class="btn btn-iv-outline btn-sm">Resume</a>`;
          }
          return `
            <tr>
              <td class="small text-secondary">${formatDate(iv.created_at)}</td>
              <td class="fw-semibold">${escapeHtml(iv.job_role)}</td>
              <td>${escapeHtml(iv.interview_type)}</td>
              <td><span class="badge bg-secondary-subtle text-secondary">${escapeHtml(iv.difficulty)}</span></td>
              <td>${iv.answered_count} / ${iv.total_questions}</td>
              <td><span class="badge bg-info-subtle text-info">${escapeHtml(iv.status)}</span></td>
              <td><span class="badge ${scoreBadgeClass(iv.overall_score)}">${iv.overall_score != null ? iv.overall_score + "%" : "—"}</span></td>
              <td class="text-end">${action}</td>
            </tr>`;
        })
        .join("");
    } catch (err) {
      showAlert("historyAlert", err.message);
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    ["filterRole", "filterCategory", "filterStatus"].forEach((id) => {
      document.getElementById(id).addEventListener("change", loadHistory);
    });
    loadHistory();
  });
})();
