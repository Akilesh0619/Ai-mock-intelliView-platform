(function () {
  const { apiFetch, showAlert, hideAlert, escapeHtml } = window.IntelliView;

  function initPasswordToggle(inputId, toggleBtnId) {
    const input = document.getElementById(inputId);
    const btn = document.getElementById(toggleBtnId);
    if (!input || !btn) return;

    btn.addEventListener("click", function () {
      const show = input.type === "password";
      input.type = show ? "text" : "password";
      btn.setAttribute("aria-pressed", String(show));
      btn.setAttribute("aria-label", show ? "Hide password" : "Show password");
      btn.setAttribute("title", show ? "Hide password" : "Show password");
      const icon = btn.querySelector("i");
      if (icon) {
        icon.className = show ? "bi bi-eye-slash" : "bi bi-eye";
      }
    });
  }

  initPasswordToggle("loginPassword", "toggleLoginPassword");
  initPasswordToggle("regPassword", "toggleRegPassword");
  initPasswordToggle("regConfirmPassword", "toggleRegConfirmPassword");

  const registerForm = document.getElementById("registerForm");
  if (registerForm) {
    registerForm.addEventListener("submit", async function (e) {
      e.preventDefault();
      hideAlert("registerAlert");
      const fullName = document.getElementById("regFullName").value.trim();
      const email = document.getElementById("regEmail").value.trim();
      const password = document.getElementById("regPassword").value;
      const confirmPassword = document.getElementById("regConfirmPassword").value;

      if (fullName.length < 2) {
        return showAlert("registerAlert", "Please enter your full name (at least 2 characters).");
      }
      if (!email.includes("@")) {
        return showAlert("registerAlert", "Please enter a valid email address.");
      }
      if (password.length < 8) {
        return showAlert("registerAlert", "Password must be at least 8 characters long.");
      }
      if (password !== confirmPassword) {
        return showAlert("registerAlert", "Passwords do not match.");
      }

      const btn = document.getElementById("registerBtn");
      btn.disabled = true;
      btn.textContent = "Creating Account...";
      try {
        await apiFetch("/api/register", {
          method: "POST",
          body: JSON.stringify({
            full_name: fullName,
            email,
            password,
            confirm_password: confirmPassword,
          }),
        });
        window.location.href = "/dashboard";
      } catch (err) {
        showAlert("registerAlert", err.message);
        btn.disabled = false;
        btn.textContent = "Create Account";
      }
    });
  }

  const loginForm = document.getElementById("loginForm");
  if (loginForm) {
    const loginParams = new URLSearchParams(window.location.search);
    if (loginParams.get("expired") === "1") {
      showAlert("loginAlert", "Your session expired or the server restarted. Please sign in again.", "warning");
    }

    loginForm.addEventListener("submit", async function (e) {
      e.preventDefault();
      hideAlert("loginAlert");
      const email = document.getElementById("loginEmail").value.trim();
      const password = document.getElementById("loginPassword").value;
      if (!email || !password) {
        return showAlert("loginAlert", "Please enter both your email and password.");
      }

      const btn = document.getElementById("loginBtn");
      btn.disabled = true;
      btn.textContent = "Signing In...";
      try {
        await apiFetch("/api/login", {
          method: "POST",
          body: JSON.stringify({ email, password }),
        });
        const nextUrl = loginParams.get("next");
        window.location.href = nextUrl && nextUrl.startsWith("/") && !nextUrl.startsWith("//") ? nextUrl : "/dashboard";
      } catch (err) {
        showAlert("loginAlert", err.message);
        btn.disabled = false;
        btn.textContent = "Sign In";
      }
    });
  }

  const forgotForm = document.getElementById("forgotForm");
  if (forgotForm) {
    forgotForm.addEventListener("submit", async function (e) {
      e.preventDefault();
      hideAlert("forgotAlert");
      const email = document.getElementById("forgotEmail").value.trim();
      if (!email) {
        return showAlert("forgotAlert", "Please enter your email address.");
      }
      const btn = document.getElementById("forgotBtn");
      btn.disabled = true;
      try {
        const res = await apiFetch("/api/forgot-password", {
          method: "POST",
          body: JSON.stringify({ email }),
        });
        showAlert("forgotAlert", res.message, "success");
        const tokenBox = document.getElementById("resetTokenDisplay");
        if (res.reset_token && tokenBox) {
          tokenBox.innerHTML = `<strong>Development Reset Token:</strong> <code>${escapeHtml(res.reset_token)}</code> (valid for ${res.expires_in_minutes} mins)`;
          tokenBox.classList.remove("d-none");
          document.getElementById("resetToken").value = res.reset_token;
        }
      } catch (err) {
        showAlert("forgotAlert", err.message);
      } finally {
        btn.disabled = false;
      }
    });
  }

  const resetForm = document.getElementById("resetForm");
  if (resetForm) {
    resetForm.addEventListener("submit", async function (e) {
      e.preventDefault();
      hideAlert("forgotAlert");
      const token = document.getElementById("resetToken").value.trim();
      const password = document.getElementById("resetPassword").value;
      const confirmPassword = document.getElementById("resetConfirmPassword").value;

      if (!token) return showAlert("forgotAlert", "Reset token is required.");
      if (password !== confirmPassword) return showAlert("forgotAlert", "Passwords do not match.");

      const btn = document.getElementById("resetBtn");
      btn.disabled = true;
      try {
        const res = await apiFetch("/api/reset-password", {
          method: "POST",
          body: JSON.stringify({ token, password, confirm_password: confirmPassword }),
        });
        showAlert("forgotAlert", res.message, "success");
        resetForm.reset();
      } catch (err) {
        showAlert("forgotAlert", err.message);
      } finally {
        btn.disabled = false;
      }
    });
  }
})();
