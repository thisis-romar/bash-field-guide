(() => {
  const film = document.getElementById('film');
  const {figures, lessons, demos} = JSON.parse(document.getElementById('film-data').textContent);
  const figureBox = document.getElementById('figure-now');
  const sourceBox = document.getElementById('source-now');
  const demoBox = document.getElementById('demo-now');
  let figure, lesson, demo;
  const stamp = n => Math.floor(n / 60) + ':' + String(n % 60).padStart(2, '0');
  function node(tag, value) {
    const el = document.createElement(tag);
    el.textContent = value;
    return el;
  }
  function link(url, title) {
    const a = node('a', title);
    a.href = url;
    a.target = '_blank';
    a.rel = 'noopener';
    return a;
  }
  function update() {
    const ms = Math.round(film.currentTime * 1000);
    const at = row => !film.ended && row.start <= ms && ms < row.end;
    const nextDemo = demos.find(at);
    if (nextDemo !== demo) {
      demo = nextDemo;
      demoBox.replaceChildren();
      demoBox.hidden = !demo;
      if (demo) {
        const run = link('terminal/index.html?example=' + demo.id, 'Run this example in Bash');
        demoBox.append(node('strong', demo.title), node('p',''), run);
      }
    }
    const nextFigure = demo ? undefined : figures.find(at);
    if (nextFigure !== figure) {
      figure = nextFigure;
      figureBox.replaceChildren();
      figureBox.hidden = !figure;
      if (figure) {
        const imageLink = link(figure.image, '');
        const img = document.createElement('img');
        img.src = figure.image;
        img.alt = figure.alt;
        imageLink.append(img);
        const info = node('div', '');
        info.append(node('strong', figure.title), node('p', figure.course),
          link(figure.url, figure.lesson + ' · ' + stamp(figure.time)));
        figureBox.append(imageLink, info);
      }
    }
    const nextLesson = lessons.find(at);
    if (nextLesson !== lesson) {
      lesson = nextLesson;
      sourceBox.replaceChildren();
      sourceBox.hidden = !lesson;
      if (lesson) {
        sourceBox.append(node('strong', lesson.lesson), node('p', lesson.course));
        lesson.times.forEach((tick, i) => {
          if (i) sourceBox.append(' · ');
          sourceBox.append(link(tick.url, stamp(tick.time) + (tick.count > 1 ? ' ×' + tick.count : '')));
        });
      }
    }
  }
  function readHash() {
    const match = /^#t=(\d+(?:\.\d+)?)$/.exec(location.hash);
    if (match && film.readyState) film.currentTime = Math.min(Number(match[1]), film.duration);
  }
  for (const name of ['loadedmetadata', 'seeking', 'seeked', 'timeupdate', 'ended']) film.addEventListener(name, update);
  film.addEventListener('loadedmetadata', readHash);
  window.addEventListener('hashchange', readHash);
  if (film.readyState) readHash();
  document.addEventListener('click', event => {
    const a = event.target.closest('a[data-seek]');
    if (!a || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    const ms = Number(a.dataset.seek);
    history.pushState(null, '', '#t=' + ms / 1000);
    if (film.readyState) film.currentTime = ms / 1000;
    film.play().catch(() => {});
    film.scrollIntoView({block:'start'});
  });
})();
