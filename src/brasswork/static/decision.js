const form = document.querySelector("#decision form");
function updateReasonRequirement() {
  form.elements.reason.required = form.elements.decision.value === "decline";
}
form.addEventListener("change", updateReasonRequirement);
updateReasonRequirement();
