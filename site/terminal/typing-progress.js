(() => {
  const defaults = {
    keyboard: true, animate: true, hands: 'both', layout: 'us', letterCase: 'upper',
    live: true, keysSound: false, errorsSound: false, readAloud: false,
    correction: 'stop', dailyGoal: '15',
  };
  const options = {
    hands: ['both', 'left', 'right', 'off'], layout: ['us', 'uk', 'dvorak', 'colemak'],
    letterCase: ['upper', 'lower'], correction: ['stop', 'edit'], dailyGoal: ['5', '10', '15', '30'],
  };
  const idleAfter = 15000;
  const pointsPerStar = 20;
  const xpPerLevel = 300;

  function settings(raw = {}) {
    return Object.fromEntries(Object.entries(defaults).map(([key, fallback]) => {
      const valid = options[key] ? options[key].includes(raw?.[key]) : typeof raw?.[key] === 'boolean';
      return [key, valid ? raw[key] : fallback];
    }));
  }

  function dateKey() {
    const date = new Date();
    return [date.getFullYear(), date.getMonth() + 1, date.getDate()].join('-');
  }

  function duration(milliseconds) {
    const seconds = Math.floor(milliseconds / 1000);
    return Math.floor(seconds / 60) + ':' + String(seconds % 60).padStart(2, '0');
  }

  function newAttempt() {
    return {
      value: '', typed: 0, correct: 0, hint: false, solved: false,
      since: null, lastInput: null, milliseconds: 0, mistake: null, reward: 0,
    };
  }

  function activeTime(attempt) {
    if (attempt.since === null) return 0;
    return Math.max(0, Math.min(performance.now(), attempt.lastInput + idleAfter) - attempt.since);
  }

  function score(attempt, matched) {
    const milliseconds = attempt.milliseconds + activeTime(attempt);
    const accuracy = attempt.typed ? Math.floor(100 * attempt.correct / attempt.typed) : 0;
    return {
      milliseconds,
      accuracy,
      wpm: Math.round(matched * 12000 / Math.max(milliseconds, 1000)),
      stars: accuracy >= 95 ? 3 : accuracy >= 90 ? 2 : 1,
    };
  }

  function finishRound(records, key, result) {
    const previous = records[key];
    if (!previous || result.stars > previous.stars || (
      result.stars === previous.stars &&
      (result.accuracy > previous.accuracy || (result.accuracy === previous.accuracy && result.wpm > previous.wpm))
    )) {
      records[key] = result;
    }
    return Math.max(0, result.stars - (previous?.stars || 0)) * pointsPerStar;
  }

  function experience(records) {
    const xp = Object.values(records).reduce((total, row) => total + row.stars * pointsPerStar, 0);
    return {xp, level: Math.floor(xp / xpPerLevel) + 1, current: xp % xpPerLevel, goal: xpPerLevel};
  }

  window.bashTypingProgress = {
    settings, dateKey, duration, newAttempt, activeTime, score, finishRound, experience, idleAfter,
  };
})();
