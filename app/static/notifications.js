// Polls /notifications and updates the unread-messages badge in the navbar.
(function () {
  const badge = document.getElementById("message_count");
  if (!badge) {
    return;
  }

  async function poll() {
    try {
      const response = await fetch(badge.dataset.notificationsUrl, {
        headers: { Accept: "application/json" },
      });
      if (!response.ok) {
        return;
      }
      for (const item of await response.json()) {
        if (item.name === "unread_message_count") {
          badge.textContent = item.data;
          badge.classList.toggle("d-none", item.data === 0);
        }
      }
    } catch (error) {
      // Network hiccup: try again on the next tick.
    }
  }

  setInterval(poll, 30000);
})();
