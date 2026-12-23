(function () {
  window.IntelliView = window.IntelliView || {};

  const root = document.getElementById("micCheckRoot");
  if (!root) return;

  const badgeEl = document.getElementById("micCheckBadge");
  const alertEl = document.getElementById("micCheckAlert");
  const deviceSelect = document.getElementById("micCheckDeviceSelect");
  const startBtn = document.getElementById("micCheckStartBtn");
  const recordBtn = document.getElementById("micCheckRecordBtn");
  const playBtn = document.getElementById("micCheckPlayBtn");
  const meterBar = document.getElementById("micCheckMeterBar");
  const meterFill = document.getElementById("micCheckMeterFill");
  const levelText = document.getElementById("micCheckLevelText");
  const peakText = document.getElementById("micCheckPeakText");
  const feedbackEl = document.getElementById("micCheckFeedback");
  const transcriptWrap = document.getElementById("micCheckTranscriptWrap");
  const transcriptText = document.getElementById("micCheckTranscriptText");
  const playbackAudio = document.getElementById("micCheckPlaybackAudio");

  const AudioCtx = window.AudioContext || window.webkitAudioContext;
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  const hasGetUserMedia = Boolean(navigator.mediaDevices && navigator.mediaDevices.getUserMedia);
  const hasMediaRecorder = typeof window.MediaRecorder !== "undefined";

  let activeStream = null;
  let audioCtx = null;
  let analyser = null;
  let sourceNode = null;
  let rafId = null;
  let silenceTimer = null;
  let recordTimer = null;
  let mediaRecorder = null;
  let recognition = null;
  let isChecking = false;
  let isRecordingSample = false;
  let signalDetected = false;
  let peakLevel = 0;
  let recordedAudioUrl = null;
  const beforeStartHooks = [];

  function setBadge(text, variant) {
    badgeEl.textContent = text;
    badgeEl.className = `badge bg-${variant}-subtle text-${variant} px-3 py-2`;
  }

  function showLocalAlert(message, type = "warning") {
    alertEl.className = `alert alert-${type} small py-2 px-3 mb-3`;
    alertEl.textContent = message;
    alertEl.classList.remove("d-none");
  }

  function hideLocalAlert() {
    alertEl.classList.add("d-none");
    alertEl.textContent = "";
  }

  function resetMeterUI() {
    meterFill.style.width = "0%";
    meterFill.classList.remove("peak-high");
    meterBar.setAttribute("aria-valuenow", "0");
    levelText.textContent = "0%";
  }

  function friendlyMicError(err) {
    const name = err && err.name ? err.name : "";
    if (name === "NotAllowedError" || name === "PermissionDeniedError") {
      return "Microphone access was blocked. Allow microphone permission in your browser's address bar and try again.";
    }
    if (name === "NotFoundError" || name === "DevicesNotFoundError") {
      return "No microphone device was detected. Connect a microphone and refresh the device list.";
    }
    if (name === "NotReadableError" || name === "TrackStartError") {
      return "Your microphone is currently in use by another application or tab. Close it and retry.";
    }
    if (name === "OverconstrainedError") {
      deviceSelect.value = "";
      return "Selected microphone is no longer available. Switched back to default browser microphone — please retry.";
    }
    return "Could not access microphone: " + (err && err.message ? err.message : "Unknown audio error.");
  }

  async function refreshDevices() {
    if (!navigator.mediaDevices || !navigator.mediaDevices.enumerateDevices) return;
    try {
      const devices = await navigator.mediaDevices.enumerateDevices();
      const inputs = devices.filter((d) => d.kind === "audioinput");
      const prev = deviceSelect.value;

      deviceSelect.innerHTML = `<option value="">Default Browser Microphone</option>`;
      inputs.forEach((d, idx) => {
        const opt = document.createElement("option");
        opt.value = d.deviceId;
        opt.textContent = d.label || `Microphone ${idx + 1}`;
        deviceSelect.appendChild(opt);
      });

      if (prev && inputs.some((d) => d.deviceId === prev)) {
        deviceSelect.value = prev;
      }
    } catch (_err) {
      // Ignore device enumeration failures if permissions are not granted yet
    }
  }

  function buildAudioConstraints() {
    const selectedId = deviceSelect.value;
    if (selectedId) {
      return {
        audio: {
          deviceId: { exact: selectedId },
          echoCancellation: true,
          noiseSuppression: true,
        },
      };
    }
    return {
      audio: {
        echoCancellation: true,
        noiseSuppression: true,
      },
    };
  }

  function stopRecognitionTest() {
    if (!recognition) return;
    const rec = recognition;
    recognition = null;
    rec.onresult = null;
    rec.onerror = null;
    rec.onend = null;
    try {
      rec.abort();
    } catch (_e) {
      try {
        rec.stop();
      } catch (_e2) {
        // Ignore
      }
    }
  }

  function startRecognitionTest() {
    if (!SpeechRecognition) {
      transcriptWrap.classList.remove("d-none");
      transcriptText.textContent = "Speech-to-text preview requires Chrome or Edge; audio level check still works here.";
      return;
    }

    stopRecognitionTest();
    transcriptWrap.classList.remove("d-none");
    transcriptText.textContent = "Listening for speech...";

    try {
      recognition = new SpeechRecognition();
      recognition.lang = "en-US";
      recognition.continuous = true;
      recognition.interimResults = true;

      let committed = "";
      recognition.onresult = function (event) {
        let interim = "";
        for (let i = event.resultIndex; i < event.results.length; i++) {
          const piece = event.results[i][0].transcript;
          if (event.results[i].isFinal) {
            committed += piece + " ";
          } else {
            interim += piece;
          }
        }
        const combined = (committed + interim).trim();
        if (combined) {
          transcriptText.textContent = combined;
        }
      };

      recognition.onerror = function (event) {
        if (event.error === "not-allowed" || event.error === "service-not-allowed") {
          transcriptText.textContent = "Speech-to-text permission blocked; audio level meter remains active.";
        } else if (event.error === "network") {
          transcriptText.textContent = "Browser speech service unreachable; audio meter still verifies your mic locally.";
        }
      };

      recognition.onend = function () {
        if (isChecking && recognition) {
          try {
            recognition.start();
          } catch (_err) {
            // Ignore restart race
          }
        }
      };

      recognition.start();
    } catch (_err) {
      transcriptText.textContent = "Audio level meter active (speech preview unavailable right now).";
    }
  }

  function cleanupMediaPipeline() {
    if (rafId !== null) {
      cancelAnimationFrame(rafId);
      rafId = null;
    }
    if (silenceTimer) {
      clearTimeout(silenceTimer);
      silenceTimer = null;
    }
    if (sourceNode) {
      try {
        sourceNode.disconnect();
      } catch (_e) {}
      sourceNode = null;
    }
    if (analyser) {
      try {
        analyser.disconnect();
      } catch (_e) {}
      analyser = null;
    }
    if (audioCtx) {
      audioCtx.close().catch(() => {});
      audioCtx = null;
    }
    if (activeStream) {
      activeStream.getTracks().forEach((t) => t.stop());
      activeStream = null;
    }
  }

  function stopCheck(preserveStatus = true) {
    isChecking = false;
    stopRecognitionTest();
    cleanupMediaPipeline();
    resetMeterUI();
    startBtn.innerHTML = `<i class="bi bi-mic-fill me-1"></i> Start Mic Check`;
    startBtn.classList.remove("btn-danger");
    recordBtn.disabled = !hasMediaRecorder;

    if (!preserveStatus) {
      setBadge("Not Tested", "secondary");
      feedbackEl.innerHTML = "Click <strong>Start Mic Check</strong> and speak a short sentence to verify your microphone.";
      transcriptWrap.classList.add("d-none");
    } else if (signalDetected) {
      setBadge("Microphone Ready", "success");
    }
  }

  function startMeterLoop() {
    if (!analyser) return;
    const buffer = new Uint8Array(analyser.fftSize);

    function tick() {
      if (!analyser) return;
      analyser.getByteTimeDomainData(buffer);

      let sumSquares = 0;
      for (let i = 0; i < buffer.length; i++) {
        const normalized = (buffer[i] - 128) / 128;
        sumSquares += normalized * normalized;
      }
      const rms = Math.sqrt(sumSquares / buffer.length);
      const level = Math.min(100, Math.round(rms * 340));

      if (level > peakLevel) {
        peakLevel = level;
        peakText.textContent = `${peakLevel}%`;
      }

      meterFill.style.width = `${level}%`;
      meterFill.classList.toggle("peak-high", level >= 85);
      meterBar.setAttribute("aria-valuenow", String(level));
      levelText.textContent = `${level}%`;

      if (!signalDetected && level >= 8) {
        signalDetected = true;
        if (silenceTimer) {
          clearTimeout(silenceTimer);
          silenceTimer = null;
        }
        setBadge("Microphone Ready", "success");
        feedbackEl.innerHTML =
          `<span class="text-success fw-semibold"><i class="bi bi-check-circle-fill me-1"></i>Clear audio input detected!</span> ` +
          `Your microphone is working properly${deviceSelect.value ? " (note: live dictation uses your browser default mic)" : ""}.`;
      }

      rafId = requestAnimationFrame(tick);
    }

    rafId = requestAnimationFrame(tick);
  }

  async function attachStreamMeter(stream) {
    activeStream = stream;
    audioCtx = new AudioCtx();
    if (audioCtx.state === "suspended") {
      await audioCtx.resume();
    }
    analyser = audioCtx.createAnalyser();
    analyser.fftSize = 1024;
    analyser.smoothingTimeConstant = 0.75;
    sourceNode = audioCtx.createMediaStreamSource(stream);
    sourceNode.connect(analyser);
    startMeterLoop();
  }

  async function startLiveCheck() {
    if (!hasGetUserMedia || !AudioCtx) {
      showLocalAlert("This browser does not support Web Audio microphone diagnostics.", "danger");
      return;
    }

    for (const hook of beforeStartHooks) {
      try {
        hook();
      } catch (_e) {}
    }

    if (isRecordingSample) {
      stopSampleRecording();
    }

    hideLocalAlert();
    cleanupMediaPipeline();
    peakLevel = 0;
    peakText.textContent = "0%";
    signalDetected = false;

    setBadge("Checking...", "info");
    startBtn.disabled = true;

    try {
      const stream = await navigator.mediaDevices.getUserMedia(buildAudioConstraints());
      await attachStreamMeter(stream);
      await refreshDevices();

      isChecking = true;
      startBtn.disabled = false;
      startBtn.innerHTML = `<i class="bi bi-stop-circle-fill me-1"></i> Stop Check`;
      startBtn.classList.add("btn-danger");
      recordBtn.disabled = true;

      feedbackEl.textContent = "Listening... speak a sentence at your normal interview volume.";
      startRecognitionTest();

      silenceTimer = setTimeout(() => {
        if (isChecking && !signalDetected) {
          setBadge("Low / No Input", "warning");
          feedbackEl.textContent =
            "No voice signal detected yet. Check that your microphone is unmuted, positioned closer, or select another input device above.";
        }
      }, 3000);
    } catch (err) {
      startBtn.disabled = false;
      recordBtn.disabled = !hasMediaRecorder;
      isChecking = false;
      cleanupMediaPipeline();
      setBadge("Issue Detected", "danger");
      showLocalAlert(friendlyMicError(err), "danger");
    }
  }

  function stopSampleRecording() {
    if (recordTimer) {
      clearTimeout(recordTimer);
      recordTimer = null;
    }
    if (mediaRecorder && mediaRecorder.state !== "inactive") {
      try {
        mediaRecorder.stop();
      } catch (_e) {}
    }
    isRecordingSample = false;
    recordBtn.innerHTML = `<i class="bi bi-record-circle me-1"></i> Record 4s Sample`;
    recordBtn.classList.remove("btn-danger");
    startBtn.disabled = false;
  }

  async function toggleSampleRecording() {
    if (!hasGetUserMedia || !hasMediaRecorder || !AudioCtx) {
      showLocalAlert("Sample audio recording is not supported in this browser.", "warning");
      return;
    }

    if (isRecordingSample) {
      stopSampleRecording();
      return;
    }

    for (const hook of beforeStartHooks) {
      try {
        hook();
      } catch (_e) {}
    }

    if (isChecking) {
      stopCheck(true);
    }

    hideLocalAlert();
    peakLevel = 0;
    peakText.textContent = "0%";
    signalDetected = false;
    setBadge("Recording Sample...", "info");

    try {
      const stream = await navigator.mediaDevices.getUserMedia(buildAudioConstraints());
      await refreshDevices();

      const chunks = [];
      mediaRecorder = new MediaRecorder(stream);
      isRecordingSample = true;
      startBtn.disabled = true;
      recordBtn.innerHTML = `<i class="bi bi-stop-circle-fill me-1"></i> Stop Sample`;
      recordBtn.classList.add("btn-danger");
      feedbackEl.textContent = "Recording a 4-second audio sample... speak naturally now.";

      mediaRecorder.ondataavailable = function (event) {
        if (event.data && event.data.size > 0) {
          chunks.push(event.data);
        }
      };

      mediaRecorder.onstop = function () {
        cleanupMediaPipeline();
        resetMeterUI();
        isRecordingSample = false;
        recordBtn.innerHTML = `<i class="bi bi-record-circle me-1"></i> Record 4s Sample`;
        recordBtn.classList.remove("btn-danger");
        startBtn.disabled = false;

        if (chunks.length) {
          if (recordedAudioUrl) {
            URL.revokeObjectURL(recordedAudioUrl);
          }
          const blob = new Blob(chunks, { type: mediaRecorder.mimeType || "audio/webm" });
          recordedAudioUrl = URL.createObjectURL(blob);
          playbackAudio.src = recordedAudioUrl;
          playbackAudio.classList.remove("d-none");
          playBtn.classList.remove("d-none");
          setBadge(signalDetected ? "Sample Ready" : "Low / Silent Sample", signalDetected ? "success" : "warning");
          feedbackEl.textContent = signalDetected
            ? "Sample recorded! Click 'Play Sample' or press play below to verify clarity."
            : "Sample recorded, but input level was very low. Try playing it back or switching microphones.";
        } else {
          setBadge("Not Tested", "secondary");
        }
      };

      await attachStreamMeter(stream);
      mediaRecorder.start();
      recordTimer = setTimeout(() => {
        if (isRecordingSample) {
          stopSampleRecording();
        }
      }, 4000);
    } catch (err) {
      isRecordingSample = false;
      startBtn.disabled = false;
      recordBtn.innerHTML = `<i class="bi bi-record-circle me-1"></i> Record 4s Sample`;
      recordBtn.classList.remove("btn-danger");
      cleanupMediaPipeline();
      setBadge("Issue Detected", "danger");
      showLocalAlert(friendlyMicError(err), "danger");
    }
  }

  function stopAll(preserveStatus = true) {
    if (isRecordingSample) {
      stopSampleRecording();
    }
    if (isChecking) {
      stopCheck(preserveStatus);
    } else {
      cleanupMediaPipeline();
      stopRecognitionTest();
      resetMeterUI();
    }
  }

  function initCompatibility() {
    if (!hasGetUserMedia || !AudioCtx) {
      startBtn.disabled = true;
      recordBtn.disabled = true;
      setBadge("Unavailable", "warning");
      showLocalAlert(
        "Microphone check requires a modern browser (Chrome or Edge) on localhost/HTTPS. Manual text input remains available.",
        "warning"
      );
      return;
    }
    if (!hasMediaRecorder) {
      recordBtn.classList.add("d-none");
    }
    refreshDevices();
  }

  startBtn.addEventListener("click", () => {
    if (isChecking) {
      stopCheck(true);
    } else {
      startLiveCheck();
    }
  });

  recordBtn.addEventListener("click", toggleSampleRecording);

  playBtn.addEventListener("click", () => {
    if (!playbackAudio.src) return;
    playbackAudio.currentTime = 0;
    playbackAudio.play().catch(() => {});
  });

  deviceSelect.addEventListener("change", () => {
    if (isChecking) {
      startLiveCheck();
    }
  });

  if (navigator.mediaDevices && navigator.mediaDevices.addEventListener) {
    navigator.mediaDevices.addEventListener("devicechange", refreshDevices);
  }

  window.addEventListener("pagehide", () => {
    stopAll(true);
    if (recordedAudioUrl) {
      URL.revokeObjectURL(recordedAudioUrl);
      recordedAudioUrl = null;
    }
  });

  initCompatibility();

  window.IntelliView.MicCheck = {
    stop: stopAll,
    isActive: () => isChecking || isRecordingSample,
    onBeforeStart: (fn) => {
      if (typeof fn === "function") beforeStartHooks.push(fn);
    },
  };
})();
