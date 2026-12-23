(function () {
  const { apiFetch, showAlert, hideAlert } = window.IntelliView;

  const cfgEl = document.getElementById("voiceConfig");
  const interviewId = parseInt(cfgEl.dataset.interviewId, 10);
  const autoRead = cfgEl.dataset.autoRead === "true";
  const voiceRate = parseFloat(cfgEl.dataset.voiceRate || "1.0");

  let questions = [];
  let answersByQid = {};
  let currentIndex = 0;
  let recognition = null;
  let isRecording = false;
  let isSubmitting = false;

  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  const speechSupported = Boolean(SpeechRecognition);
  const ttsSupported = "speechSynthesis" in window;

  const transcriptBox = document.getElementById("voiceTranscriptBox");
  const toggleMicBtn = document.getElementById("toggleMicBtn");
  const toggleMicCheckBtn = document.getElementById("toggleMicCheckBtn");
  const micCheckCollapse = document.getElementById("voiceMicCheckCollapse");
  const micDot = document.getElementById("micDot");
  const micStatusText = document.getElementById("micStatusText");
  const submitBtn = document.getElementById("voiceSubmitBtn");
  const nextBtn = document.getElementById("voiceNextBtn");

  function checkBrowserCompatibility() {
    const issues = [];
    if (!speechSupported) {
      issues.push("Web Speech API microphone recognition is not supported in this browser (try Chrome or Edge). You can still type your answer manually below.");
      toggleMicBtn.disabled = true;
    }
    if (!ttsSupported) {
      issues.push("SpeechSynthesis voice playback is unavailable in this browser.");
      document.getElementById("readAloudBtn").disabled = true;
      document.getElementById("stopSpeechBtn").disabled = true;
    }
    if (issues.length) {
      const compat = document.getElementById("voiceCompatAlert");
      compat.textContent = issues.join(" ");
      compat.classList.remove("d-none");
    }
  }

  function speakQuestion(text) {
    if (!ttsSupported || !text) return;
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.rate = voiceRate;
    window.speechSynthesis.speak(utterance);
  }

  function setupRecognition() {
    if (!speechSupported) return;
    recognition = new SpeechRecognition();
    recognition.lang = "en-US";
    recognition.continuous = true;
    recognition.interimResults = true;

    let finalTranscript = "";

    recognition.onstart = function () {
      isRecording = true;
      finalTranscript = transcriptBox.value ? transcriptBox.value.trim() + " " : "";
      micDot.classList.remove("d-none");
      micStatusText.textContent = "Listening... speak clearly into your microphone";
      toggleMicBtn.innerHTML = `<i class="bi bi-stop-circle-fill me-1"></i> Stop Recording`;
      toggleMicBtn.classList.add("btn-danger");
    };

    recognition.onresult = function (event) {
      let interim = "";
      for (let i = event.resultIndex; i < event.results.length; i++) {
        const piece = event.results[i][0].transcript;
        if (event.results[i].isFinal) {
          finalTranscript += piece + " ";
        } else {
          interim += piece;
        }
      }
      transcriptBox.value = (finalTranscript + interim).trim();
    };

    recognition.onerror = function (event) {
      stopRecordingUI();
      let msg = "Microphone recognition error: " + event.error;
      if (event.error === "not-allowed" || event.error === "service-not-allowed") {
        msg = "Microphone permission was denied. Please allow microphone access in your browser settings or type your answer manually below.";
      } else if (event.error === "no-speech") {
        msg = "No speech detected. Please speak closer to your microphone or type manually.";
      }
      showAlert("voiceAlert", msg, "warning");
    };

    recognition.onend = function () {
      stopRecordingUI();
    };
  }

  function stopRecordingUI() {
    isRecording = false;
    micDot.classList.add("d-none");
    micStatusText.textContent = "Microphone idle";
    toggleMicBtn.innerHTML = `<i class="bi bi-mic-fill me-1"></i> Start Speaking`;
    toggleMicBtn.classList.remove("btn-danger");
  }

  toggleMicBtn.addEventListener("click", async function () {
    hideAlert("voiceAlert");
    if (!speechSupported) return;

    if (isRecording) {
      recognition.stop();
      return;
    }

    if (window.IntelliView.MicCheck) {
      window.IntelliView.MicCheck.stop(true);
    }

    try {
      if (navigator.mediaDevices && navigator.mediaDevices.getUserMedia) {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        stream.getTracks().forEach((t) => t.stop());
      }
      recognition.start();
    } catch (_err) {
      showAlert(
        "voiceAlert",
        "Could not access microphone. Grant permission in your browser or use the editable text box below as a fallback.",
        "warning"
      );
    }
  });

  if (toggleMicCheckBtn && micCheckCollapse) {
    toggleMicCheckBtn.addEventListener("click", () => {
      const isHidden = micCheckCollapse.classList.toggle("d-none");
      toggleMicCheckBtn.setAttribute("aria-expanded", String(!isHidden));
      if (isHidden && window.IntelliView.MicCheck) {
        window.IntelliView.MicCheck.stop(true);
      }
    });
  }

  if (window.IntelliView.MicCheck) {
    window.IntelliView.MicCheck.onBeforeStart(() => {
      if (isRecording && recognition) {
        recognition.stop();
      }
    });
  }

  document.getElementById("readAloudBtn").addEventListener("click", () => {
    const q = questions[currentIndex];
    if (q) speakQuestion(q.question_text);
  });

  document.getElementById("stopSpeechBtn").addEventListener("click", () => {
    if (ttsSupported) window.speechSynthesis.cancel();
  });

  document.getElementById("clearTranscriptBtn").addEventListener("click", () => {
    if (!transcriptBox.disabled) transcriptBox.value = "";
  });

  async function initVoiceInterview() {
    checkBrowserCompatibility();
    setupRecognition();

    try {
      const detail = await apiFetch(`/api/interview/${interviewId}`);
      answersByQid = detail.answers || {};

      if (detail.interview.status === "evaluated") {
        window.location.href = `/report/${interviewId}`;
        return;
      }

      if (detail.questions && detail.questions.length > 0) {
        questions = detail.questions;
        document.getElementById("voiceSourceBadge").textContent =
          detail.interview.question_source === "gemini_ai" ? "Gemini AI" : "Local Bank";
      } else {
        const gen = await apiFetch(`/api/interview/${interviewId}/generate-questions`, {
          method: "POST",
          body: JSON.stringify({}),
        });
        questions = gen.questions || [];
        document.getElementById("voiceSourceBadge").textContent =
          gen.source === "gemini_ai" ? "Gemini AI" : "Local Bank";
        if (gen.warning) showAlert("voiceAlert", gen.warning, "warning");
      }

      const firstUnanswered = questions.findIndex((q) => !answersByQid[q.id]);
      if (firstUnanswered === -1 && questions.length > 0) {
        window.location.href = `/interview/${interviewId}/evaluation`;
        return;
      }

      currentIndex = Math.max(0, firstUnanswered);
      document.getElementById("voiceLoadingCard").classList.add("d-none");
      document.getElementById("voiceWorkspace").classList.remove("d-none");
      renderQuestion();
    } catch (err) {
      document.getElementById("voiceLoadingCard").classList.add("d-none");
      showAlert("voiceAlert", err.message);
    }
  }

  function renderQuestion() {
    const q = questions[currentIndex];
    if (!q) return;

    const answered = Object.keys(answersByQid).length;
    const total = questions.length;
    const pct = Math.round((answered / total) * 100);

    document.getElementById("voiceProgressLabel").textContent = `Question ${currentIndex + 1} of ${total}`;
    document.getElementById("voiceProgressPercent").textContent = `${pct}%`;
    document.getElementById("voiceProgressBar").style.width = `${pct}%`;

    document.getElementById("voiceQuestionPill").textContent = `Question ${currentIndex + 1} of ${total}`;
    document.getElementById("voiceQuestionText").textContent = q.question_text;

    const existing = answersByQid[q.id];
    if (existing) {
      transcriptBox.value = existing.user_answer;
      transcriptBox.disabled = true;
      submitBtn.disabled = true;
      toggleMicBtn.disabled = true;
      nextBtn.disabled = false;
    } else {
      transcriptBox.value = "";
      transcriptBox.disabled = false;
      submitBtn.disabled = false;
      toggleMicBtn.disabled = !speechSupported;
      nextBtn.disabled = true;
      if (autoRead) speakQuestion(q.question_text);
    }

    nextBtn.innerHTML =
      currentIndex === total - 1
        ? `Finish &amp; Evaluate <i class="bi bi-stars ms-1"></i>`
        : `Next Question <i class="bi bi-arrow-right ms-1"></i>`;
  }

  submitBtn.addEventListener("click", async function () {
    if (isSubmitting) return;
    hideAlert("voiceAlert");
    if (isRecording && recognition) recognition.stop();
    if (ttsSupported) window.speechSynthesis.cancel();
    if (window.IntelliView.MicCheck) window.IntelliView.MicCheck.stop(true);

    const q = questions[currentIndex];
    const text = transcriptBox.value.trim();
    if (text.length < 3) {
      showAlert("voiceAlert", "Please speak or type your answer before submitting.", "warning");
      return;
    }

    isSubmitting = true;
    submitBtn.disabled = true;
    submitBtn.innerHTML = `<span class="spinner-border spinner-border-sm me-2"></span>Submitting...`;

    try {
      const res = await apiFetch(`/api/interview/${interviewId}/submit-answer`, {
        method: "POST",
        body: JSON.stringify({ question_id: q.id, user_answer: text }),
      });
      answersByQid[q.id] = res.answer;
      transcriptBox.disabled = true;
      toggleMicBtn.disabled = true;
      submitBtn.innerHTML = `<i class="bi bi-check2-all me-1"></i> Submitted`;
      nextBtn.disabled = false;

      if (res.interview_completed) {
        showAlert("voiceAlert", "All answers submitted! Starting AI evaluation...", "success");
        setTimeout(() => {
          window.location.href = `/interview/${interviewId}/evaluation`;
        }, 700);
      }
    } catch (err) {
      showAlert("voiceAlert", err.message);
      submitBtn.disabled = false;
      submitBtn.innerHTML = `<i class="bi bi-check2-circle me-1"></i> Submit Answer`;
    } finally {
      isSubmitting = false;
    }
  });

  nextBtn.addEventListener("click", function () {
    if (currentIndex < questions.length - 1) {
      currentIndex += 1;
      hideAlert("voiceAlert");
      renderQuestion();
    } else {
      window.location.href = `/interview/${interviewId}/evaluation`;
    }
  });

  const exitModal = new bootstrap.Modal(document.getElementById("voiceExitModal"));
  document.getElementById("voiceExitBtn").addEventListener("click", () => exitModal.show());
  document.getElementById("voiceConfirmExitBtn").addEventListener("click", async () => {
    if (isRecording && recognition) recognition.stop();
    if (ttsSupported) window.speechSynthesis.cancel();
    if (window.IntelliView.MicCheck) window.IntelliView.MicCheck.stop(true);
    try {
      await apiFetch(`/api/interview/${interviewId}/exit`, { method: "POST" });
    } finally {
      window.location.href = "/dashboard";
    }
  });

  document.addEventListener("DOMContentLoaded", initVoiceInterview);
})();
