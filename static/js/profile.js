(function () {
  const { apiFetch, showAlert, hideAlert } = window.IntelliView;

  const profileForm = document.getElementById("profileForm");
  if (profileForm) {
    profileForm.addEventListener("submit", async function (e) {
      e.preventDefault();
      hideAlert("profileAlert");
      const btn = document.getElementById("saveProfileBtn");
      btn.disabled = true;

      try {
        const res = await apiFetch("/api/profile", {
          method: "PUT",
          body: JSON.stringify({
            full_name: document.getElementById("profFullName").value.trim(),
            preferred_role: document.getElementById("profRole").value,
            experience_level: document.getElementById("profExp").value,
            bio: document.getElementById("profBio").value.trim(),
          }),
        });
        showAlert("profileAlert", res.message, "success");
      } catch (err) {
        showAlert("profileAlert", err.message);
      } finally {
        btn.disabled = false;
      }
    });
  }

  const settingsForm = document.getElementById("settingsForm");
  if (settingsForm) {
    settingsForm.addEventListener("submit", async function (e) {
      e.preventDefault();
      hideAlert("settingsAlert");
      const btn = document.getElementById("saveSettingsBtn");
      btn.disabled = true;

      const theme = document.getElementById("setTheme").value;
      try {
        const res = await apiFetch("/api/settings", {
          method: "PUT",
          body: JSON.stringify({
            theme,
            default_difficulty: document.getElementById("setDifficulty").value,
            default_question_count: parseInt(document.getElementById("setQuestionCount").value, 10),
            timer_seconds_per_question: parseInt(document.getElementById("setTimerSeconds").value, 10),
            voice_rate: parseFloat(document.getElementById("setVoiceRate").value),
            voice_auto_read: document.getElementById("setVoiceAutoRead").checked,
          }),
        });
        document.documentElement.setAttribute("data-theme", theme);
        showAlert("settingsAlert", res.message, "success");
      } catch (err) {
        showAlert("settingsAlert", err.message);
      } finally {
        btn.disabled = false;
      }
    });
  }

  const changePwForm = document.getElementById("changePasswordForm");
  if (changePwForm) {
    changePwForm.addEventListener("submit", async function (e) {
      e.preventDefault();
      hideAlert("passwordAlert");
      const btn = document.getElementById("changePasswordBtn");
      btn.disabled = true;

      try {
        const res = await apiFetch("/api/change-password", {
          method: "POST",
          body: JSON.stringify({
            current_password: document.getElementById("curPass").value,
            new_password: document.getElementById("newPass").value,
            confirm_password: document.getElementById("confirmNewPass").value,
          }),
        });
        showAlert("passwordAlert", res.message, "success");
        changePwForm.reset();
      } catch (err) {
        showAlert("passwordAlert", err.message);
      } finally {
        btn.disabled = false;
      }
    });
  }
})();
