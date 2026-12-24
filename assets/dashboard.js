// Lets the reader switch model, compare two, and highlight one level.
(() => {
  const data = JSON.parse(document.getElementById("ratings").textContent);
  const pick = document.getElementById("model");
  const other = document.getElementById("compare");
  const buttons = [...document.querySelectorAll(".filters button")];
  const rows = [...document.querySelectorAll("tr.role")];
  const lines = [...document.querySelectorAll(".borehole tbody tr")];
  const x = (level) => (level - 0.5) * 25;
  let active = null;

  const bar = (cls, left, width) =>
    `<i class="${cls}" style="left:${left}%${width === undefined ? "" : `;width:${width}%`}"></i>`;
  const span = (cls, a, b) => bar(cls, x(Math.min(a, b)), Math.abs(a - b) * 25);

  function draw() {
    const a = data.models[pick.value];
    const b = other && other.value !== pick.value ? data.models[other.value] : null;
    let prevA = null;
    let prevB = null;
    for (const row of lines) {
      if (row.classList.contains("group")) {
        // Carry the line through the heading so that it stays unbroken.
        if (prevA) {
          row.querySelector(".plot").innerHTML =
            `<i class="fill" style="width:${x(prevA)}%"></i>${bar("run", x(prevA))}${prevB ? bar("run second", x(prevB)) : ""}`;
        }
        continue;
      }
      const ra = a.ratings[row.dataset.role];
      const rb = b && b.ratings[row.dataset.role];
      let html = `<i class="fill" style="width:${x(ra.level)}%"></i>${bar("run", x(ra.level))}`;
      if (prevA && prevA !== ra.level) html += span("step", prevA, ra.level);
      if (ra.self !== ra.level && !b) html += span("shift", ra.self, ra.level) + bar("own", x(ra.self));
      if (rb) {
        html += bar("run second", x(rb.level));
        if (prevB && prevB !== rb.level) html += span("step second", prevB, rb.level);
        prevB = rb.level;
      }
      prevA = ra.level;
      row.dataset.level = ra.level;
      row.querySelector(".plot").innerHTML = html;
      row.querySelector(".visually-hidden").textContent =
        data.levels[ra.level] + (rb ? `; ${b.name}: ${data.levels[rb.level]}` : "");
      row.querySelector(".grade").textContent = ra.grade;
      row.querySelector(".check").textContent = ra.check;
    }
    document.getElementById("assessed").textContent = a.assessed + (b && b.assessed !== a.assessed ? ` and ${b.assessed}` : "");
    for (const button of buttons) {
      const n = rows.filter((r) => r.dataset.level === button.dataset.level).length;
      button.querySelector(".count").textContent = n;
      button.disabled = n === 0;
    }
    for (const el of document.querySelectorAll(".k-second, .k-second-text")) el.hidden = !b;
    if (b) document.querySelector(".k-second-text").textContent = `${b.name}. Evidence and checks are for ${a.name}`;
    highlight();
  }

  function highlight() {
    for (const button of buttons) button.setAttribute("aria-pressed", String(button.dataset.level === active));
    // Heading rows have no level of their own, so they fade with any filter.
    for (const row of lines) row.classList.toggle("dim", active !== null && row.dataset.level !== active);
  }

  for (const button of buttons) {
    button.addEventListener("click", () => {
      active = active === button.dataset.level ? null : button.dataset.level;
      highlight();
    });
  }
  const change = () => { active = null; draw(); };
  pick.addEventListener("change", change);
  if (other) other.addEventListener("change", change);
  draw();
})();
