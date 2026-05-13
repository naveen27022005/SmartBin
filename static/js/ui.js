export function openModal({ title, subtitle, bodyHtml }) {
  let backdrop = document.getElementById("modal-backdrop");
  if (!backdrop) {
    backdrop = document.createElement("div");
    backdrop.id = "modal-backdrop";
    backdrop.className = "modal-backdrop";
    document.body.appendChild(backdrop);
  }
  backdrop.innerHTML = `
    <div class="modal" role="dialog" aria-modal="true">
      <div class="modal-hd">
        <div>
          <h3>${title}</h3>
          <p>${subtitle || ""}</p>
        </div>
        <button class="btn" id="modal-close" type="button">Close</button>
      </div>
      <div class="modal-bd">${bodyHtml}</div>
      <div class="modal-ft">
        <button class="btn" id="modal-close2" type="button">Close</button>
      </div>
    </div>
  `;
  function close() {
    backdrop.classList.remove("open");
    backdrop.innerHTML = "";
  }
  backdrop.classList.add("open");
  backdrop.addEventListener("click", (e) => {
    if (e.target === backdrop) close();
  });
  backdrop.querySelector("#modal-close")?.addEventListener("click", close);
  backdrop.querySelector("#modal-close2")?.addEventListener("click", close);
  document.addEventListener(
    "keydown",
    (e) => {
      if (e.key === "Escape") close();
    },
    { once: true }
  );
  return { close };
}

