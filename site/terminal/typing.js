(() => {
  const get = (id) => document.getElementById(id);
  const data = JSON.parse(get('typing-data').textContent);
  if (!data?.lessons.length) {
    get('load-error').hidden = false;
    return;
  }

  const params = new URLSearchParams(location.search);
  const requestedLesson = params.get('example');
  if (data.shellOnly.includes(requestedLesson)) {
    location.replace('lab.html' + location.search + location.hash);
    return;
  }

  const lessons = data.lessons;
  const terms = Object.entries(data.terms);
  const rounds = [];
  const firstRoundByTerm = new Map();
  for (const lesson of lessons) {
    lesson.rounds.forEach((round, number) => {
      Object.assign(round, {
        index: rounds.length,
        key: lesson.id + ':' + (number + 1),
        number: number + 1,
        lesson,
      });
      rounds.push(round);
      for (const term of round.terms) {
        if (!firstRoundByTerm.has(term)) firstRoundByTerm.set(term, round);
      }
    });
  }

  const storageKey = 'bash-field-guide.typing.v1';
  let saved = {};
  try {
    saved = JSON.parse(localStorage.getItem(storageKey)) || {};
  } catch {
    // The game can still run when browser storage is unavailable.
  }
  const savedKeys = new Set(Array.isArray(saved.cleared) ? saved.cleared : []);
  const cleared = new Set(rounds.filter((round) => savedKeys.has(round.key)).map((round) => round.key));
  const practiced = new Set(rounds.filter((round) => cleared.has(round.key)).flatMap((round) => round.terms));
  let streak = Number.isInteger(saved.streak) ? Math.max(0, saved.streak) : 0;
  let best = Number.isInteger(saved.best) ? Math.max(streak, saved.best) : streak;
  let mode = saved.mode === 'recall' ? 'recall' : 'copy';
  let libraryView = 'lessons';
  let active;
  let selectedTerm;
  let attempt;

  const editor = get('command');
  const feedback = get('feedback');
  const target = get('target');
  const search = get('search');
  const list = get('library-list');
  const courseProgress = get('course-progress');
  courseProgress.max = rounds.length;

  function save() {
    try {
      localStorage.setItem(storageKey, JSON.stringify({
        cleared: [...cleared],
        streak,
        best,
        mode,
        last: active.key,
      }));
    } catch {
      // Progress remains available in this tab.
    }
  }

  function updateStats() {
    get('round-count').textContent = cleared.size + ' / ' + rounds.length;
    courseProgress.value = cleared.size;
    get('term-count').textContent = practiced.size + ' / ' + terms.length;
    get('streak').textContent = streak + (streak === 1 ? ' round' : ' rounds');
    get('best-streak').textContent = 'Best ' + best;
    get('accuracy').textContent = attempt.typed
      ? Math.round(100 * attempt.correct / attempt.typed) + '%'
      : '—';
  }

  function commonPrefix(left, right) {
    let index = 0;
    while (index < left.length && index < right.length && left[index] === right[index]) index++;
    return index;
  }

  function mark(text, className) {
    const span = document.createElement('span');
    span.textContent = text;
    span.className = className;
    return span;
  }

  function drawTarget(matched, mistake) {
    const visible = mode === 'copy' || attempt.hint || attempt.solved;
    get('sample-code').hidden = !visible;
    get('recall-clue').hidden = visible;
    get('hint').hidden = visible;
    get('sample-label').textContent = visible ? 'Example' : 'Recall';
    const code = active.code;
    target.replaceChildren(mark(code.slice(0, matched), 'matched'));
    if (matched < code.length) {
      const char = code[matched];
      const marker = mistake ? 'mistyped' : 'current';
      target.append(mark(char, char === ' ' ? marker + ' whitespace' : marker), code.slice(matched + 1));
    }
  }

  function announce(message, state = '') {
    if (feedback.textContent !== message) feedback.textContent = message;
    feedback.dataset.state = state;
  }

  function expectedCharacter(character) {
    if (character === ' ') return 'a space';
    if (character === '\n') return 'a line break';
    if (character === '\t') return 'a tab';
    return '“' + character + '”';
  }

  function mismatchMessage(index) {
    if (index === active.code.length) return 'Remove the extra characters at the end.';
    return 'Expected ' + expectedCharacter(active.code[index]) + ' at character ' + (index + 1) + '.';
  }

  function renderAttempt() {
    const matched = commonPrefix(active.code, attempt.value);
    const mistake = matched < attempt.value.length;
    drawTarget(matched, mistake);
    get('characters').textContent = matched + ' / ' + active.code.length;
    editor.setAttribute('aria-invalid', String(mistake));
    editor.readOnly = attempt.solved;
    get('retry').disabled = !attempt.value;
    get('result').hidden = !attempt.solved;
    get('result-output').hidden = !active.output;
    get('no-output').hidden = Boolean(active.output);
    get('next').textContent = nextLabel();
    if (attempt.solved) {
      const message = cleared.size === rounds.length
        ? 'All ' + rounds.length + ' rounds cleared!'
        : 'Exact match. Round cleared.';
      announce(message, 'success');
    } else {
      announce(mistake ? mismatchMessage(matched) : '', mistake ? 'error' : '');
    }
    updateStats();
  }

  function nextLabel() {
    if (!attempt.solved) return 'Skip round';
    if (active.index < rounds.length - 1) {
      return active.number === active.lesson.rounds.length ? 'Next lesson' : 'Next round';
    }
    return cleared.size === rounds.length ? 'Replay from start' : 'Next unfinished round';
  }

  function setMode(nextMode) {
    mode = nextMode;
    attempt.hint = false;
    get('copy-mode').setAttribute('aria-pressed', String(mode === 'copy'));
    get('recall-mode').setAttribute('aria-pressed', String(mode === 'recall'));
    renderAttempt();
    save();
  }

  function restart() {
    attempt = {value: '', typed: 0, correct: 0, hint: false, solved: false};
    editor.value = '';
    renderAttempt();
  }

  function defineTerms() {
    const defs = get('definitions');
    defs.replaceChildren();
    const reference = get('reference');
    reference.hidden = !active.terms.length;
    reference.open = Boolean(selectedTerm);
    for (const term of active.terms) {
      const label = document.createElement('dt');
      const code = document.createElement('code');
      code.textContent = term;
      label.append(code);
      const meaning = document.createElement('dd');
      meaning.textContent = data.terms[term].description;
      defs.append(label, meaning);
    }
  }

  function loadRound(round, {focus = false, term = null} = {}) {
    active = round;
    selectedTerm = term;
    const lesson = round.lesson;
    get('lesson-title').textContent = lesson.title;
    get('round-index').textContent = 'Round ' + round.number + ' of ' + lesson.rounds.length;
    get('clue').textContent = round.clue;
    get('lab-link').href = 'lab.html?example=' + encodeURIComponent(lesson.id);
    get('result-output').textContent = round.output;
    const setup = get('setup');
    setup.hidden = !lesson.setup;
    setup.open = false;
    get('setup-code').textContent = lesson.setup;
    get('typing-instructions').textContent = round.code.includes('\n')
      ? 'Use Enter for line breaks. Match spaces and punctuation exactly.'
      : 'Match spaces and punctuation exactly. Press Enter after a match to continue.';
    get('previous').disabled = round.index === 0;
    restart();
    defineTerms();
    renderLibrary(true);
    save();
    if (focus) {
      const url = new URL(location.href);
      url.searchParams.set('example', lesson.id);
      url.searchParams.set('step', round.number);
      if (term) url.searchParams.set('term', term);
      else url.searchParams.delete('term');
      if (location.protocol !== 'file:') history.replaceState(null, '', url);
      editor.focus();
    }
  }

  function advance() {
    if (!attempt.solved && streak) streak = 0;
    const neighbor = rounds[active.index + 1];
    const unfinished = rounds.find((round) => round !== active && !cleared.has(round.key));
    loadRound(neighbor || unfinished || rounds[0], {focus: true});
  }

  function handleInput() {
    const value = editor.value;
    if (attempt.solved || value === attempt.value) return;
    const start = commonPrefix(attempt.value, value);
    let oldEnd = attempt.value.length;
    let newEnd = value.length;
    while (oldEnd > start && newEnd > start && attempt.value[oldEnd - 1] === value[newEnd - 1]) {
      oldEnd--;
      newEnd--;
    }
    for (let index = start; index < newEnd; index++) {
      attempt.typed++;
      if (value[index] === active.code[index]) attempt.correct++;
    }
    attempt.value = value;
    const mistake = commonPrefix(active.code, value) < value.length;
    if (mistake && streak) {
      streak = 0;
      save();
    }
    if (value === active.code) {
      attempt.solved = true;
      if (!cleared.has(active.key) && attempt.typed === attempt.correct) {
        streak++;
        best = Math.max(streak, best);
      }
      cleared.add(active.key);
      for (const term of active.terms) practiced.add(term);
      save();
      renderLibrary();
    }
    renderAttempt();
  }

  function libraryRow(title, detail, progress, done, current, onSelect, isTerm = false) {
    const item = document.createElement('li');
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'library-item';
    if (current) button.setAttribute('aria-current', 'true');
    const label = document.createElement('span');
    const heading = document.createElement(isTerm ? 'code' : 'span');
    heading.className = 'item-title';
    heading.textContent = title;
    label.append(heading, mark(detail, 'item-detail'));
    button.append(label, mark(progress, done ? 'item-progress done' : 'item-progress'));
    button.addEventListener('click', onSelect);
    item.append(button);
    return item;
  }

  function renderLibrary(scrollToCurrent = false) {
    const query = search.value.trim().toLowerCase();
    const previousScroll = list.scrollTop;
    const items = [];
    if (libraryView === 'lessons') {
      const exactTerm = firstRoundByTerm.has(query);
      for (const lesson of lessons) {
        const matchingRound = lesson.rounds.find((round) => round.terms.includes(query));
        const matches = exactTerm
          ? Boolean(matchingRound)
          : [lesson.title, lesson.id, ...lesson.rounds.map((round) => round.code)]
            .some((text) => text.toLowerCase().includes(query));
        if (!matches) continue;
        const open = matchingRound || lesson.rounds.find((round) => !cleared.has(round.key)) || lesson.rounds[0];
        const words = [...new Set(lesson.rounds.flatMap((round) => round.terms))];
        const completed = lesson.rounds.filter((round) => cleared.has(round.key)).length;
        items.push(libraryRow(
          lesson.title, words.slice(0, 5).join(' · ') || 'Shell utilities and syntax',
          completed + '/' + lesson.rounds.length, completed === lesson.rounds.length, active.lesson === lesson,
          () => loadRound(open, {focus: true, term: matchingRound ? query : null}),
        ));
      }
    } else {
      for (const [term, info] of terms) {
        if (!term.includes(query) && !info.description.toLowerCase().includes(query)) continue;
        const done = practiced.has(term);
        items.push(libraryRow(
          term, info.kind, done ? 'Practiced' : '', done, term === selectedTerm,
          () => loadRound(firstRoundByTerm.get(term), {focus: true, term}), true,
        ));
      }
    }
    list.replaceChildren(...items);
    get('library-count').textContent = items.length
      ? items.length + ' of ' + (libraryView === 'lessons' ? lessons.length + ' lessons' : terms.length + ' terms')
      : 'No matches. Try another search.';
    list.scrollTop = previousScroll;
    if (scrollToCurrent) {
      const current = list.querySelector('[aria-current="true"]');
      if (current) {
        const bounds = list.getBoundingClientRect();
        const row = current.getBoundingClientRect();
        if (row.top < bounds.top) list.scrollTop += row.top - bounds.top;
        if (row.bottom > bounds.bottom) list.scrollTop += row.bottom - bounds.bottom;
      }
    }
  }

  function setLibraryView(view) {
    libraryView = view;
    get('lessons-view').setAttribute('aria-pressed', String(view === 'lessons'));
    get('commands-view').setAttribute('aria-pressed', String(view === 'terms'));
    search.placeholder = view === 'lessons' ? 'Find a lesson or command' : 'Find a Bash term';
    list.scrollTop = 0;
    renderLibrary();
  }

  editor.addEventListener('input', (event) => {
    if (!event.isComposing) handleInput();
  });
  editor.addEventListener('compositionend', handleInput);
  for (const eventName of ['paste', 'drop']) {
    editor.addEventListener(eventName, (event) => {
      if (attempt.solved) return;
      event.preventDefault();
      announce('Type the command to practice it.');
    });
  }
  editor.addEventListener('keydown', (event) => {
    if (event.isComposing || event.key !== 'Enter') return;
    if (attempt.solved) {
      event.preventDefault();
      if (!event.repeat) advance();
    } else if (!active.code.includes('\n')) {
      event.preventDefault();
      const matched = commonPrefix(active.code, attempt.value);
      if (matched < attempt.value.length) announce(mismatchMessage(matched), 'error');
      else announce('Keep typing to finish the round.');
    }
  });
  get('hint').addEventListener('click', () => {
    attempt.hint = true;
    renderAttempt();
    editor.focus();
  });
  get('copy-mode').addEventListener('click', () => setMode('copy'));
  get('recall-mode').addEventListener('click', () => setMode('recall'));
  get('retry').addEventListener('click', () => {
    restart();
    editor.focus();
  });
  get('previous').addEventListener('click', () => loadRound(rounds[active.index - 1], {focus: true}));
  get('next').addEventListener('click', advance);
  get('lessons-view').addEventListener('click', () => setLibraryView('lessons'));
  get('commands-view').addEventListener('click', () => setLibraryView('terms'));
  search.addEventListener('input', () => {
    list.scrollTop = 0;
    renderLibrary();
  });

  const term = params.get('term');
  const byTerm = firstRoundByTerm.get(term);
  const lesson = lessons.find((row) => row.id === requestedLesson);
  const byLesson = lesson?.rounds[Number(params.get('step')) - 1] || lesson?.rounds[0];
  const resume = rounds.find((round) => round.key === saved.last && !cleared.has(round.key));
  get('game').hidden = false;
  loadRound(byTerm || byLesson || resume || rounds.find((round) => !cleared.has(round.key)) || rounds[0], {
    term: byTerm ? term : null,
  });
  setMode(mode);
})();
