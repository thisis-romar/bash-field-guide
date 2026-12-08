"use strict";

const player = document.querySelector("[data-player]");
if (player) {
  const sections = new Map(
    [...document.querySelectorAll("[data-transcript-chapter]")]
      .map((section) => [section.dataset.transcriptChapter, section])
  );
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
    const control = anchor.matches("[data-seek]") ? anchor : anchor.querySelector("[data-seek]");
    if (control) seek(Number(control.dataset.seek));
  }

  for (const control of document.querySelectorAll("[data-seek]")) {
    control.addEventListener("click", (event) => {
      if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      const target = document.getElementById(control.hash.slice(1));
      const number = /^#chapter-(\d+)$/.exec(control.hash)?.[1];
      const panel = sections.get(number) ?? target?.closest("details");
      if (panel) panel.open = true;
      if (control.hash) history.replaceState(null, "", control.hash);
      seek(Number(control.dataset.seek));
      if (control.hasAttribute("data-play-from")) player.play().catch(() => {});
      if (control.closest(".passage") && !control.closest("[data-transcript-chapter]")) {
        player.scrollIntoView({block: "nearest"});
      }
    });
  }

  seekHash();
  window.addEventListener("hashchange", seekHash);

  const words = [...document.querySelectorAll("[data-word-start]")].map((node) => ({
    node, start: Number(node.dataset.wordStart), end: Number(node.dataset.wordEnd),
  }));
  const passages = [...document.querySelectorAll("[data-transcript-chapter] .passage [data-play-from]")]
    .map((control) => ({node: control.closest(".passage"), start: Number(control.dataset.seek)}));
  let activePassage = null;
  let highlighted = null;
  let animation = null;

  function latestAt(items, now) {
    let low = 0;
    let high = items.length;
    while (low < high) {
      const middle = Math.floor((low + high) / 2);
      if (items[middle].start <= now) low = middle + 1;
      else high = middle;
    }
    return items[low - 1] ?? null;
  }

  function syncTranscript() {
    const now = pending ?? Math.round(player.currentTime * 1000);
    const passage = latestAt(passages, now);
    if (passage !== activePassage) {
      activePassage?.node.removeAttribute("aria-current");
      passage?.node.setAttribute("aria-current", "true");
      activePassage = passage;
    }

    const word = latestAt(words, now);
    const spoken = word && now < word.end ? word : null;
    if (spoken === highlighted) return;
    highlighted?.node.classList.remove("is-spoken");
    highlighted = spoken;
    highlighted?.node.classList.add("is-spoken");
  }

  function followPlayback() {
    syncTranscript();
    animation = requestAnimationFrame(followPlayback);
  }

  if (words.length) {
    player.addEventListener("play", () => {
      if (animation === null) followPlayback();
    });
    for (const event of ["pause", "ended"]) {
      player.addEventListener(event, () => {
        if (animation !== null) cancelAnimationFrame(animation);
        animation = null;
        syncTranscript();
      });
    }
    for (const event of ["loadedmetadata", "seeking", "seeked", "timeupdate"]) {
      player.addEventListener(event, syncTranscript);
    }
    syncTranscript();
  }

  const course = document.querySelector("[data-course-player]");
  if (course) {
    const duration = Number(course.dataset.coursePlayer);
    const rail = course.querySelector(".chapter-rail");
    const markers = [...rail.querySelectorAll("[data-chapter-marker]")];
    const choices = [...course.querySelectorAll("[data-chapter-choice]")];
    const starts = choices.map((choice) => Number(choice.dataset.seek));
    const label = course.querySelector("[data-current-chapter]");
    const alternate = course.querySelector("[data-alternate-player]");
    const alternatePage = alternate.getAttribute("href").split("#")[0];
    const transcript = course.querySelector("[data-chapter-transcript]");
    let active = -1;

    function syncChapters(event) {
      const now = pending ?? Math.max(0, Math.round(player.currentTime * 1000));
      rail.style.setProperty("--course-progress", `${Math.min(100, 100 * now / duration)}%`);
      const later = starts.findIndex((start) => start > now);
      const next = later === -1 ? starts.length - 1 : later - 1;
      if (next === active && event?.type !== "play" && event?.type !== "seeking") return;

      const previous = Math.max(0, active);
      choices[previous].removeAttribute("aria-current");
      markers[previous].removeAttribute("aria-current");
      active = next;
      const choice = choices[active];
      const number = choice.dataset.chapterChoice;
      choice.setAttribute("aria-current", "true");
      markers[active].setAttribute("aria-current", "true");
      label.textContent = `Chapter ${number} · ${choice.querySelector("[data-chapter-name]").textContent}`;
      alternate.href = alternatePage + choice.hash;
      const section = sections.get(number);
      if (section) {
        section.open = true;
        transcript.href = "#" + section.id;
      } else {
        transcript.href = `chapter-${number.padStart(2, "0")}.html#chapter-transcript`;
      }
    }

    transcript.addEventListener("click", (event) => {
      if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      const section = sections.get(choices[active].dataset.chapterChoice);
      if (!section) return;
      event.preventDefault();
      section.open = true;
      const target = highlighted?.node ?? activePassage?.node.querySelector("p[tabindex]");
      const current = target && section.contains(target) ? target : section.querySelector("summary");
      (current.closest("p") ?? current).focus({preventScroll: true});
      current.scrollIntoView({block: "center"});
    });

    for (const event of ["loadedmetadata", "play", "timeupdate", "seeking", "seeked"]) {
      player.addEventListener(event, syncChapters);
    }
    syncChapters();
  }

  const narration = player.querySelector("[data-word-track]")?.track;
  const readAlong = document.querySelector("[data-read-along]");
  if (narration && readAlong) {
    narration.addEventListener("cuechange", () => {
      const cue = narration.activeCues?.[0];
      if (cue) readAlong.replaceChildren(cue.getCueAsHTML());
      else readAlong.replaceChildren();
    });
    narration.mode = "hidden";
  }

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
