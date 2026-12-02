function updateClock() {
  const clock = document.getElementById("clock");
  const date = document.getElementById("date");
  if (!clock || !date) return;
  const now = new Date();
  clock.textContent = now.toLocaleTimeString([], {
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
  date.textContent = now.toLocaleDateString([], {
    weekday: "long",
    year: "numeric",
    month: "long",
    day: "numeric",
  });
}

updateClock();
setInterval(updateClock, 1000);

document.querySelectorAll("[data-password-toggle]").forEach((toggle) => {
  toggle.addEventListener("click", () => {
    const input = document.getElementById(toggle.dataset.passwordToggle);
    if (!input) return;
    const showPassword = input.type === "password";
    input.type = showPassword ? "text" : "password";
    toggle.textContent = showPassword ? "Hide" : "Show";
    toggle.setAttribute(
      "aria-label",
      `${showPassword ? "Hide" : "Show"} ${input.id === "password_confirmation" ? "confirmation " : ""}password`,
    );
  });
});

const signupForm = document.getElementById("signup-form");
if (signupForm) {
  const password = signupForm.elements.password;
  const confirmation = signupForm.elements.password_confirmation;
  const validatePasswords = () => {
    confirmation.setCustomValidity(
      confirmation.value && confirmation.value !== password.value
        ? "The passwords do not match."
        : "",
    );
  };
  password.addEventListener("input", validatePasswords);
  confirmation.addEventListener("input", validatePasswords);
}
