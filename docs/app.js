"use strict";

document.documentElement.classList.add("js");

// Keep every panel readable if scripting is unavailable.
document.querySelectorAll("[data-tabs]").forEach((group, groupIndex) => {
  const list = group.querySelector(".tab-list");
  const tabs = Array.from(list.querySelectorAll("[data-tab]"));
  const vertical = list.classList.contains("example-tabs");
  list.setAttribute("role", "tablist");
  list.setAttribute("aria-orientation", vertical ? "vertical" : "horizontal");
  const select = (selected, focus = false) => {
    tabs.forEach((tab) => {
      const active = tab === selected;
      tab.setAttribute("aria-selected", String(active));
      tab.tabIndex = active ? 0 : -1;
      document.getElementById(tab.dataset.tab).hidden = !active;
    });
    if (focus) selected.focus({ preventScroll: true });
  };
  tabs.forEach((tab, index) => {
    const panel = document.getElementById(tab.dataset.tab);
    tab.id = `tab-${groupIndex}-${index}`;
    tab.setAttribute("role", "tab");
    tab.setAttribute("aria-controls", panel.id);
    panel.setAttribute("role", "tabpanel");
    panel.setAttribute("aria-labelledby", tab.id);
    panel.tabIndex = 0;
    tab.addEventListener("click", () => select(tab));
    tab.addEventListener("keydown", (event) => {
      let next;
      if (event.key === (vertical ? "ArrowDown" : "ArrowRight")) next = (index + 1) % tabs.length;
      if (event.key === (vertical ? "ArrowUp" : "ArrowLeft")) next = (index - 1 + tabs.length) % tabs.length;
      if (event.key === "Home") next = 0;
      if (event.key === "End") next = tabs.length - 1;
      if (next !== undefined) {
        event.preventDefault();
        select(tabs[next], true);
      }
    });
  });
  select(tabs[0]);
});

const menuButton = document.querySelector(".menu-toggle");
const navigation = document.getElementById("site-nav");
const closeMenu = (restoreFocus = false) => {
  navigation.classList.remove("is-open");
  menuButton.setAttribute("aria-expanded", "false");
  if (restoreFocus) menuButton.focus();
};
menuButton.addEventListener("click", () => {
  const open = menuButton.getAttribute("aria-expanded") !== "true";
  menuButton.setAttribute("aria-expanded", String(open));
  navigation.classList.toggle("is-open", open);
});
navigation.querySelectorAll('a[href^="#"]').forEach((link) => {
  link.addEventListener("click", () => closeMenu());
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && navigation.classList.contains("is-open")) closeMenu(true);
});
document.addEventListener("click", (event) => {
  if (!event.target.closest(".site-header")) closeMenu();
});
window.matchMedia("(min-width: 851px)").addEventListener("change", () => closeMenu());

const figureDialog = document.getElementById("figure-dialog");
const dialogImage = document.getElementById("dialog-image");
const figureViewport = document.querySelector(".dialog-image-wrap");
const zoomIn = document.getElementById("zoom-in");
const zoomOut = document.getElementById("zoom-out");
const zoomFit = document.getElementById("zoom-fit");
const zoomLevel = document.getElementById("zoom-level");
let figureTrigger;
let figureScale = 1;

function setFigureScale(value, resetPosition = false) {
  const previous = figureScale;
  figureScale = Math.max(1, Math.min(4, value));
  const width = figureViewport.clientWidth;
  const centreX = figureViewport.scrollLeft + width / 2;
  const centreY = figureViewport.scrollTop + figureViewport.clientHeight / 2;
  dialogImage.style.setProperty("--figure-width", `${width * figureScale}px`);
  zoomLevel.value = `${Math.round(figureScale * 100)}%`;
  zoomOut.disabled = figureScale <= 1;
  zoomIn.disabled = figureScale >= 4;
  figureViewport.scrollTo({
    left: resetPosition ? 0 : centreX * figureScale / previous - width / 2,
    top: resetPosition ? 0 : centreY * figureScale / previous - figureViewport.clientHeight / 2,
    behavior: "instant",
  });
}
zoomIn.addEventListener("click", () => setFigureScale(figureScale + .5));
zoomOut.addEventListener("click", () => setFigureScale(figureScale - .5));
zoomFit.addEventListener("click", () => setFigureScale(1, true));
window.addEventListener("resize", () => {
  if (figureDialog.open) setFigureScale(figureScale, true);
});

document.querySelectorAll("[data-figure]").forEach((link) => {
  link.addEventListener("click", (event) => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || typeof figureDialog.showModal !== "function") return;
    event.preventDefault();
    figureTrigger = link;
    document.getElementById("figure-dialog-title").textContent = link.dataset.title;
    document.getElementById("dialog-caption").textContent = link.dataset.caption;
    // Use the responsive image source in the figure dialog.
    dialogImage.src = link.querySelector("img").currentSrc || link.href;
    dialogImage.alt = link.querySelector("img").alt;
    document.getElementById("original-figure").href = dialogImage.src;
    document.body.classList.add("modal-open");
    figureDialog.showModal();
    setFigureScale(1, true);
    document.getElementById("close-figure").focus();
  });
});
document.getElementById("close-figure").addEventListener("click", () => figureDialog.close());
figureDialog.addEventListener("click", (event) => {
  const bounds = figureDialog.getBoundingClientRect();
  if (event.target === figureDialog && (event.clientX < bounds.left || event.clientX > bounds.right || event.clientY < bounds.top || event.clientY > bounds.bottom)) figureDialog.close();
});
figureDialog.addEventListener("close", () => {
  document.body.classList.remove("modal-open");
  if (figureTrigger) figureTrigger.focus({ preventScroll: true });
});

const copyStatus = document.getElementById("copy-status");
let statusTimer;
function announce(message) {
  window.clearTimeout(statusTimer);
  copyStatus.textContent = message;
  statusTimer = window.setTimeout(() => { copyStatus.textContent = ""; }, 5000);
}
document.querySelectorAll("[data-copy]").forEach((button) => {
  button.addEventListener("click", async () => {
    const source = document.getElementById(button.dataset.copy);
    const text = source.textContent.trim();
    let copied = false;
    try {
      if (navigator.clipboard && window.isSecureContext) {
        await navigator.clipboard.writeText(text);
        copied = true;
      }
    } catch (_) { /* Local-file and browser permissions may require the fallback. */ }
    if (!copied) {
      const field = document.createElement("textarea");
      field.value = text;
      field.setAttribute("readonly", "");
      field.style.cssText = "position:fixed;top:0;left:0;width:1px;height:1px;opacity:0";
      document.body.appendChild(field);
      field.select();
      try { copied = document.execCommand("copy"); } catch (_) { copied = false; }
      field.remove();
      button.focus({ preventScroll: true });
    }
    if (copied) {
      announce(button.dataset.copy === "bibtex" ? "BibTeX copied." : "Command copied.");
    } else {
      const range = document.createRange();
      range.selectNodeContents(source);
      const selection = window.getSelection();
      selection.removeAllRanges();
      selection.addRange(range);
      announce("Text selected. Use your browser’s Copy command.");
    }
  });
});
