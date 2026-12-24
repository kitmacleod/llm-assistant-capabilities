// Lets the reader choose which models to show, and highlight a level or the differences.
(() => {
  const table = document.querySelector(".borehole");
  const boxes = [...document.querySelectorAll(".controls input")];
  const levels = [...document.querySelectorAll(".filters button")];
  const differences = document.getElementById("differences");
  const rows = [...table.querySelectorAll("tr.role")];
  let active = null; // null, "differences" or a level

  const shown = () => boxes.filter((b) => b.checked).map((b) => b.value);
  const track = (row, model) => row.querySelector(`.track[data-m="${model}"]`);

  function draw() {
    const models = shown();
    for (const el of document.querySelectorAll(".log [data-m]")) el.hidden = !models.includes(el.dataset.m);
    // What to check for belongs to one model, so it shows only for a single model.
    for (const el of table.querySelectorAll(".check")) el.hidden = models.length > 1;
    document.querySelector(".hint").hidden = models.length === 1;
    table.classList.toggle("many", models.length > 2);
    // Keep at least one model on show.
    for (const box of boxes) box.disabled = box.checked && models.length === 1;
    if (differences) differences.disabled = models.length < 2;
    if (active === "differences" && models.length < 2) active = null;

    for (const button of levels) button.setAttribute("aria-pressed", String(active === button.dataset.level));
    if (differences) differences.setAttribute("aria-pressed", String(active === "differences"));
    for (const row of rows) {
      const cells = models.map((m) => track(row, m));
      const differ = new Set(cells.map((c) => c.dataset.level)).size > 1;
      const hit = cells.map((c) => active === null || (active === "differences" ? differ : c.dataset.level === active));
      cells.forEach((cell, i) => {
        cell.firstElementChild.nextElementSibling.classList.toggle("dim", !hit[i]);
        cell.nextElementSibling.classList.toggle("dim", !hit[i]);
      });
      row.querySelector("th").classList.toggle("dim", !hit.includes(true));
      row.querySelector(".check").classList.toggle("dim", !hit.includes(true));
    }
    for (const plot of table.querySelectorAll(".group .plot")) plot.classList.toggle("dim", active !== null);
  }

  const toggle = (value) => { active = active === value ? null : value; draw(); };
  for (const box of boxes) box.addEventListener("change", draw);
  for (const button of levels) button.addEventListener("click", () => toggle(button.dataset.level));
  if (differences) differences.addEventListener("click", () => toggle("differences"));
  draw();
})();
