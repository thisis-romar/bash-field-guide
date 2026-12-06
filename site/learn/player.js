"use strict";

const player = document.querySelector("[data-player]");
if (player) {
  let pending = null;
  const seek = (milliseconds) => {
    if (player.readyState < 1) {
      pending = milliseconds;
    } else {
      player.currentTime = milliseconds / 1000;
    }
  };

  player.addEventListener("loadedmetadata", () => {
    if (pending !== null) {
      seek(pending);
      pending = null;
    }
  });

  function seekHash() {
    let id;
    try {
      id = decodeURIComponent(location.hash.slice(1));
    } catch {
      return;
    }
    const anchor = document.getElementById(id);
    if (!anchor) return;
    const details = anchor.closest("details");
    if (details) details.open = true;
    const control = anchor.querySelector("[data-seek]");
    if (control) seek(Number(control.dataset.seek));
  }

  for (const control of document.querySelectorAll("[data-seek]")) {
    control.addEventListener("click", (event) => {
      if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      const target = document.getElementById(control.hash.slice(1));
      const panel = target?.closest("details");
      if (panel) panel.open = true;
      if (control.hash) history.replaceState(null, "", control.hash);
      seek(Number(control.dataset.seek));
      if (control.closest(".passage")) player.scrollIntoView({block: "nearest"});
    });
  }

  seekHash();
  window.addEventListener("hashchange", seekHash);

  const source = document.querySelector("#sync-figures");
  const frame = document.querySelector(".now-figure");
  if (source && frame) {
    const figures = JSON.parse(source.textContent);
    const image = frame.querySelector("img");
    const title = frame.querySelector("strong");
    const citation = frame.querySelector("a");
    let active = null;
    function syncFigure() {
      const ms = player.currentTime * 1000;
      const next = figures.find((item) => item.start <= ms && item.end > ms) ?? null;
      if (next === active) return;
      active = next;
      frame.hidden = next === null;
      if (!next) return;
      image.src = next.image;
      image.alt = next.alt;
      title.textContent = next.title;
      citation.href = next.source;
      citation.textContent = next.label;
    }
    player.addEventListener("timeupdate", syncFigure);
    player.addEventListener("seeked", syncFigure);
  }
}

const filter = document.querySelector("#filter");
if (filter) {
  const rows = [...document.querySelectorAll("[data-term]")];
  const status = document.querySelector("#search-status");
  filter.addEventListener("input", () => {
    const query = filter.value.trim().toLowerCase();
    let visible = 0;
    for (const row of rows) {
      row.hidden = !row.dataset.term.toLowerCase().includes(query);
      if (!row.hidden) visible += 1;
    }
    status.textContent = query ? `${visible} matching commands` : "";
  });
}
