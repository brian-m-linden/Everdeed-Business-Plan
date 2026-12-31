(() => {
  const syncEverdeedShell = () => {
    const active = /^\/desk\/business-plans(?:\/|$)/.test(window.location.pathname);
    document.body?.classList.toggle("everdeed-business-plans-app", active);
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", syncEverdeedShell, { once: true });
  } else {
    syncEverdeedShell();
  }

  window.addEventListener("popstate", syncEverdeedShell);
  if (window.frappe?.router?.on) frappe.router.on("change", syncEverdeedShell);
})();
