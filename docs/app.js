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
window.matchMedia("(min-width: 1051px)").addEventListener("change", () => closeMenu());

const sectionLinks = Array.from(navigation.querySelectorAll('a[href^="#"]'))
  .map((link) => ({ link, section: document.getElementById(link.hash.slice(1)) }))
  .filter(({ section }) => section);
function markCurrentSection(id) {
  sectionLinks.forEach(({ link, section }) => {
    if (section.id === id) link.setAttribute("aria-current", "location");
    else link.removeAttribute("aria-current");
  });
}
function updateCurrentSection() {
  const readingLine = Math.max(document.querySelector(".site-header").getBoundingClientRect().bottom + 24, innerHeight * .3);
  const current = sectionLinks.filter(({ section }) => section.getBoundingClientRect().top <= readingLine).at(-1);
  markCurrentSection(current?.section.id);
}
let sectionFrame;
function scheduleCurrentSection() {
  if (sectionFrame) return;
  sectionFrame = requestAnimationFrame(() => {
    sectionFrame = undefined;
    updateCurrentSection();
  });
}
window.addEventListener("scroll", scheduleCurrentSection, { passive: true });
window.addEventListener("resize", scheduleCurrentSection);
window.addEventListener("pageshow", scheduleCurrentSection);
window.addEventListener("hashchange", () => {
  const target = sectionLinks.find(({ link }) => link.hash === location.hash);
  if (target) markCurrentSection(target.section.id);
  else updateCurrentSection();
});
updateCurrentSection();

const figureDialog = document.getElementById("figure-dialog");
const dialogImage = document.getElementById("dialog-image");
const figureViewport = document.querySelector(".dialog-image-wrap");
const zoomIn = document.getElementById("zoom-in");
const zoomOut = document.getElementById("zoom-out");
const zoomFit = document.getElementById("zoom-fit");
const zoomOverview = document.getElementById("zoom-overview");
const zoomLevel = document.getElementById("zoom-level");
let figureTrigger;
let figureScale = 1;
let figureMode = "width";
let figureLoad = 0;
let figureReady = false;
let figureSize;
let figureResizeFrame;

function minimumFigureScale() {
  return Math.min(1, figureViewport.clientHeight * dialogImage.naturalWidth /
    (figureViewport.clientWidth * dialogImage.naturalHeight));
}
function figureCentre() {
  if (!figureSize) return { x: .5, y: .5 };
  return {
    x: figureSize.width <= figureSize.viewWidth ? .5 :
      (figureViewport.scrollLeft + figureSize.viewWidth / 2) / figureSize.width,
    y: figureSize.height <= figureSize.viewHeight ? .5 :
      (figureViewport.scrollTop + figureSize.viewHeight / 2) / figureSize.height,
  };
}
function setFigureScale(value, resetPosition = false, centre = figureCentre()) {
  if (!figureReady || !figureDialog.open) return;
  // Repeat after layout so scrollbar space is included in the fitted width.
  for (let pass = 0; pass < 3; pass += 1) {
    const width = figureViewport.clientWidth;
    const height = figureViewport.clientHeight;
    if (!width || !height) return;
    const minimum = minimumFigureScale();
    figureScale = Math.max(minimum, Math.min(4, figureMode === "overview" ? minimum : value));
    dialogImage.style.setProperty("--figure-width", `${width * figureScale}px`);
    if (figureViewport.clientWidth === width && figureViewport.clientHeight === height) break;
  }
  const imageBounds = dialogImage.getBoundingClientRect();
  figureSize = {
    width: imageBounds.width, height: imageBounds.height,
    viewWidth: figureViewport.clientWidth, viewHeight: figureViewport.clientHeight,
  };
  zoomLevel.value = `${Math.round(figureScale * 100)}%`;
  zoomOut.disabled = figureScale <= minimumFigureScale() + .000001;
  zoomIn.disabled = figureScale >= 4;
  zoomFit.disabled = false;
  if (zoomOverview) zoomOverview.disabled = false;
  figureViewport.scrollTo({
    left: resetPosition ? 0 : centre.x * figureSize.width - figureSize.viewWidth / 2,
    top: resetPosition ? 0 : centre.y * figureSize.height - figureSize.viewHeight / 2,
    behavior: "instant",
  });
}
function figureSource() {
  const wide = figureTrigger.dataset.wideSrc;
  return new URL(wide && matchMedia("(orientation: landscape)").matches ? wide :
    figureTrigger.querySelector("img").currentSrc || figureTrigger.href, document.baseURI).href;
}
async function prepareFigure(resetPosition = false) {
  const load = ++figureLoad;
  const centre = figureCentre();
  const source = figureSource();
  figureReady = false;
  figureViewport.setAttribute("aria-busy", "true");
  [zoomIn, zoomOut, zoomFit, zoomOverview].filter(Boolean).forEach((button) => { button.disabled = true; });
  if (dialogImage.src !== source) {
    dialogImage.style.visibility = "hidden";
    dialogImage.src = source;
  }
  dialogImage.alt = figureTrigger.querySelector("img").alt;
  document.getElementById("original-figure").href = source;
  try {
    await dialogImage.decode();
  } catch (_) {
    if (load !== figureLoad || !figureDialog.open) return;
    zoomLevel.value = "—";
    figureViewport.setAttribute("aria-busy", "false");
    dialogImage.style.visibility = "";
    return;
  }
  if (load !== figureLoad || !figureDialog.open) return;
  figureReady = dialogImage.naturalWidth > 0 && dialogImage.naturalHeight > 0;
  figureViewport.setAttribute("aria-busy", "false");
  dialogImage.style.visibility = "";
  setFigureScale(figureMode === "width" ? 1 : figureScale, resetPosition, centre);
}
zoomIn.addEventListener("click", () => {
  figureMode = "zoom";
  setFigureScale(figureScale < 1 ? 1 : figureScale + .5);
});
zoomOut.addEventListener("click", () => {
  figureMode = "zoom";
  setFigureScale(figureScale <= 1 ? minimumFigureScale() : Math.max(1, figureScale - .5));
});
zoomFit.addEventListener("click", () => {
  figureMode = "width";
  setFigureScale(1, true);
});
zoomOverview?.addEventListener("click", () => {
  figureMode = "overview";
  setFigureScale(minimumFigureScale(), true);
});
window.addEventListener("resize", () => {
  cancelAnimationFrame(figureResizeFrame);
  figureResizeFrame = requestAnimationFrame(() => {
    if (figureDialog.open) prepareFigure();
  });
});

document.querySelectorAll("[data-figure]").forEach((link) => {
  link.addEventListener("click", (event) => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || typeof figureDialog.showModal !== "function") return;
    event.preventDefault();
    figureTrigger = link;
    document.getElementById("figure-dialog-title").textContent = link.dataset.title;
    document.getElementById("dialog-caption").textContent = link.dataset.caption;
    figureMode = "width";
    figureScale = 1;
    figureSize = undefined;
    document.body.classList.add("modal-open");
    figureDialog.showModal();
    document.getElementById("close-figure").focus();
    prepareFigure(true);
  });
});
document.getElementById("close-figure").addEventListener("click", () => figureDialog.close());
figureDialog.addEventListener("click", (event) => {
  const bounds = figureDialog.getBoundingClientRect();
  if (event.target === figureDialog && (event.clientX < bounds.left || event.clientX > bounds.right || event.clientY < bounds.top || event.clientY > bounds.bottom)) figureDialog.close();
});
figureDialog.addEventListener("close", () => {
  figureLoad += 1;
  figureReady = false;
  cancelAnimationFrame(figureResizeFrame);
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
      for (let ancestor = source.parentElement; ancestor; ancestor = ancestor.parentElement) {
        if (ancestor.tagName === "DETAILS") ancestor.open = true;
      }
      const range = document.createRange();
      range.selectNodeContents(source);
      const selection = window.getSelection();
      selection.removeAllRanges();
      selection.addRange(range);
      announce("Text selected. Use your browser’s Copy command.");
    }
  });
});
