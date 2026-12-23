(function () {
  const { apiFetch } = window.IntelliView;
  const interviewId = parseInt(document.getElementById("evalConfig").dataset.interviewId, 10);
  let isEvaluating = false;

  async function runEvaluation() {
    if (isEvaluating) return;
    isEvaluating = true;

    const loadingEl = document.getElementById("evalLoadingState");
    const errEl = document.getElementById("evalErrorState");
    const errMsg = document.getElementById("evalErrorMessage");
    const retryBtn = document.getElementById("retryEvalBtn");

    loadingEl.classList.remove("d-none");
    errEl.classList.add("d-none");
    if (retryBtn) retryBtn.disabled = true;

    try {
      const res = await apiFetch(`/api/interview/${interviewId}/evaluate`, {
        method: "POST",
        body: JSON.stringify({}),
      });
      window.location.href = res.redirect_url || `/report/${interviewId}`;
    } catch (err) {
      loadingEl.classList.add("d-none");
      errEl.classList.remove("d-none");
      errMsg.textContent = err.message || "Unexpected error during AI evaluation. Your answers are safely saved—please retry.";
    } finally {
      isEvaluating = false;
      if (retryBtn) retryBtn.disabled = false;
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    document.getElementById("retryEvalBtn").addEventListener("click", runEvaluation);
    runEvaluation();
  });
})();
