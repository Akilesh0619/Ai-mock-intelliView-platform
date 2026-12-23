(function () {
  const { apiFetch, showAlert, escapeHtml, formatDate, scoreBadgeClass } = window.IntelliView;
  const interviewId = parseInt(document.getElementById("reportConfig").dataset.interviewId, 10);

  async function loadReport() {
    try {
      const data = await apiFetch(`/api/interview/report/${interviewId}`);
      document.getElementById("reportLoading").classList.add("d-none");
      document.getElementById("reportContent").classList.remove("d-none");

      const rep = data.report;
      const iv = data.interview;
      const dims = rep.dimension_scores || {};
      const recs = rep.recommendations || {};

      document.getElementById("repOverallScore").textContent = `${rep.overall_score}%`;
      document.getElementById("repDate").textContent = formatDate(iv.created_at);
      document.getElementById("repSummaryFeedback").textContent =
        recs.summary_feedback || "Detailed AI evaluation completed across all submitted responses.";

      renderList("repStrengths", rep.strengths, "No specific strengths noted.");
      renderList("repWeaknesses", rep.weaknesses, "No major weaknesses noted.");

      const topicsEl = document.getElementById("repTopics");
      const topics = recs.topics_to_study || [];
      topicsEl.innerHTML = topics.length
        ? topics.map((t) => `<span class="badge bg-primary-subtle text-primary px-3 py-2">${escapeHtml(t)}</span>`).join("")
        : `<span class="text-secondary small">No extra study topics flagged.</span>`;

      renderSkillGaps(recs.skill_gap_analysis || []);
      renderCharts(dims, data.question_evaluations || []);
      renderQuestionBreakdown(data.question_evaluations || []);
    } catch (err) {
      document.getElementById("reportLoading").classList.add("d-none");
      showAlert("reportAlert", err.message);
    }
  }

  function renderList(elId, items, emptyText) {
    const el = document.getElementById(elId);
    if (!items || !items.length) {
      el.innerHTML = `<li class="text-secondary">${escapeHtml(emptyText)}</li>`;
      return;
    }
    el.innerHTML = items.map((x) => `<li class="mb-2">${escapeHtml(x)}</li>`).join("");
  }

  function renderSkillGaps(gaps) {
    const tbody = document.getElementById("repSkillGapBody");
    if (!gaps.length) {
      tbody.innerHTML = `<tr><td colspan="3" class="text-secondary small py-3">No specific skill gaps recorded for this session.</td></tr>`;
      return;
    }
    tbody.innerHTML = gaps
      .map((g) => {
        const cls =
          g.status === "Good"
            ? "bg-success-subtle text-success"
            : g.status === "Average"
            ? "bg-warning-subtle text-warning"
            : "bg-danger-subtle text-danger";
        return `
          <tr>
            <td class="fw-semibold">${escapeHtml(g.skill)}</td>
            <td><span class="badge ${cls}">${escapeHtml(g.status)}</span></td>
            <td class="small text-secondary">${escapeHtml(g.evidence)}</td>
          </tr>`;
      })
      .join("");
  }

  function renderCharts(dims, qEvals) {
    new Chart(document.getElementById("criteriaRadarChart"), {
      type: "radar",
      data: {
        labels: ["Technical Accuracy", "Relevance", "Completeness", "Clarity", "Problem-Solving"],
        datasets: [
          {
            label: "Score",
            data: [
              dims.technical_accuracy || 0,
              dims.relevance || 0,
              dims.completeness || 0,
              dims.clarity || 0,
              dims.problem_solving || 0,
            ],
            backgroundColor: "rgba(79, 70, 229, 0.2)",
            borderColor: "#4f46e5",
            pointBackgroundColor: "#7c3aed",
            borderWidth: 2,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: { r: { min: 0, max: 100 } },
        plugins: { legend: { display: false } },
      },
    });

    new Chart(document.getElementById("questionBarChart"), {
      type: "bar",
      data: {
        labels: qEvals.map((item, idx) => `Q${idx + 1}`),
        datasets: [
          {
            label: "Question Score",
            data: qEvals.map((item) => (item.answer ? item.answer.evaluation_score || 0 : 0)),
            backgroundColor: "#4f46e5",
            borderRadius: 8,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: { y: { min: 0, max: 100 } },
        plugins: { legend: { display: false } },
      },
    });
  }

  function renderQuestionBreakdown(qEvals) {
    const container = document.getElementById("repQuestionsList");
    container.innerHTML = qEvals
      .map((item, idx) => {
        const q = item.question;
        const a = item.answer;
        const fb = (a && a.feedback) || {};
        const score = a ? a.evaluation_score : null;
        const criteria = fb.criteria_scores || {};

        return `
          <div class="p-4 rounded-3 border" style="background: var(--iv-surface-alt);">
            <div class="d-flex flex-wrap justify-content-between align-items-start gap-2 mb-2">
              <div class="fw-bold">Q${idx + 1}. ${escapeHtml(q.question_text)}</div>
              <span class="badge ${scoreBadgeClass(score)} fs-6">${score != null ? score + "%" : "Unanswered"}</span>
            </div>
            <div class="mb-3">
              <div class="small fw-semibold text-secondary mb-1">Your Answer:</div>
              <div class="p-3 rounded-3 border small" style="background: var(--iv-surface); white-space: pre-wrap;">${escapeHtml(a ? a.user_answer : "No answer submitted.")}</div>
            </div>
            <div class="d-flex flex-wrap gap-2 mb-3 small">
              <span class="badge bg-secondary-subtle text-secondary">Accuracy: ${criteria.technical_accuracy ?? "—"}</span>
              <span class="badge bg-secondary-subtle text-secondary">Relevance: ${criteria.relevance ?? "—"}</span>
              <span class="badge bg-secondary-subtle text-secondary">Completeness: ${criteria.completeness ?? "—"}</span>
              <span class="badge bg-secondary-subtle text-secondary">Clarity: ${criteria.clarity ?? "—"}</span>
              <span class="badge bg-secondary-subtle text-secondary">Problem Solving: ${criteria.problem_solving ?? "—"}</span>
            </div>
            <div class="row g-3 small">
              <div class="col-md-6">
                <div class="fw-semibold text-success mb-1">Strengths</div>
                <ul class="ps-3 mb-2">${(fb.strengths || ["—"]).map((s) => `<li>${escapeHtml(s)}</li>`).join("")}</ul>
                <div class="fw-semibold text-danger mb-1">Weaknesses</div>
                <ul class="ps-3 mb-0">${(fb.weaknesses || ["—"]).map((w) => `<li>${escapeHtml(w)}</li>`).join("")}</ul>
              </div>
              <div class="col-md-6">
                <div class="fw-semibold text-warning mb-1">Missing Concepts</div>
                <ul class="ps-3 mb-2">${(fb.missing_concepts || ["None"]).map((m) => `<li>${escapeHtml(m)}</li>`).join("")}</ul>
                <div class="fw-semibold text-primary mb-1">Suggested Improvements</div>
                <ul class="ps-3 mb-0">${(fb.suggested_improvements || ["—"]).map((imp) => `<li>${escapeHtml(imp)}</li>`).join("")}</ul>
              </div>
            </div>
            ${
              fb.stronger_answer_example
                ? `<div class="mt-3 p-3 rounded-3 border small" style="background: var(--iv-surface);">
                     <div class="fw-semibold text-primary mb-1"><i class="bi bi-lightbulb-fill me-1"></i> Example of a Stronger Answer</div>
                     <div>${escapeHtml(fb.stronger_answer_example)}</div>
                   </div>`
                : ""
            }
          </div>`;
      })
      .join("");
  }

  document.addEventListener("DOMContentLoaded", loadReport);
})();
