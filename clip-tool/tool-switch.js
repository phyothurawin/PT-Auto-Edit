(() => {
  const buttons = Array.from(document.querySelectorAll("[data-pt-open]"));
  const status = document.getElementById("pt-status");
  for (const button of buttons) {
    button.hidden = false;
    button.addEventListener("click", async () => {
      buttons.forEach(b => b.disabled = true);
      let leaving = false;
      try {
        if (status) status.textContent = "Opening " + (button.dataset.ptOpen === "edit" ? "Edit Tool" : "Livestream Clip Tool") + "…";
        const response = await fetch("/desktop/open/" + button.dataset.ptOpen, {method:"POST"});
        const result = await response.json();
        if (!response.ok) throw Error(result.error || "Could not open the tool.");
        if (window.prepareToolSwitch && !(await window.prepareToolSwitch())) return;
        if (location.pathname === "/" || location.pathname === "/editor") {
          try { sessionStorage.setItem("pt-return", location.pathname + location.search + location.hash); } catch {}
        }
        location.assign(result.url);
        leaving = true;
      } catch (error) {
        if (status) status.textContent = error.message;
        else alert(error.message);
      } finally {
        if (!leaving) buttons.forEach(b => b.disabled = false);
      }
    });
  }
  window.addEventListener("pageshow", () => {
    buttons.forEach(b => b.disabled = false);
    if (status) status.textContent = "";
  });
})();
