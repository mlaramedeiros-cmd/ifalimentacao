const studentDialog = document.querySelector("#student-dialog");

document.querySelector("[data-open-dialog]")?.addEventListener("click", () => {
  studentDialog?.showModal();
  studentDialog?.querySelector('input[name="name"]')?.focus();
});

document.querySelectorAll("[data-close-dialog]").forEach((button) => {
  button.addEventListener("click", () => studentDialog?.close());
});

studentDialog?.addEventListener("click", (event) => {
  if (event.target === studentDialog) studentDialog.close();
});

document.querySelector("#date-filter")?.addEventListener("change", (event) => {
  event.currentTarget.form.requestSubmit();
});

document.querySelectorAll(".flash-close").forEach((button) => {
  button.addEventListener("click", () => button.closest(".flash")?.remove());
});
