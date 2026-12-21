(() => {
  const buttons = document.querySelectorAll("[data-copy]");
  if (!buttons.length) return;

  const copyText = async (text) => {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(text);
      return;
    }
    const area = document.createElement("textarea");
    area.value = text;
    area.setAttribute("readonly", "");
    area.style.position = "fixed";
    area.style.opacity = "0";
    document.body.appendChild(area);
    area.select();
    document.execCommand("copy");
    area.remove();
  };

  buttons.forEach((button) => {
    const pre = button.closest(".code-wrap")?.querySelector("pre code");
    if (!pre) return;
    button.hidden = false;
    let timer;
    button.addEventListener("click", async () => {
      try {
        await copyText(pre.textContent.trim());
        button.textContent = "Copied";
      } catch {
        button.textContent = "Select and copy";
      }
      clearTimeout(timer);
      timer = window.setTimeout(() => {
        button.textContent = "Copy";
      }, 1800);
    });
  });
})();
