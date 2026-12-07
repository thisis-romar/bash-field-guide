(() => {
  const rows = [
    [
      ['Backquote', '\x60', '~', 0], ['Digit1', '1', '!', 0], ['Digit2', '2', '@', 1],
      ['Digit3', '3', '#', 2], ['Digit4', '4', '$', 3], ['Digit5', '5', '%', 3],
      ['Digit6', '6', '^', 6], ['Digit7', '7', '&', 6], ['Digit8', '8', '*', 7],
      ['Digit9', '9', '(', 8], ['Digit0', '0', ')', 9], ['Minus', '-', '_', 9],
      ['Equal', '=', '+', 9], ['Backspace', '', '', 9, '⌫', 1.65],
    ],
    [
      ['Tab', '\t', '', 0, 'Tab', 1.42], ['KeyQ', 'q', 'Q', 0], ['KeyW', 'w', 'W', 1],
      ['KeyE', 'e', 'E', 2], ['KeyR', 'r', 'R', 3], ['KeyT', 't', 'T', 3],
      ['KeyY', 'y', 'Y', 6], ['KeyU', 'u', 'U', 6], ['KeyI', 'i', 'I', 7],
      ['KeyO', 'o', 'O', 8], ['KeyP', 'p', 'P', 9], ['BracketLeft', '[', '{', 9],
      ['BracketRight', ']', '}', 9], ['Backslash', '\\', '|', 9, '', 1.2],
    ],
    [
      ['CapsLock', '', '', 0, 'Caps', 1.74], ['KeyA', 'a', 'A', 0], ['KeyS', 's', 'S', 1],
      ['KeyD', 'd', 'D', 2], ['KeyF', 'f', 'F', 3], ['KeyG', 'g', 'G', 3],
      ['KeyH', 'h', 'H', 6], ['KeyJ', 'j', 'J', 6], ['KeyK', 'k', 'K', 7],
      ['KeyL', 'l', 'L', 8], ['Semicolon', ';', ':', 9], ['Quote', "'", '"', 9],
      ['Enter', '\n', '', 9, 'Enter', 1.76],
    ],
    [
      ['ShiftLeft', '', '', 0, 'Shift', 2.1], ['KeyZ', 'z', 'Z', 0], ['KeyX', 'x', 'X', 1],
      ['KeyC', 'c', 'C', 2], ['KeyV', 'v', 'V', 3], ['KeyB', 'b', 'B', 3],
      ['KeyN', 'n', 'N', 6], ['KeyM', 'm', 'M', 6], ['Comma', ',', '<', 7],
      ['Period', '.', '>', 8], ['Slash', '/', '?', 9], ['ShiftRight', '', '', 9, 'Shift', 2.1],
    ],
    [['Space', ' ', '', 4, 'Space', 5]],
  ];
  const names = ['pinky', 'ring', 'middle', 'index', 'thumb', 'thumb', 'index', 'middle', 'ring', 'pinky'];
  const homeKeys = ['KeyA', 'KeyS', 'KeyD', 'KeyF', 'Space', 'Space', 'KeyJ', 'KeyK', 'KeyL', 'Semicolon'];
  const dvorak = {
    Minus: ['[', '{'], Equal: [']', '}'], KeyQ: ["'", '"'], KeyW: [',', '<'],
    KeyE: ['.', '>'], BracketLeft: ['/', '?'], BracketRight: ['=', '+'],
    Quote: ['-', '_'], KeyZ: [';', ':'],
  };
  const colemak = {KeyP: [';', ':'], KeyN: ['k', 'K']};
  for (const [layout, from, to] of [
    [dvorak, 'rtyuiop', 'pyfgcrl'], [dvorak, 'sdfghjkl', 'oeuidhtn'],
    [dvorak, 'xcvbnm', 'qjkxbm'],
    [colemak, 'ertyuio', 'fpgjluy'], [colemak, 'sdfghjkl', 'rstdhnei'],
  ]) {
    [...from].forEach((key, index) => { layout['Key' + key.toUpperCase()] = [to[index], to[index].toUpperCase()]; });
  }
  Object.assign(dvorak, {Semicolon: ['s', 'S'], Comma: ['w', 'W'], Period: ['v', 'V'], Slash: ['z', 'Z']});
  Object.assign(colemak, {Semicolon: ['o', 'O']});
  const layouts = {
    us: {},
    uk: {
      Backquote: ['\x60', '¬'], Digit2: ['2', '"'], Digit3: ['3', '£'],
      Quote: ["'", '@'], Backslash: ['#', '~'], ShiftLeft: ['', '', 1.12],
    },
    dvorak,
    colemak,
  };

  function keyName(character) {
    if (character === ' ') return 'Space';
    if (character === '\n') return 'Enter';
    if (character === '\t') return 'Tab';
    return character;
  }

  function fingerName(finger) {
    return (finger < 5 ? 'Left ' : 'Right ') + names[finger];
  }

  function guide(keyboard, fingers, next) {
    const byCode = new Map();
    const byChar = new Map();
    const fingerShapes = [];
    let prefs;
    let activeKeys = [];

    function draw(settings) {
      prefs = settings;
      keyboard.hidden = !prefs.keyboard;
      fingers.hidden = prefs.hands === 'off';
      keyboard.classList.toggle('animated', prefs.animate);
      fingers.classList.toggle('animated', prefs.animate);
      const overrides = layouts[prefs.layout];
      keyboard.replaceChildren();
      byCode.clear();
      byChar.clear();
      for (const [rowIndex, keys] of rows.entries()) {
        const row = document.createElement('div');
        row.className = 'key-row';
        row.dataset.row = rowIndex;
        const physicalKeys = prefs.layout === 'uk' && rowIndex === 3
          ? [keys[0], ['IntlBackslash', '\\', '|', 0], ...keys.slice(1)] : keys;
        for (const [code, normal, capital, finger, special, width = 1] of physicalKeys) {
          const [base, upper, weight = width] = overrides[code] || [normal, capital];
          const el = document.createElement('span');
          el.className = 'keycap';
          el.dataset.code = code;
          if (homeKeys.includes(code)) el.classList.add('home-key');
          el.style.flexGrow = String(weight);
          const standard = document.createElement('span');
          standard.textContent = special || (prefs.letterCase === 'upper' && /^[a-z]$/.test(base) ? upper : base);
          el.append(standard);
          if (upper && !/^[a-z]$/.test(base)) {
            const shift = document.createElement('small');
            shift.textContent = upper;
            el.append(shift);
          }
          const key = {code, el, finger};
          row.append(el);
          byCode.set(code, key);
          if (base) byChar.set(base, {key, shift: null});
          if (upper) byChar.set(upper, {key, shift: finger < 5 ? 'ShiftRight' : 'ShiftLeft'});
        }
        keyboard.append(row);
      }

      fingers.replaceChildren();
      for (const [start, label] of [[0, 'Left'], [5, 'Right']]) {
        const hand = document.createElement('div');
        hand.hidden = prefs.hands !== 'both' && prefs.hands !== label.toLowerCase();
        hand.className = 'hand-guide';
        hand.dataset.side = label.toLowerCase();
        const caption = document.createElement('span');
        caption.className = 'hand-label';
        caption.textContent = label + ' hand';
        const anatomy = document.createElement('div');
        anatomy.className = 'hand-anatomy';
        anatomy.setAttribute('aria-hidden', 'true');
        for (let index = start; index < start + 5; index++) {
          const shape = document.createElement('span');
          const home = byCode.get(homeKeys[index]).el.firstChild.textContent;
          shape.title = fingerName(index) + ' · ' + home;
          shape.dataset.finger = index;
          shape.dataset.home = home;
          shape.className = 'finger finger-' + names[index];
          shape.textContent = home === 'Space' ? '␣' : home;
          fingerShapes[index] = shape;
          anatomy.append(shape);
        }
        hand.append(anatomy, caption);
        fingers.append(hand);
      }
      activeKeys = [];
    }

    function suggest(character, visible) {
      for (const el of activeKeys) el.classList.remove('next', 'modifier');
      activeKeys = [];
      const expected = visible && byChar.get(character);
      fingers.hidden = !expected || prefs.hands === 'off';
      if (!visible || !character) {
        next.textContent = visible ? 'Example matched' : 'Next-key cues follow the visible example.';
        return;
      }
      if (!expected) {
        next.textContent = 'Next key ' + keyName(character);
        return;
      }
      const {key, shift} = expected;
      const handOnly = prefs.hands === 'left' || prefs.hands === 'right';
      const preferLeft = prefs.hands === 'left';
      const finger = character === ' ' && prefs.hands === 'right' ? 5 : key.finger;
      const reaches = handOnly && (finger < 5) !== preferLeft;
      const activeFinger = reaches ? (preferLeft ? 3 : 6) : finger;
      const shiftKey = byCode.get(shift);
      const name = shiftKey
        ? (handOnly ? 'Shift' : shift === 'ShiftLeft' ? 'Left Shift' : 'Right Shift') +
          ' + ' + key.el.firstChild.textContent
        : keyName(character);
      const eitherThumb = character === ' ' && prefs.hands === 'both';
      const typingFinger = eitherThumb ? 'Either thumb' : fingerName(activeFinger);
      const cue = prefs.hands === 'off' ? '' : ' · ' + typingFinger +
        (shiftKey && !handOnly ? ' · ' + fingerName(shiftKey.finger) + ' holds Shift' : '');
      next.textContent = 'Next key ' + name + cue;
      activeKeys.push(key.el, fingerShapes[activeFinger]);
      if (eitherThumb) activeKeys.push(fingerShapes[5]);
      if (shiftKey) {
        shiftKey.el.classList.add('modifier');
        activeKeys.push(shiftKey.el);
        if (!handOnly) {
          const shape = fingerShapes[shiftKey.finger];
          shape.classList.add('modifier');
          activeKeys.push(shape);
        }
      }
      for (const el of activeKeys) el.classList.add('next');
    }

    function press(code, down) {
      byCode.get(code)?.el.classList.toggle('pressed', down);
    }

    function clearPresses() {
      for (const key of byCode.values()) key.el.classList.remove('pressed');
    }

    return {draw, suggest, press, clearPresses};
  }

  window.bashTypingKeyboard = {guide, keyName};
})();
