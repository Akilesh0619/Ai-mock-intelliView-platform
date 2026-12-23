(function () {
  const { apiFetch, showAlert, hideAlert, escapeHtml, formatDate } = window.IntelliView;

  let selectedFile = null;

  function initUploadPage() {
    const dropzone = document.getElementById("resumeDropzone");
    const fileInput = document.getElementById("resumeFileInput");
    const dropLabel = document.getElementById("dropzoneLabel");
    const form = document.getElementById("resumeUploadForm");

    if (!dropzone || !fileInput || !form) return;

    function handleFile(file) {
      hideAlert("resumeAlert");
      if (!file) return;
      if (!file.name.toLowerCase().endsWith(".pdf")) {
        showAlert("resumeAlert", "Only PDF (.pdf) resume files are allowed.");
        selectedFile = null;
        return;
      }
      if (file.size > 5 * 1024 * 1024) {
        showAlert("resumeAlert", "Resume PDF exceeds the 5 MB limit.");
        selectedFile = null;
        return;
      }
      selectedFile = file;
      const sizeKb = Math.round(file.size / 1024);
      dropLabel.textContent = `Selected: ${file.name} (${sizeKb} KB)`;
    }

    dropzone.addEventListener("click", () => fileInput.click());
    fileInput.addEventListener("change", () => handleFile(fileInput.files[0]));

    dropzone.addEventListener("dragover", (e) => {
      e.preventDefault();
      dropzone.classList.add("dragover");
    });
    dropzone.addEventListener("dragleave", () => dropzone.classList.remove("dragover"));
    dropzone.addEventListener("drop", (e) => {
      e.preventDefault();
      dropzone.classList.remove("dragover");
      if (e.dataTransfer.files && e.dataTransfer.files.length) {
        handleFile(e.dataTransfer.files[0]);
      }
    });

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      hideAlert("resumeAlert");
      if (!selectedFile) {
        return showAlert("resumeAlert", "Please select a PDF resume file first.", "warning");
      }

      const btn = document.getElementById("uploadResumeBtn");
      btn.disabled = true;
      btn.innerHTML = `<span class="spinner-border spinner-border-sm me-2"></span>Analyzing Resume...`;

      const formData = new FormData();
      formData.append("resume", selectedFile);
      formData.append("target_role", document.getElementById("resumeTargetRole").value);

      try {
        const res = await apiFetch("/api/resume/upload", {
          method: "POST",
          body: formData,
        });
        window.location.href = res.analysis_url;
      } catch (err) {
        showAlert("resumeAlert", err.message);
        btn.disabled = false;
        btn.innerHTML = `<i class="bi bi-cpu-fill me-1"></i> Upload &amp; Analyze Resume`;
      }
    });
  }

  async function loadResumes() {
    const container = document.getElementById("resumeListContainer");
    const badge = document.getElementById("resumeCountBadge");
    if (!container) return;

    try {
      const data = await apiFetch("/api/resume/list");
      const list = data.resumes || [];
      badge.textContent = list.length;

      if (!list.length) {
        container.innerHTML = `<div class="text-secondary small py-3">No resumes uploaded yet. Upload a PDF on the left to extract skills and unlock resume-based mock interviews.</div>`;
        return;
      }

      container.innerHTML = list
        .map((r) => {
          const skills = (r.extracted_skills || []).slice(0, 5);
          return `
            <div class="p-3 rounded-3 border" style="background: var(--iv-surface-alt);">
              <div class="d-flex justify-content-between align-items-start gap-2 mb-2">
                <div>
                  <div class="fw-bold"><i class="bi bi-file-earmark-pdf-fill text-danger me-1"></i> ${escapeHtml(r.file_name)}</div>
                  <small class="text-secondary">Uploaded ${formatDate(r.created_at)}</small>
                </div>
                <div class="d-flex gap-2">
                  <a href="/resume/${r.id}/analysis" class="btn btn-iv-outline btn-sm">Analysis</a>
                  <button type="button" class="btn btn-outline-danger btn-sm delete-resume-btn" data-id="${r.id}">
                    <i class="bi bi-trash"></i>
                  </button>
                </div>
              </div>
              <div class="d-flex flex-wrap gap-1">
                ${skills.map((s) => `<span class="badge bg-primary-subtle text-primary">${escapeHtml(s)}</span>`).join("")}
              </div>
            </div>`;
        })
        .join("");

      container.querySelectorAll(".delete-resume-btn").forEach((btn) => {
        btn.addEventListener("click", async () => {
          const rid = btn.dataset.id;
          try {
            await apiFetch(`/api/resume/${rid}`, { method: "DELETE" });
            loadResumes();
          } catch (err) {
            showAlert("resumeAlert", err.message);
          }
        });
      });
    } catch (err) {
      showAlert("resumeAlert", err.message);
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    initUploadPage();
    loadResumes();
  });
})();
