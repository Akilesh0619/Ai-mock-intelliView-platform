(function () {
  const { apiFetch, showAlert, hideAlert } = window.IntelliView;

  document.addEventListener("DOMContentLoaded", function () {
    const form = document.getElementById("interviewSetupForm");
    if (!form) return;

    const micCheckPanel = document.getElementById("setupMicCheckPanel");
    const modeRadios = document.querySelectorAll('input[name="interviewMode"]');

    function syncMicCheckVisibility() {
      const checked = document.querySelector('input[name="interviewMode"]:checked');
      const isVoice = checked && checked.value === "Voice-Based Interview";
      if (micCheckPanel) {
        micCheckPanel.classList.toggle("d-none", !isVoice);
      }
      if (!isVoice && window.IntelliView.MicCheck) {
        window.IntelliView.MicCheck.stop(true);
      }
    }

    modeRadios.forEach((radio) => {
      radio.addEventListener("change", syncMicCheckVisibility);
    });
    syncMicCheckVisibility();

    form.addEventListener("submit", async function (e) {
      e.preventDefault();
      hideAlert("setupAlert");
      if (window.IntelliView.MicCheck) {
        window.IntelliView.MicCheck.stop(true);
      }

      const jobRole = document.getElementById("setupRole").value;
      const interviewType = document.getElementById("setupCategory").value;
      const difficulty = document.getElementById("setupDifficulty").value;
      const totalQuestions = parseInt(document.getElementById("setupCount").value, 10);
      const modeEl = document.querySelector('input[name="interviewMode"]:checked');
      const interviewMode = modeEl ? modeEl.value : "Text-Based Interview";
      const resumeId = document.getElementById("setupResume").value || null;

      const btn = document.getElementById("startInterviewBtn");
      btn.disabled = true;
      btn.innerHTML = `<span class="spinner-border spinner-border-sm me-2"></span>Creating Session...`;

      try {
        const res = await apiFetch("/api/interview/create", {
          method: "POST",
          body: JSON.stringify({
            job_role: jobRole,
            interview_type: interviewType,
            difficulty,
            interview_mode: interviewMode,
            total_questions: totalQuestions,
            resume_id: resumeId ? parseInt(resumeId, 10) : null,
          }),
        });
        window.location.href = res.redirect_url;
      } catch (err) {
        showAlert("setupAlert", err.message);
        btn.disabled = false;
        btn.innerHTML = `<i class="bi bi-stars me-1"></i> Generate Questions &amp; Start`;
      }
    });
  });
})();
