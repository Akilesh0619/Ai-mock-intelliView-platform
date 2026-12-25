(function () {
  window.IntelliView = window.IntelliView || {};

  function getCsrfToken() {
    const meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute("content") : "";
  }

  async function apiFetch(url, options = {}) {
    const opts = Object.assign({ credentials: "same-origin" }, options);
    const headers = new Headers(opts.headers || {});
    const method = (opts.method || "GET").toUpperCase();

    if (["POST", "PUT", "PATCH", "DELETE"].includes(method)) {
      const token = getCsrfToken();
      if (token) {
        headers.set("X-CSRF-Token", token);
      }
      if (opts.body && !(opts.body instanceof FormData) && !headers.has("Content-Type")) {
        headers.set("Content-Type", "application/json");
      }
    }
    opts.headers = headers;

    const response = await fetch(url, opts);
    let data = {};
    try {
      data = await response.json();
    } catch (_e) {
      data = {};
    }

    if (!response.ok) {
      if (
        response.status === 401 &&
        !["/", "/login", "/register", "/forgot-password"].includes(window.location.pathname)
      ) {
        const nextPath = encodeURIComponent(window.location.pathname + window.location.search);
        window.location.href = `/login?next=${nextPath}&expired=1`;
      }
      const err = new Error(data.error || `Request failed (${response.status})`);
      err.status = response.status;
      err.payload = data;
      throw err;
    }
    return data;
  }

  function showAlert(containerId, message, type = "danger") {
    const el = document.getElementById(containerId);
    if (!el) return;
    el.className = `alert alert-${type} d-flex align-items-center gap-2`;
    el.innerHTML = `<i class="bi ${
      type === "success" ? "bi-check-circle-fill" : type === "warning" ? "bi-exclamation-triangle-fill" : "bi-x-circle-fill"
    }"></i><span>${escapeHtml(message)}</span>`;
    el.classList.remove("d-none");
  }

  function hideAlert(containerId) {
    const el = document.getElementById(containerId);
    if (el) {
      el.classList.add("d-none");
      el.innerHTML = "";
    }
  }

  function escapeHtml(text) {
    const div = document.createElement("div");
    div.textContent = text == null ? "" : String(text);
    return div.innerHTML;
  }

  function formatDate(isoStr) {
    if (!isoStr) return "—";
    const d = new Date(isoStr.endsWith("Z") ? isoStr : isoStr + "Z");
    if (Number.isNaN(d.getTime())) return isoStr;
    return d.toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
  }

  function scoreBadgeClass(score) {
    if (score == null) return "bg-secondary-subtle text-secondary";
    if (score >= 80) return "bg-success-subtle text-success";
    if (score >= 60) return "bg-primary-subtle text-primary";
    if (score >= 40) return "bg-warning-subtle text-warning";
    return "bg-danger-subtle text-danger";
  }

  function initSidebarToggle() {
    const toggleBtn = document.getElementById("sidebarToggleBtn");
    const sidebar = document.getElementById("appSidebar");
    const backdrop = document.getElementById("sidebarBackdrop");
    if (!toggleBtn || !sidebar || !backdrop) return;

    function close() {
      sidebar.classList.remove("open");
      backdrop.classList.remove("open");
    }
    toggleBtn.addEventListener("click", function () {
      sidebar.classList.toggle("open");
      backdrop.classList.toggle("open");
    });
    backdrop.addEventListener("click", close);
  }

  function initLogoutButton() {
    const btn = document.getElementById("logoutBtn");
    if (!btn) return;
    btn.addEventListener("click", async function () {
      try {
        await apiFetch("/api/logout", { method: "POST" });
      } finally {
        window.location.href = "/login";
      }
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    initSidebarToggle();
    initLogoutButton();
  });

  window.IntelliView.apiFetch = apiFetch;
  window.IntelliView.showAlert = showAlert;
  window.IntelliView.hideAlert = hideAlert;
  window.IntelliView.escapeHtml = escapeHtml;
  window.IntelliView.formatDate = formatDate;
  window.IntelliView.scoreBadgeClass = scoreBadgeClass;
})();
