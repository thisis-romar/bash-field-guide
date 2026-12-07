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
  const training = window.bashTypingProgress;
  const {guide, keyName} = window.bashTypingKeyboard;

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

  const storageKey = 'bash-field-guide.typing.v2';
  let saved = {};
  try {
    const previous = localStorage.getItem(storageKey) ?? localStorage.getItem('bash-field-guide.typing.v1');
    saved = JSON.parse(previous) || {};
  } catch {
    // The game can still run when browser storage is unavailable.
  }
  const savedKeys = new Set(Array.isArray(saved.cleared) ? saved.cleared : []);
  const cleared = new Set(rounds.filter((round) => savedKeys.has(round.key)).map((round) => round.key));
  const practiced = new Set(rounds.filter((round) => cleared.has(round.key)).flatMap((round) => round.terms));
  let streak = Number.isInteger(saved.streak) ? Math.max(0, saved.streak) : 0;
  let best = Number.isInteger(saved.best) ? Math.max(streak, saved.best) : streak;
  let mode = saved.mode === 'recall' ? 'recall' : 'copy';
  let preferences = training.settings(saved.preferences);
  const records = Object.fromEntries(rounds.filter((round) => {
    const record = saved.records?.[round.key];
    return record && Number.isInteger(record.stars) && record.stars >= 1 && record.stars <= 3;
  }).map((round) => [round.key, saved.records[round.key]]));
  const keyStats = Object.fromEntries(Object.entries(saved.keyStats || {}).filter(([key, row]) => (
    key.length === 1 && Number.isSafeInteger(row?.hits) && Number.isSafeInteger(row?.misses)
  )));
  let daily = saved.daily?.date === training.dateKey() && Number.isFinite(saved.daily.milliseconds)
    ? saved.daily : {date: training.dateKey(), milliseconds: 0};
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
  const coach = guide(get('keyboard'), get('fingers'), get('next-key'));
  const settingsDialog = get('settings');
  const settingsForm = get('settings-form');
  const canSpeak = typeof window.SpeechSynthesisUtterance === 'function' && Boolean(window.speechSynthesis);
  let soundContext;
  courseProgress.max = rounds.length;

  function save() {
    try {
      localStorage.setItem(storageKey, JSON.stringify({
        cleared: [...cleared],
        streak,
        best,
        mode,
        last: (active.returnTo || active).key,
        preferences,
        records,
        keyStats,
        daily,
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
    const {xp, level, current, goal} = training.experience(records);
    get('level').textContent = 'Level ' + level;
    get('xp').textContent = xp + ' XP';
    get('xp-progress').max = goal;
    get('xp-progress').value = current;
    updateLiveScore();
  }

  function updateLiveScore() {
    const score = training.score(attempt, commonPrefix(active.code, attempt.value));
    get('live-score').hidden = !preferences.live || attempt.solved;
    get('speed').textContent = attempt.typed && score.milliseconds >= 1000 ? score.wpm : '—';
    get('accuracy').textContent = attempt.typed ? score.accuracy + '%' : '—';
    get('elapsed').textContent = training.duration(score.milliseconds);
    const goal = Number(preferences.dailyGoal) * 60000;
    const time = (training.dateKey() === daily.date ? daily.milliseconds : 0) + training.activeTime(attempt);
    get('daily-progress').max = goal;
    get('daily-progress').value = Math.min(goal, time);
    get('daily-time').textContent = training.duration(time);
    get('daily-goal').textContent = time >= goal ? 'Goal reached' : preferences.dailyGoal + ' min goal';
  }

  function pauseClock() {
    if (attempt.since === null) return;
    const windowTime = training.activeTime(attempt);
    attempt.milliseconds += windowTime;
    attempt.since = null;
    const date = training.dateKey();
    if (daily.date !== date) daily = {date, milliseconds: 0};
    daily.milliseconds += windowTime;
    save();
    updateLiveScore();
  }

  function playSound(mistake) {
    if (!(mistake ? preferences.errorsSound : preferences.keysSound)) return;
    const Audio = window.AudioContext || window.webkitAudioContext;
    if (!Audio) return;
    try {
      soundContext ||= new Audio();
      if (soundContext.state === 'suspended') soundContext.resume().catch(() => {});
      const oscillator = soundContext.createOscillator();
      const volume = soundContext.createGain();
      const now = soundContext.currentTime;
      oscillator.frequency.value = mistake ? 190 : 540;
      volume.gain.setValueAtTime(0.075, now);
      volume.gain.exponentialRampToValueAtTime(0.001, now + 0.07);
      oscillator.connect(volume).connect(soundContext.destination);
      oscillator.start(now);
      oscillator.stop(now + 0.07);
    } catch {
      // Typing remains available when the device has no audio output.
    }
  }

  function speakRound() {
    if (!preferences.readAloud || !canSpeak) return;
    const operators = {
      '|': 'pipe', '&': 'ampersand', '>': 'greater than', '<': 'less than', ';': 'semicolon',
      '$': 'dollar', '"': 'double quote', "'": 'single quote', '\\': 'backslash',
      '\n': 'new line', '[': 'open bracket', ']': 'close bracket',
      '{': 'open brace', '}': 'close brace', '(': 'open parenthesis', ')': 'close parenthesis',
    };
    const command = [...active.code].map((char) => operators[char] ? ' ' + operators[char] + ' ' : char).join('');
    const text = active.clue + (mode === 'copy' || active.drill || attempt.hint ? ' Example. ' + command : '');
    window.speechSynthesis.cancel();
    window.speechSynthesis.speak(new SpeechSynthesisUtterance(text));
  }

  function applyPreferences() {
    coach.draw(preferences);
    const speak = get('speak');
    speak.disabled = !canSpeak;
    speak.setAttribute('aria-pressed', String(preferences.readAloud));
    if (canSpeak && !preferences.readAloud) window.speechSynthesis.cancel();
  }

  function openSettings() {
    for (const [name, value] of Object.entries(preferences)) {
      const control = settingsForm.elements.namedItem(name);
      if (control.type === 'checkbox') control.checked = value;
      else control.value = value;
    }
    settingsDialog.returnValue = '';
    settingsDialog.showModal();
  }

  function closeSettings() {
    if (settingsDialog.returnValue !== 'save') return;
    const wasReading = preferences.readAloud;
    const next = {};
    for (const name of Object.keys(preferences)) {
      const control = settingsForm.elements.namedItem(name);
      next[name] = control.type === 'checkbox' ? control.checked : control.value;
    }
    preferences = training.settings(next);
    applyPreferences();
    renderAttempt();
    save();
    if (preferences.readAloud && !wasReading) speakRound();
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
    const visible = mode === 'copy' || active.drill || attempt.hint || attempt.solved;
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
    coach.suggest(code[matched], visible);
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
    const mistake = attempt.mistake !== null;
    drawTarget(matched, mistake);
    get('characters').textContent = matched + ' / ' + active.code.length;
    editor.setAttribute('aria-invalid', String(mistake));
    editor.readOnly = attempt.solved;
    get('retry').disabled = !attempt.typed && !attempt.value;
    get('result').hidden = !attempt.solved || Boolean(active.drill);
    get('result-output').hidden = !active.output;
    get('no-output').hidden = Boolean(active.output);
    get('next').textContent = nextLabel();
    if (attempt.solved) {
      const message = active.drill ? 'Warm-up complete.' : cleared.size === rounds.length
        ? 'All ' + rounds.length + ' rounds cleared!'
        : 'Exact match. Round cleared.';
      announce(message, 'success');
    } else {
      announce(mistake ? mismatchMessage(attempt.mistake) : '', mistake ? 'error' : '');
    }
    updateStats();
  }

  function nextLabel() {
    if (active.drill) return 'Return to lesson';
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
    speakRound();
  }

  function restart() {
    if (attempt) pauseClock();
    attempt = training.newAttempt();
    editor.value = '';
    get('completion').hidden = true;
    renderAttempt();
  }

  function renderRoundNavigation() {
    const nav = get('round-nav');
    nav.hidden = Boolean(active.drill);
    nav.replaceChildren();
    if (nav.hidden) return;
    for (const round of active.lesson.rounds) {
      const item = document.createElement('li');
      const button = document.createElement('button');
      const record = records[round.key];
      button.type = 'button';
      button.textContent = round.number;
      button.setAttribute('aria-label', 'Round ' + round.number + (record ? ', ' + record.stars + ' stars' : ''));
      button.classList.toggle('done', cleared.has(round.key));
      if (round === active) button.setAttribute('aria-current', 'step');
      button.addEventListener('click', () => loadRound(round, {focus: true}));
      item.append(button);
      nav.append(item);
    }
  }

  function showCompletion() {
    const score = training.score(attempt, active.code.length);
    get('completion-title').textContent = active.drill ? 'Warm-up complete' : 'Round complete';
    get('stars').textContent = '★'.repeat(score.stars) + '☆'.repeat(3 - score.stars);
    get('stars').setAttribute('aria-label', score.stars + ' of 3 accuracy stars');
    const entries = [
      ['Speed', score.wpm + ' WPM'], ['Accuracy', score.accuracy + '%'],
      ['Active time', training.duration(score.milliseconds)],
    ];
    if (!active.drill) entries.push(['XP earned', '+' + attempt.reward + ' XP']);
    const stats = get('result-stats');
    stats.replaceChildren();
    for (const [label, value] of entries) {
      const metric = document.createElement('div');
      const name = document.createElement('dt');
      const result = document.createElement('dd');
      name.textContent = label;
      result.textContent = value;
      metric.append(name, result);
      stats.append(metric);
    }
    const done = active.lesson.rounds.filter((round) => cleared.has(round.key)).length;
    const total = active.lesson.rounds.length;
    get('result-progress').textContent = done === total
      ? 'Lesson complete · ' + total + ' rounds cleared'
      : done + ' of ' + total + ' rounds cleared in this lesson';
    get('completion').hidden = false;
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
    if (attempt) pauseClock();
    active = round;
    selectedTerm = term;
    const lesson = round.lesson;
    get('lesson-title').textContent = round.drill || lesson.title;
    get('round-index').textContent = round.drill ? lesson.title : 'Round ' + round.number + ' of ' + lesson.rounds.length;
    get('clue').textContent = round.clue;
    get('lab-link').href = 'lab.html?example=' + encodeURIComponent(lesson.id);
    get('result-output').textContent = round.output;
    const setup = get('setup');
    setup.hidden = !lesson.setup || Boolean(round.drill);
    setup.open = false;
    get('setup-code').textContent = lesson.setup;
    editor.rows = Math.min(round.code.split('\n').length, 4);
    get('typing-instructions').textContent = round.code.includes('\n')
      ? 'Use Enter for line breaks. Match spaces and punctuation exactly.'
      : 'Match spaces and punctuation exactly. Press Enter after a match to continue.';
    get('previous').disabled = !round.drill && round.index === 0;
    get('warm-up').disabled = Boolean(round.drill);
    restart();
    renderRoundNavigation();
    defineTerms();
    renderLibrary(true);
    save();
    if (focus) {
      if (!round.drill && location.protocol !== 'file:') {
        const url = new URL(location.href);
        url.searchParams.set('example', lesson.id);
        url.searchParams.set('step', round.number);
        if (term) url.searchParams.set('term', term);
        else url.searchParams.delete('term');
        history.replaceState(null, '', url);
      }
      editor.focus();
      speakRound();
    }
  }

  function advance() {
    if (active.returnTo) {
      loadRound(active.returnTo, {focus: true});
      return;
    }
    if (!attempt.solved && streak) streak = 0;
    const neighbor = rounds[active.index + 1];
    const unfinished = rounds.find((round) => round !== active && !cleared.has(round.key));
    loadRound(neighbor || unfinished || rounds[0], {focus: true});
  }

  function beginDrill(keys, title) {
    const round = active.returnTo || active;
    const code = keys.map((key) => key.repeat(3)).join(' ');
    loadRound({
      code, lesson: round.lesson, terms: [], output: '', drill: title, returnTo: round,
      clue: 'Practice these keys before going back to the Bash command. Match every character.',
    }, {focus: true});
  }

  function warmUp() {
    const characters = [...new Set(active.code)].filter((character) => character !== ' ');
    const punctuation = characters.filter((character) => /[^a-z0-9]/i.test(character));
    beginDrill((punctuation.length ? punctuation : characters).slice(0, 6), 'Bash syntax warm-up');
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
    if (newEnd > start) {
      const now = performance.now();
      if (attempt.since !== null && now - attempt.lastInput >= training.idleAfter) pauseClock();
      if (attempt.since === null) attempt.since = now;
      attempt.lastInput = now;
    }
    for (let index = start; index < newEnd; index++) {
      attempt.typed++;
      const expected = active.code[index];
      const matches = value[index] === expected;
      if (matches) attempt.correct++;
      if (expected) {
        const stats = keyStats[expected] ||= {hits: 0, misses: 0};
        if (matches) stats.hits++;
        else stats.misses++;
      }
    }
    const matched = commonPrefix(active.code, value);
    const mistake = matched < value.length;
    attempt.mistake = mistake ? matched : null;
    if (mistake && preferences.correction === 'stop') {
      attempt.value = value.slice(0, matched);
      editor.value = attempt.value;
    } else {
      attempt.value = value;
    }
    if (newEnd > start) playSound(mistake);
    if (mistake && streak) {
      streak = 0;
      save();
    }
    if (value === active.code) {
      pauseClock();
      attempt.solved = true;
      if (!active.drill) {
        if (!cleared.has(active.key) && attempt.typed === attempt.correct) {
          streak++;
          best = Math.max(streak, best);
        }
        cleared.add(active.key);
        for (const term of active.terms) practiced.add(term);
        attempt.reward = training.finishRound(records, active.key, training.score(attempt, active.code.length));
      }
      save();
      renderRoundNavigation();
      renderLibrary();
      showCompletion();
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
    let total;
    let unit;
    if (libraryView === 'lessons') {
      total = lessons.length;
      unit = 'lessons';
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
    } else if (libraryView === 'terms') {
      total = terms.length;
      unit = 'terms';
      for (const [term, info] of terms) {
        if (!term.includes(query) && !info.description.toLowerCase().includes(query)) continue;
        const done = practiced.has(term);
        items.push(libraryRow(
          term, info.kind, done ? 'Practiced' : '', done, term === selectedTerm,
          () => loadRound(firstRoundByTerm.get(term), {focus: true, term}), true,
        ));
      }
    } else {
      const missed = Object.entries(keyStats)
        .filter(([, stats]) => stats.misses > 0)
        .sort(([, a], [, b]) => b.misses - a.misses || b.misses / (b.hits + b.misses) - a.misses / (a.hits + a.misses));
      total = missed.length;
      unit = 'problem keys';
      for (const [key, {hits, misses}] of missed) {
        const label = keyName(key);
        if (!label.toLowerCase().includes(query)) continue;
        items.push(libraryRow(
          label, 'Start a focused drill', misses + '/' + (hits + misses) + ' missed',
          false, false, () => beginDrill([key, ...'*|;$'.split('').filter((char) => char !== key).slice(0, 2), key],
            'Practice ' + label), true,
        ));
      }
    }
    list.replaceChildren(...items);
    get('library-count').textContent = items.length
      ? items.length + ' of ' + total + ' ' + unit
      : libraryView === 'keys' && !total ? 'Mistyped keys will appear here as you practice.'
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
    get('keys-view').setAttribute('aria-pressed', String(view === 'keys'));
    search.placeholder = {lessons: 'Find a lesson or command', terms: 'Find a Bash term', keys: 'Find a problem key'}[view];
    search.value = '';
    list.scrollTop = 0;
    renderLibrary();
  }

  editor.addEventListener('input', (event) => {
    if (!event.isComposing) handleInput();
  });
  editor.addEventListener('compositionend', handleInput);
  editor.addEventListener('keyup', (event) => coach.press(event.code, false));
  editor.addEventListener('blur', () => {
    pauseClock();
    coach.clearPresses();
  });
  window.addEventListener('pagehide', () => pauseClock());
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) pauseClock();
  });
  for (const eventName of ['paste', 'drop']) {
    editor.addEventListener(eventName, (event) => {
      if (attempt.solved) return;
      event.preventDefault();
      announce('Type the command to practice it.');
    });
  }
  editor.addEventListener('keydown', (event) => {
    coach.press(event.code, true);
    if (event.key === 'Backspace' && !editor.value && attempt.mistake !== null) {
      attempt.mistake = null;
      renderAttempt();
    }
    if (event.isComposing || event.key !== 'Enter') return;
    if (attempt.solved) {
      event.preventDefault();
      if (!event.repeat) advance();
    } else if (!active.code.includes('\n')) {
      event.preventDefault();
      if (attempt.mistake !== null) announce(mismatchMessage(attempt.mistake), 'error');
      else announce('Keep typing to finish the round.');
    }
  });
  get('hint').addEventListener('click', () => {
    attempt.hint = true;
    renderAttempt();
    editor.focus();
    speakRound();
  });
  get('copy-mode').addEventListener('click', () => setMode('copy'));
  get('recall-mode').addEventListener('click', () => setMode('recall'));
  get('retry').addEventListener('click', () => {
    restart();
    editor.focus();
    speakRound();
  });
  get('previous').addEventListener('click', () => loadRound(active.returnTo || rounds[active.index - 1], {focus: true}));
  get('next').addEventListener('click', advance);
  get('lessons-view').addEventListener('click', () => setLibraryView('lessons'));
  get('commands-view').addEventListener('click', () => setLibraryView('terms'));
  get('keys-view').addEventListener('click', () => setLibraryView('keys'));
  get('review-keys').addEventListener('click', () => {
    setLibraryView('keys');
    get('keys-view').focus();
  });
  get('warm-up').addEventListener('click', warmUp);
  get('speak').addEventListener('click', () => {
    preferences.readAloud = !preferences.readAloud;
    get('speak').setAttribute('aria-pressed', String(preferences.readAloud));
    if (preferences.readAloud) speakRound();
    else window.speechSynthesis.cancel();
    save();
  });
  get('open-settings').addEventListener('click', openSettings);
  settingsDialog.addEventListener('close', closeSettings);
  search.addEventListener('input', () => {
    list.scrollTop = 0;
    renderLibrary();
  });

  const term = params.get('term');
  const byTerm = firstRoundByTerm.get(term);
  const lesson = lessons.find((row) => row.id === requestedLesson);
  const byLesson = lesson?.rounds[Number(params.get('step')) - 1] || lesson?.rounds[0];
  const resume = rounds.find((round) => round.key === saved.last && !cleared.has(round.key));
  applyPreferences();
  get('game').hidden = false;
  loadRound(byTerm || byLesson || resume || rounds.find((round) => !cleared.has(round.key)) || rounds[0], {
    term: byTerm ? term : null,
  });
  setMode(mode);
  window.setInterval(() => {
    if (attempt.since === null) return;
    if (performance.now() - attempt.lastInput >= training.idleAfter) pauseClock();
    updateLiveScore();
  }, 250);
})();
