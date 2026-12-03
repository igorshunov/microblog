// "Copy" buttons: copy the text of the element named in data-copy-target to the clipboard.
(function () {
  document.querySelectorAll("[data-copy-target]").forEach(function (button) {
    button.addEventListener("click", async function () {
      const source = document.getElementById(button.dataset.copyTarget);
      const text = "value" in source ? source.value : source.textContent;
      try {
        await navigator.clipboard.writeText(text);
        const label = button.textContent;
        button.textContent = "✓";
        setTimeout(function () {
          button.textContent = label;
        }, 1500);
      } catch (error) {
        // Clipboard not available (plain HTTP): the text stays selectable by hand.
      }
    });
  });
})();
