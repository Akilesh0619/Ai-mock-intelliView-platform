(function () {
  const { apiFetch, showAlert, hideAlert } = window.IntelliView;

  const cfgEl = document.getElementById("interviewConfig");
  const interviewId = parseInt(cfgEl.dataset.interviewId, 10);
  const secondsPerQuestion = parseInt(cfgEl.dataset.timerSeconds || "120", 10);

  let questions = [];
  let answersByQid = {};
  let currentIndex = 0;
  let timerHandle = null;
  let secondsRemaining = secondsPerQuestion;
  let isSubmitting = false;

  const loadingCard = document.getElementById("questionLoadingCard");
  const workspace = document.getElementById("questionWorkspace");
  const answerBox = document.getElementById("answerTextarea");
  const submitBtn = document.getElementById("submitAnswerBtn");
  const nextBtn = document.getElementById("nextQuestionBtn");

  function formatTimer(sec) {
    const m = Math.floor(sec / 60).toString().padStart(2, "0");
    const s = (sec % 60).toString().padStart(2, "0");
    return `${m}:${s}`;
  }

  function startTimer() {
    clearInterval(timerHandle);
    secondsRemaining = secondsPerQuestion;
    const badge = document.getElementById("timerDisplay");
    const text = document.getElementById("timerText");
    badge.classList.remove("warning", "danger");
    text.textContent = formatTimer(secondsRemaining);

    timerHandle = setInterval(() => {
      if (secondsRemaining > 0) {
        secondsRemaining -= 1;
        text.textContent = formatTimer(secondsRemaining);
        if (secondsRemaining <= 15) {
          badge.classList.add("danger");
          badge.classList.remove("warning");
        } else if (secondsRemaining <= 35) {
          badge.classList.add("warning");
        }
      } else {
        clearInterval(timerHandle);
      }
    }, 1000);
  }

  async function initInterview(retryAi = false) {
    loadingCard.classList.remove("d-none");
    workspace.classList.add("d-none");
    hideAlert("interviewAlert");

    try {
      const detail = await apiFetch(`/api/interview/${interviewId}`);
      answersByQid = detail.answers || {};

      if (detail.interview.status === "evaluated") {
        window.location.href = `/report/${interviewId}`;
        return;
      }

      if (detail.questions && detail.questions.length > 0 && !retryAi) {
        questions = detail.questions;
        updateSourceBadge(detail.interview.question_source, null);
      } else {
        const genRes = await apiFetch(`/api/interview/${interviewId}/generate-questions`, {
          method: "POST",
          body: JSON.stringify({ retry: retryAi }),
        });
        questions = genRes.questions || [];
        updateSourceBadge(genRes.source, genRes.warning);
      }

      const firstUnanswered = questions.findIndex((q) => !answersByQid[q.id]);
      if (firstUnanswered === -1 && questions.length > 0) {
        window.location.href = `/interview/${interviewId}/evaluation`;
        return;
      }

      currentIndex = Math.max(0, firstUnanswered);
      loadingCard.classList.add("d-none");
      workspace.classList.remove("d-none");
      renderCurrentQuestion();
    } catch (err) {
      loadingCard.classList.add("d-none");
      showAlert("interviewAlert", err.message);
    }
  }

  function updateSourceBadge(source, warning) {
    const badge = document.getElementById("questionSourceBadge");
    const banner = document.getElementById("fallbackBanner");
    const bannerText = document.getElementById("fallbackBannerText");

    if (source === "gemini_ai") {
      badge.textContent = "Gemini AI Questions";
      badge.className = "badge bg-success-subtle text-success";
      banner.classList.add("d-none");
    } else {
      badge.textContent = "Local Question Bank";
      badge.className = "badge bg-warning-subtle text-warning";
      if (warning) {
        bannerText.textContent = warning;
        banner.classList.remove("d-none");
      }
    }
    if (Object.keys(answersByQid).length > 0) {
      document.getElementById("retryAiQuestionsBtn").classList.add("d-none");
    }
  }

  function renderCurrentQuestion() {
    const q = questions[currentIndex];
    if (!q) return;

    const answeredCount = Object.keys(answersByQid).length;
    const total = questions.length;
    const pct = Math.round((answeredCount / total) * 100);

    document.getElementById("progressLabel").textContent = `Question ${currentIndex + 1} of ${total} (${answeredCount} answered)`;
    document.getElementById("progressPercent").textContent = `${pct}%`;
    document.getElementById("progressBar").style.width = `${pct}%`;

    document.getElementById("questionNumberPill").textContent = `Question ${currentIndex + 1} of ${total}`;
    document.getElementById("questionTopicTag").textContent = q.topic_tag || q.question_type;
    document.getElementById("questionText").textContent = q.question_text;

    const existing = answersByQid[q.id];
    if (existing) {
      answerBox.value = existing.user_answer;
      answerBox.disabled = true;
      submitBtn.disabled = true;
      submitBtn.innerHTML = `<i class="bi bi-check2-all me-1"></i> Submitted`;
      nextBtn.disabled = false;
      document.getElementById("answerStatusNote").textContent = "Answer saved";
      clearInterval(timerHandle);
    } else {
      answerBox.value = "";
      answerBox.disabled = false;
      submitBtn.disabled = false;
      submitBtn.innerHTML = `<i class="bi bi-check2-circle me-1"></i> Submit Answer`;
      nextBtn.disabled = true;
      document.getElementById("answerStatusNote").textContent = "Not yet submitted";
      startTimer();
    }

    nextBtn.innerHTML =
      currentIndex === total - 1
        ? `Finish &amp; Evaluate <i class="bi bi-stars ms-1"></i>`
        : `Next Question <i class="bi bi-arrow-right ms-1"></i>`;

    document.getElementById("charCount").textContent = `${answerBox.value.length} characters`;
  }

  answerBox.addEventListener("input", function () {
    document.getElementById("charCount").textContent = `${answerBox.value.length} characters`;
  });

  submitBtn.addEventListener("click", async function () {
    if (isSubmitting) return;
    hideAlert("interviewAlert");
    const q = questions[currentIndex];
    const userAnswer = answerBox.value.trim();

    if (userAnswer.length < 3) {
      showAlert("interviewAlert", "Please enter a meaningful answer before submitting.", "warning");
      return;
    }

    isSubmitting = true;
    submitBtn.disabled = true;
    submitBtn.innerHTML = `<span class="spinner-border spinner-border-sm me-2"></span>Saving...`;

    try {
      const res = await apiFetch(`/api/interview/${interviewId}/submit-answer`, {
        method: "POST",
        body: JSON.stringify({ question_id: q.id, user_answer: userAnswer }),
      });
      answersByQid[q.id] = res.answer;
      clearInterval(timerHandle);
      answerBox.disabled = true;
      submitBtn.innerHTML = `<i class="bi bi-check2-all me-1"></i> Submitted`;
      document.getElementById("answerStatusNote").textContent = "Answer saved";
      document.getElementById("retryAiQuestionsBtn").classList.add("d-none");

      const total = questions.length;
      const pct = Math.round((Object.keys(answersByQid).length / total) * 100);
      document.getElementById("progressPercent").textContent = `${pct}%`;
      document.getElementById("progressBar").style.width = `${pct}%`;

      if (res.interview_completed) {
        nextBtn.disabled = false;
        showAlert("interviewAlert", "All answers saved! Starting AI evaluation...", "success");
        setTimeout(() => {
          window.location.href = `/interview/${interviewId}/evaluation`;
        }, 700);
      } else {
        nextBtn.disabled = false;
      }
    } catch (err) {
      showAlert("interviewAlert", err.message);
      submitBtn.disabled = false;
      submitBtn.innerHTML = `<i class="bi bi-check2-circle me-1"></i> Submit Answer`;
    } finally {
      isSubmitting = false;
    }
  });

  nextBtn.addEventListener("click", function () {
    if (currentIndex < questions.length - 1) {
      currentIndex += 1;
      hideAlert("interviewAlert");
      renderCurrentQuestion();
    } else {
      window.location.href = `/interview/${interviewId}/evaluation`;
    }
  });

  document.getElementById("retryAiQuestionsBtn").addEventListener("click", function () {
    initInterview(true);
  });

  const exitModal = new bootstrap.Modal(document.getElementById("exitConfirmModal"));
  document.getElementById("exitInterviewBtn").addEventListener("click", () => exitModal.show());
  document.getElementById("confirmExitBtn").addEventListener("click", async () => {
    try {
      await apiFetch(`/api/interview/${interviewId}/exit`, { method: "POST" });
    } finally {
      window.location.href = "/dashboard";
    }
  });

  document.addEventListener("DOMContentLoaded", () => initInterview(false));
})();
