/* Use the audio clock for both the full recording and the chapter cut from it. */
(() => {
  'use strict';
  const templates = Array.from(document.querySelectorAll('template[data-figure-chapter]'));
  const originals = templates.length
    ? templates.map(template => template.content.firstElementChild)
    : Array.from(document.querySelectorAll('.passage .lesson-figure'));
  const figures = originals.map(element => ({
    id: element.id.slice('figure-'.length),
    chapter: Number(element.dataset.chapter),
    start: Number(element.dataset.startMs),
    end: Number(element.dataset.endMs),
    element,
  })).sort((a, b) => a.start - b.start);

  let activeView;
  let fullView;

  function clock(seconds) {
    const whole = Math.max(0, Math.floor(seconds));
    const minutes = Math.floor(whole / 60);
    const last = String(whole % 60).padStart(2, '0');
    return minutes >= 60
      ? `${Math.floor(minutes / 60)}:${String(minutes % 60).padStart(2, '0')}:${last}`
      : `${minutes}:${last}`;
  }

  function attach(panel) {
    const audio = document.getElementById(panel.dataset.audio);
    const chapter = Number(panel.dataset.chapter);
    const offset = Number(panel.dataset.offset);
    const entries = chapter ? figures.filter(f => f.chapter === chapter) : figures;
    const stage = panel.querySelector('.figure-stage');
    const status = panel.querySelector('.figure-status');
    const previous = panel.querySelector('[data-previous]');
    const next = panel.querySelector('[data-next]');
    const localSeconds = ms => Math.max(0, ms / 1000 - offset);
    let engaged = false;
    let pending = null;
    let displayed, before, after, preload;

    function render() {
      const position = pending ?? Math.round((audio.currentTime + offset) * 1000);
      const index = entries.findIndex(f => f.end > position);
      const candidate = entries[index];
      const current = engaged && !audio.ended && candidate?.start <= position ? candidate : null;
      before = index < 0 ? entries[entries.length - 1] : entries[index - 1];
      after = current ? entries[index + 1] : candidate;
      previous.disabled = !before;
      next.disabled = !after;

      if (current !== displayed) {
        stage.replaceChildren();
        if (current) {
          const copy = current.element.cloneNode(true);
          copy.removeAttribute('id');
          copy.dataset.activeFigure = current.id;
          copy.querySelector('.figure-narration').remove();
          copy.querySelector('img').loading = 'eager';
          for (const link of copy.querySelectorAll('a')) {
            link.target = '_blank';
            link.rel = 'noopener';
          }
          stage.append(copy);
        }
        displayed = current;
      }
      const label = current ? `Figure ${index + 1} of ${entries.length}`
        : after ? `Next figure at ${clock(localSeconds(after.start))}` : 'End of figures';
      if (status.textContent !== label) status.textContent = label;
      if (engaged && after) {
        const url = after.element.querySelector('img').getAttribute('src');
        if (!preload) preload = new Image();
        if (preload.getAttribute('src') !== url) preload.src = url;
      }
    }

    function activate() {
      if (activeView !== view) {
        activeView?.release();
        activeView = view;
      }
      engaged = true;
    }

    function seek(ms, play = false) {
      activate();
      if (audio.readyState === 0) {
        pending = ms;
        audio.preload = 'metadata';
        if (audio.networkState === audio.NETWORK_EMPTY) audio.load();
      } else {
        audio.currentTime = localSeconds(ms);
      }
      render();
      if (play) audio.play().catch(error => {
        if (error.name !== 'AbortError') status.textContent = 'Press Play to start the recording.';
      });
    }

    const view = {audio, seek, release() {
      engaged = false;
      pending = null;
      audio.pause();
      render();
    }};
    if (!chapter) fullView = view;
    previous.addEventListener('click', () => { if (before) seek(before.start); });
    next.addEventListener('click', () => { if (after) seek(after.start); });
    audio.addEventListener('loadedmetadata', () => {
      if (pending !== null) {
        audio.currentTime = localSeconds(pending);
        pending = null;
      }
      render();
    });
    for (const event of ['play', 'seeking']) {
      audio.addEventListener(event, () => { activate(); render(); });
    }
    for (const event of ['timeupdate', 'seeked', 'pause', 'ended', 'ratechange']) {
      audio.addEventListener(event, render);
    }
    // Metadata cue changes follow native playback speed and seeks, including background tabs.
    // The media events above also cover players without a metadata cue implementation.
    if (typeof VTTCue === 'function' && typeof audio.addTextTrack === 'function') {
      const track = audio.addTextTrack('metadata', 'Bash figures');
      track.mode = 'hidden';
      for (const f of entries) track.addCue(new VTTCue(localSeconds(f.start), localSeconds(f.end), f.id));
      track.addEventListener('cuechange', render);
    }
    render();
    panel.hidden = false;
  }

  document.querySelectorAll('.synced-figures').forEach(attach);
  if (!fullView) return;

  function revealPlayer() {
    fullView.audio.focus({preventScroll: true});
    document.getElementById('recording').scrollIntoView({block: 'start'});
  }
  document.addEventListener('click', event => {
    if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey ||
        event.shiftKey || event.altKey) return;
    const link = event.target.closest('a[data-narration-ms]');
    if (link) {
      event.preventDefault();
      fullView.seek(Number(link.dataset.narrationMs), true);
      revealPlayer();
    } else if (event.target.closest('button[data-play]') && !fullView.audio.paused) {
      revealPlayer();
    }
  });
  const requested = new URLSearchParams(location.search).get('figure');
  const entry = figures.find(f => f.id === requested);
  if (entry) fullView.seek(entry.start);
})();
