/* Sync native light-specific CSS selectors with Chromium's system theme.
   No music data, persistence, IPC, remote requests or app reloads. */
(() => {
  const dark = window.matchMedia("(prefers-color-scheme: dark)");
  const root = document.documentElement;
  function update() {
    const tone = dark.matches ? "dark" : "light";
    if (root.dataset.themeTone !== tone) root.dataset.themeTone = tone;
  }
  dark.addEventListener("change", update);
  new MutationObserver(update).observe(root, {
    attributes: true,
    attributeFilter: ["data-theme-tone"]
  });
  update();
})();
