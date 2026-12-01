/* Live Kidz — child play engine.
 * Data-driven games with no external assets. Every round is short, hint-friendly
 * and free of timers, streaks, purchases, ads, chat or public rankings.
 */
(function () {
  'use strict';

  const root = document.getElementById('game-root');
  if (!root) return;

  let payload = {};
  try {
    payload = JSON.parse(document.getElementById('game-payload').textContent || '{}');
  } catch (_err) {
    payload = {};
  }

  const items = Array.isArray(payload.items) ? payload.items : [];
  const template = root.dataset.template || 'choice';
  const title = root.dataset.title || 'this game';
  const childName = root.dataset.childName || '';
  const completeUrl = root.dataset.completeUrl;
  const playHome = root.dataset.playHome || '/play';
  const feedback = document.getElementById('game-feedback');
  const actions = document.getElementById('game-actions');
  const progressWrap = document.getElementById('game-progress');
  const progressLabel = document.getElementById('progress-label');
  const progressBar = document.getElementById('progress-bar');
  const supportToggle = document.getElementById('support-toggle');

  const total = Math.max(items.length, 1);
  let index = 0;
  let score = 0;
  let finished = false;
  let audioCtx = null;

  // ------------------------------------------------------------------ helpers
  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function clear(node) {
    while (node.firstChild) node.removeChild(node.firstChild);
  }

  function setFeedback(text, tone) {
    feedback.textContent = text || '';
    feedback.className = 'play-feedback' + (tone ? ' ' + tone : '');
  }

  function clearActions() {
    clear(actions);
  }

  function setProgress() {
    progressWrap.hidden = false;
    const current = Math.min(index + 1, total);
    progressLabel.textContent = 'Activity ' + current + ' of ' + total;
    progressBar.style.width = Math.round((index / total) * 100) + '%';
  }

  function next(label) {
    const button = el('button', 'btn btn-teal', label || 'Next ▶');
    button.type = 'button';
    button.addEventListener('click', function () {
      index += 1;
      render();
    });
    actions.appendChild(button);
  }

  function addHint(text) {
    if (!text) return;
    const button = el('button', 'btn btn-ghost btn-sm', '💡 Need a hint');
    button.type = 'button';
    button.addEventListener('click', function () {
      setFeedback(text, '');
    });
    actions.appendChild(button);
  }

  function optionButton(option, onPick) {
    const button = el('button', 'option-card');
    button.type = 'button';
    const emoji = el('span', 'option-emoji', option.emoji || '');
    const label = el('span', 'option-label', option.label || '');
    button.append(emoji, label);
    if (option.label) button.setAttribute('aria-label', option.label);
    button.addEventListener('click', onPick);
    return button;
  }

  function disableOptions(container) {
    container.querySelectorAll('button').forEach(function (button) {
      button.disabled = true;
    });
  }

  function beep(frequency, duration, type) {
    try {
      const Ctx = window.AudioContext || window.webkitAudioContext;
      if (!Ctx) return;
      if (!audioCtx) audioCtx = new Ctx();
      if (audioCtx.state === 'suspended') audioCtx.resume();
      const osc = audioCtx.createOscillator();
      const gain = audioCtx.createGain();
      osc.type = type || 'sine';
      osc.frequency.value = frequency || 660;
      gain.gain.value = 0.05;
      osc.connect(gain);
      gain.connect(audioCtx.destination);
      osc.start();
      gain.gain.exponentialRampToValueAtTime(0.0001, audioCtx.currentTime + (duration || 0.14));
      osc.stop(audioCtx.currentTime + (duration || 0.14));
    } catch (_err) {
      /* sound is optional */
    }
  }

  function happySound() {
    beep(780, 0.1);
    setTimeout(function () { beep(1040, 0.14); }, 110);
  }

  function gentleNudge() {
    beep(240, 0.16, 'triangle');
  }

  // ------------------------------------------------------------------ choice
  function renderChoice(item) {
    root.appendChild(el('div', 'play-prompt', item.prompt || 'Choose the best answer'));
    const grid = el('div', 'choice-grid');
    let answered = false;

    (item.options || []).forEach(function (option) {
      const button = optionButton(option, function () {
        if (answered) return;
        if (option.correct) {
          answered = true;
          button.classList.add('correct');
          score += 1;
          happySound();
          setFeedback('Yes! That is it.', 'good');
          disableOptions(grid);
          clearActions();
          next();
        } else {
          button.classList.add('wrong');
          gentleNudge();
          setFeedback('Not quite. Try another one.', 'bad');
          addHint(item.hint);
        }
      });
      grid.appendChild(button);
    });

    root.appendChild(grid);
    addHint(item.hint);
  }

  // ------------------------------------------------------------------ count
  function renderCount(item) {
    root.appendChild(el('div', 'play-prompt', item.prompt || 'How many can you count?'));
    const stage = el('div', 'count-stage');
    const count = Number(item.count) || 0;

    for (let i = 0; i < count; i += 1) {
      const object = el('button', 'count-object', item.emoji || '⭐');
      object.type = 'button';
      object.setAttribute('aria-label', 'Counted object ' + (i + 1));
      object.addEventListener('click', function () {
        object.classList.toggle('counted');
        beep(520 + i * 45, 0.1);
      });
      stage.appendChild(object);
    }
    root.appendChild(stage);

    root.appendChild(el('div', 'play-prompt', 'How many?'));
    const row = el('div', 'row');
    row.style.justifyContent = 'center';
    let answered = false;

    (item.choices || []).forEach(function (choice) {
      const button = el('button', 'btn btn-ghost btn-lg', String(choice));
      button.type = 'button';
      button.addEventListener('click', function () {
        if (answered) return;
        if (Number(choice) === Number(item.answer)) {
          answered = true;
          score += 1;
          happySound();
          setFeedback('Yes! There are ' + item.answer + '.', 'good');
          row.querySelectorAll('button').forEach(function (b) { b.disabled = true; });
          clearActions();
          next();
        } else {
          gentleNudge();
          setFeedback('Let’s count again, slowly. Touch each one.', 'bad');
          addHint(item.hint);
        }
      });
      row.appendChild(button);
    });

    root.appendChild(row);
    addHint(item.hint);
  }

  // ------------------------------------------------------------------ pattern
  function renderPattern(item) {
    root.appendChild(el('div', 'play-prompt', item.prompt || 'What comes next?'));
    const row = el('div', 'sequence-row');
    (item.sequence || []).forEach(function (token) {
      row.appendChild(el('span', 'sequence-slot', token));
    });
    row.appendChild(el('span', 'sequence-slot', '❓'));
    root.appendChild(row);

    const grid = el('div', 'choice-grid');
    let answered = false;
    (item.options || []).forEach(function (option) {
      const button = optionButton({ emoji: option }, function () {
        if (answered) return;
        if (option === item.answer) {
          answered = true;
          button.classList.add('correct');
          score += 1;
          happySound();
          setFeedback('That completes the pattern!', 'good');
          disableOptions(grid);
          clearActions();
          next();
        } else {
          button.classList.add('wrong');
          gentleNudge();
          setFeedback('Look at the pattern again. What repeats?', 'bad');
          addHint(item.hint);
        }
      });
      button.setAttribute('aria-label', String(option));
      grid.appendChild(button);
    });

    root.appendChild(grid);
    addHint(item.hint);
  }

  // ------------------------------------------------------------------ sequence
  function renderSequence(item) {
    let placed = [];
    const correct = item.correct || [];

    function draw() {
      clear(root);
      clearActions();
      root.appendChild(el('div', 'play-prompt', item.prompt || 'Put these in order'));

      const row = el('div', 'sequence-row');
      correct.forEach(function (_slot, i) {
        const piece = placed[i];
        const slot = el('button', 'sequence-slot' + (piece ? ' filled' : ''), piece ? piece.emoji : '❓');
        slot.type = 'button';
        slot.setAttribute('aria-label', piece ? 'Remove ' + piece.label : 'Empty space ' + (i + 1));
        slot.addEventListener('click', function () {
          if (!placed[i]) return;
          placed.splice(i, 1);
          draw();
        });
        row.appendChild(slot);
      });
      root.appendChild(row);

      const bank = el('div', 'sequence-bank');
      (item.items || []).forEach(function (piece) {
        const used = placed.some(function (p) { return p.label === piece.label; });
        const button = el('button', 'sequence-piece' + (used ? ' used' : ''));
        button.type = 'button';
        button.append(el('span', 'emoji', piece.emoji || '•'), el('span', 'label', piece.label || ''));
        button.addEventListener('click', function () {
          if (used || placed.length >= correct.length) return;
          placed.push(piece);
          beep(620, 0.1);
          draw();
          check();
        });
        bank.appendChild(button);
      });
      root.appendChild(bank);

      addHint(item.hint);
      const reset = el('button', 'btn btn-ghost btn-sm', '↺ Start over');
      reset.type = 'button';
      reset.addEventListener('click', function () {
        placed = [];
        setFeedback('', '');
        draw();
      });
      actions.appendChild(reset);
    }

    function check() {
      if (placed.length !== correct.length) return;
      const ok = placed.every(function (piece, i) { return piece.label === correct[i]; });
      if (ok) {
        score += 1;
        happySound();
        setFeedback('That is the right order!', 'good');
        clearActions();
        next();
      } else {
        gentleNudge();
        setFeedback('Almost — tap a piece to take it out and try again.', 'bad');
      }
    }

    draw();
  }

  // ------------------------------------------------------------------ memory
  function renderMemory() {
    const item = items[0] || {};
    const pairs = item.pairs && item.pairs.length ? item.pairs : ['🐶', '🐱', '🐸', '🦊', '🐼', '🦁'];
    const deck = pairs.concat(pairs).map(function (emoji, i) {
      return { key: i, emoji: emoji };
    });
    for (let i = deck.length - 1; i > 0; i -= 1) {
      const j = Math.floor(Math.random() * (i + 1));
      const swap = deck[i];
      deck[i] = deck[j];
      deck[j] = swap;
    }

    let first = null;
    let lock = false;
    let matched = 0;

    root.appendChild(el('div', 'play-prompt', item.prompt || 'Find the matching pairs'));
    const grid = el('div', 'memory-grid');
    deck.forEach(function (card) {
      const button = el('button', 'memory-card');
      button.type = 'button';
      button.dataset.emoji = card.emoji;
      button.setAttribute('aria-label', 'Hidden card');
      button.addEventListener('click', function () {
        if (lock || button.classList.contains('flipped') || button.classList.contains('matched')) return;
        button.classList.add('flipped');
        button.textContent = card.emoji;
        button.setAttribute('aria-label', 'Card showing ' + card.emoji);
        beep(600, 0.09);

        if (!first) {
          first = button;
          return;
        }

        lock = true;
        if (first.dataset.emoji === button.dataset.emoji) {
          first.classList.add('matched');
          button.classList.add('matched');
          matched += 1;
          first = null;
          lock = false;
          happySound();
          if (matched === pairs.length) {
            score += 1;
            setFeedback('You found every pair!', 'good');
            clearActions();
            finish();
          }
        } else {
          setTimeout(function () {
            first.classList.remove('flipped');
            button.classList.remove('flipped');
            first.textContent = '';
            button.textContent = '';
            first.setAttribute('aria-label', 'Hidden card');
            button.setAttribute('aria-label', 'Hidden card');
            first = null;
            lock = false;
          }, 850);
        }
      });
      grid.appendChild(button);
    });

    root.appendChild(grid);
    addHint('Take your time. Turn two cards and remember where they are.');
  }

  // ------------------------------------------------------------------ canvas
  function renderCanvas(item) {
    const palette = item.palette || ['#5638A5', '#087E83', '#FFD166', '#FF826E', '#1F2937'];
    let colour = palette[0];
    let drew = false;
    let drawing = false;
    let last = null;

    root.appendChild(el('div', 'play-prompt', item.prompt || 'Make your own picture'));

    const wrap = el('div', 'canvas-wrap');
    const canvas = el('canvas', 'paint-canvas');
    canvas.setAttribute('aria-label', 'Drawing canvas. Draw with a finger, mouse or stylus.');
    wrap.appendChild(canvas);

    const paletteRow = el('div', 'palette');
    palette.forEach(function (hex, i) {
      const swatch = el('button', 'swatch' + (i === 0 ? ' active' : ''));
      swatch.type = 'button';
      swatch.style.background = hex;
      swatch.setAttribute('aria-label', 'Choose colour ' + hex);
      swatch.addEventListener('click', function () {
        colour = hex;
        paletteRow.querySelectorAll('.swatch').forEach(function (s) { s.classList.remove('active'); });
        swatch.classList.add('active');
        beep(480, 0.07);
      });
      paletteRow.appendChild(swatch);
    });
    wrap.appendChild(paletteRow);
    root.appendChild(wrap);

    let ctx = null;
    let dpr = 1;

    function setup() {
      const rect = canvas.getBoundingClientRect();
      dpr = window.devicePixelRatio || 1;
      canvas.width = Math.max(1, Math.round(rect.width * dpr));
      canvas.height = Math.max(1, Math.round(rect.height * dpr));
      ctx = canvas.getContext('2d');
      ctx.scale(dpr, dpr);
      ctx.lineCap = 'round';
      ctx.lineJoin = 'round';
      ctx.lineWidth = 8;
      ctx.strokeStyle = colour;
    }

    function point(event) {
      const rect = canvas.getBoundingClientRect();
      return { x: event.clientX - rect.left, y: event.clientY - rect.top };
    }

    function dot(p) {
      if (!ctx) return;
      ctx.fillStyle = colour;
      ctx.beginPath();
      ctx.arc(p.x, p.y, 4, 0, Math.PI * 2);
      ctx.fill();
    }

    canvas.addEventListener('pointerdown', function (event) {
      event.preventDefault();
      drawing = true;
      drew = true;
      last = point(event);
      if (canvas.setPointerCapture) canvas.setPointerCapture(event.pointerId);
      dot(last);
    });

    canvas.addEventListener('pointermove', function (event) {
      if (!drawing || !ctx) return;
      const p = point(event);
      ctx.strokeStyle = colour;
      ctx.beginPath();
      ctx.moveTo(last.x, last.y);
      ctx.lineTo(p.x, p.y);
      ctx.stroke();
      last = p;
    });

    function stop() {
      drawing = false;
      last = null;
    }
    canvas.addEventListener('pointerup', stop);
    canvas.addEventListener('pointercancel', stop);
    canvas.addEventListener('pointerleave', stop);

    const clearButton = el('button', 'btn btn-ghost btn-sm', '🧽 Clear canvas');
    clearButton.type = 'button';
    clearButton.addEventListener('click', function () {
      if (!ctx) return;
      ctx.save();
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      ctx.restore();
      drew = false;
      setFeedback('', '');
    });
    actions.appendChild(clearButton);

    const doneButton = el('button', 'btn btn-sun', 'I’m finished — save with a grown-up');
    doneButton.type = 'button';
    doneButton.addEventListener('click', function () {
      if (!drew) {
        setFeedback('Draw something first, then a grown-up can save it.', 'bad');
        return;
      }
      score += 1;
      finish();
    });
    actions.appendChild(doneButton);
    addHint(item.hint);

    requestAnimationFrame(setup);
  }

  // ------------------------------------------------------------------ rhythm
  function renderRhythm(item) {
    const sequence = item.sequence || [];
    const instruments = item.instruments || [];
    let expected = 0;

    root.appendChild(el('div', 'play-prompt', item.prompt || 'Copy the rhythm'));
    const seqRow = el('div', 'rhythm-seq');
    sequence.forEach(function (label) {
      seqRow.appendChild(el('span', '', label));
    });
    root.appendChild(seqRow);

    const pad = el('div', 'rhythm-pad');
    instruments.forEach(function (instrument) {
      const button = el('button', 'rhythm-btn');
      button.type = 'button';
      button.append(el('span', 'emoji', instrument.emoji || '🎵'), el('span', '', instrument.label || ''));
      button.addEventListener('click', function () {
        button.classList.add('hit');
        setTimeout(function () { button.classList.remove('hit'); }, 160);
        beep(440 + expected * 90, 0.12);

        if (instrument.label === sequence[expected]) {
          expected += 1;
          if (expected === sequence.length) {
            score += 1;
            happySound();
            setFeedback('You copied the whole rhythm!', 'good');
            clearActions();
            next();
          } else {
            setFeedback('Nice — keep going.', 'good');
          }
        } else {
          expected = 0;
          gentleNudge();
          setFeedback('Let’s listen again and start from the beginning.', 'bad');
        }
      });
      pad.appendChild(button);
    });
    root.appendChild(pad);

    const listen = el('button', 'btn btn-ghost btn-sm', '🔊 Listen again');
    listen.type = 'button';
    listen.addEventListener('click', function () {
      sequence.forEach(function (label, i) {
        setTimeout(function () { beep(440 + i * 90, 0.18); }, i * 360);
      });
    });
    actions.appendChild(listen);
    addHint(item.hint);
  }

  // ------------------------------------------------------------------ placement
  function renderPlacement(item) {
    const slots = item.slots || [];
    const pieces = item.pieces || [];
    const placed = {};
    let selected = null;

    function draw() {
      clear(root);
      clearActions();
      root.appendChild(el('div', 'play-prompt', item.prompt || 'Match each piece to its space'));

      const grid = el('div', 'slot-grid');
      slots.forEach(function (slot, i) {
        const filled = placed[i];
        const button = el('button', 'place-slot' + (filled ? ' filled' : ''));
        button.type = 'button';
        button.append(el('span', 'option-emoji', filled ? filled.emoji : slot.emoji));
        button.append(el('span', 'slot-label', filled ? filled.label : slot.label));
        button.addEventListener('click', function () {
          if (placed[i]) {
            delete placed[i];
            selected = null;
            draw();
            return;
          }
          if (!selected) {
            setFeedback('Pick a piece first, then choose a space.', '');
            return;
          }
          if (selected.label === slot.label) {
            placed[i] = selected;
            selected = null;
            beep(700, 0.1);
            draw();
            check();
          } else {
            gentleNudge();
            setFeedback('That piece does not fit here. Try another space.', 'bad');
          }
        });
        grid.appendChild(button);
      });
      root.appendChild(grid);

      const bank = el('div', 'sequence-bank');
      pieces.forEach(function (piece) {
        const used = Object.keys(placed).some(function (key) { return placed[key].label === piece.label; });
        const button = el('button', 'sequence-piece' + (used ? ' used' : ''));
        button.type = 'button';
        button.append(el('span', 'emoji', piece.emoji || '•'), el('span', 'label', piece.label || ''));
        if (selected && selected.label === piece.label) {
          button.style.borderColor = 'var(--purple)';
          button.style.background = 'var(--purple-50)';
        }
        button.addEventListener('click', function () {
          if (used) return;
          selected = piece;
          setFeedback('You picked ' + piece.label + '. Now choose a space.', '');
          draw();
        });
        bank.appendChild(button);
      });
      root.appendChild(bank);

      addHint(item.hint);
      const reset = el('button', 'btn btn-ghost btn-sm', '↺ Start over');
      reset.type = 'button';
      reset.addEventListener('click', function () {
        Object.keys(placed).forEach(function (key) { delete placed[key]; });
        selected = null;
        setFeedback('', '');
        draw();
      });
      actions.appendChild(reset);
    }

    function check() {
      if (Object.keys(placed).length !== slots.length) return;
      const ok = slots.every(function (slot, i) { return placed[i] && placed[i].label === slot.label; });
      if (ok) {
        score += 1;
        happySound();
        setFeedback('Every piece fits. Well done!', 'good');
        clearActions();
        next();
      }
    }

    draw();
  }

  // ------------------------------------------------------------------ multi
  function renderMulti(item) {
    root.appendChild(el('div', 'play-prompt', item.prompt || 'Choose all that fit'));
    const grid = el('div', 'choice-grid');
    const selected = new Set();
    let answered = false;

    (item.options || []).forEach(function (option) {
      const button = optionButton(option, function () {
        if (answered) return;
        if (selected.has(option.label)) {
          selected.delete(option.label);
          button.classList.remove('selected');
        } else {
          selected.add(option.label);
          button.classList.add('selected');
        }
        beep(560, 0.08);
      });
      grid.appendChild(button);
    });
    root.appendChild(grid);

    const check = el('button', 'btn btn-teal', 'Check my choices');
    check.type = 'button';
    check.addEventListener('click', function () {
      if (answered) return;
      const correct = (item.options || []).filter(function (o) { return o.correct; }).map(function (o) { return o.label; });
      const same = selected.size === correct.length && correct.every(function (label) { return selected.has(label); });
      if (same) {
        answered = true;
        score += 1;
        happySound();
        setFeedback('Yes — all of those fit.', 'good');
        disableOptions(grid);
        clearActions();
        next();
      } else {
        gentleNudge();
        setFeedback('Some of these fit and some do not. Try again.', 'bad');
        addHint(item.hint);
      }
    });
    actions.appendChild(check);
    addHint(item.hint);
  }

  // ------------------------------------------------------------------ grid / maze
  function renderGrid(item) {
    const size = Number(item.size) || 4;
    const goal = item.goal || [0, 0];
    const walls = item.walls || [];
    let position = (item.start || [0, 0]).slice();
    let won = false;

    function isWall(row, col) {
      return walls.some(function (wall) { return wall[0] === row && wall[1] === col; });
    }

    function draw() {
      clear(root);
      clearActions();
      root.appendChild(el('div', 'play-prompt', item.prompt || 'Find your way home'));

      const wrap = el('div', 'maze-wrap');
      const grid = el('div', 'maze-grid');
      grid.style.gridTemplateColumns = 'repeat(' + size + ', minmax(0, 1fr))';

      for (let row = 0; row < size; row += 1) {
        for (let col = 0; col < size; col += 1) {
          const cell = el('div', 'maze-cell');
          const wall = isWall(row, col);
          const isGoal = row === goal[0] && col === goal[1];
          const isHero = row === position[0] && col === position[1];
          if (wall) cell.classList.add('wall');
          if (isGoal) cell.classList.add('goal');
          if (isHero) cell.classList.add('hero');
          cell.textContent = wall ? '🌳' : (isHero ? '🐣' : (isGoal ? '🏠' : ''));
          grid.appendChild(cell);
        }
      }
      wrap.appendChild(grid);

      const pad = el('div', 'maze-pad');
      [['', '↑', ''], ['←', '', '→'], ['', '↓', '']].forEach(function (row) {
        row.forEach(function (arrow) {
          if (!arrow) {
            pad.appendChild(el('span'));
            return;
          }
          const button = el('button', '', arrow);
          button.type = 'button';
          button.setAttribute('aria-label', arrow === '↑' ? 'Move up' : arrow === '↓' ? 'Move down' : arrow === '←' ? 'Move left' : 'Move right');
          button.addEventListener('click', function () { move(arrow); });
          pad.appendChild(button);
        });
      });
      wrap.appendChild(pad);

      const reset = el('button', 'btn btn-ghost btn-sm', '↺ Start over');
      reset.type = 'button';
      reset.addEventListener('click', function () {
        position = (item.start || [0, 0]).slice();
        won = false;
        setFeedback('', '');
        draw();
      });
      wrap.appendChild(reset);

      root.appendChild(wrap);
      addHint(item.hint);
    }

    function move(arrow) {
      if (won) return;
      const target = position.slice();
      if (arrow === '↑') target[0] -= 1;
      if (arrow === '↓') target[0] += 1;
      if (arrow === '←') target[1] -= 1;
      if (arrow === '→') target[1] += 1;

      const outside = target[0] < 0 || target[1] < 0 || target[0] >= size || target[1] >= size;
      if (outside || isWall(target[0], target[1])) {
        gentleNudge();
        setFeedback('That way is blocked. Try another direction.', 'bad');
        return;
      }

      position = target;
      beep(620, 0.09);
      draw();

      if (position[0] === goal[0] && position[1] === goal[1]) {
        won = true;
        score += 1;
        happySound();
        setFeedback('You made it home!', 'good');
        clearActions();
        next();
      }
    }

    draw();
  }

  // ------------------------------------------------------------------ spot the difference
  function renderSpot(item) {
    root.appendChild(el('div', 'play-prompt', item.prompt || 'Find what changed'));
    const pair = el('div', 'spot-pair');
    const leftScene = el('div', 'spot-scene');
    const rightScene = el('div', 'spot-scene');
    const leftCells = [];
    const rightCells = [];
    let answered = false;
    let misses = 0;

    (item.left || []).forEach(function (emoji) {
      const cell = el('div', 'spot-cell', emoji);
      leftCells.push(cell);
      leftScene.appendChild(cell);
    });

    (item.right || []).forEach(function (emoji, i) {
      const cell = el('button', 'spot-cell', emoji);
      cell.type = 'button';
      cell.setAttribute('aria-label', 'Picture ' + (i + 1));
      cell.addEventListener('click', function () {
        if (answered) return;
        if (i === Number(item.diff)) {
          answered = true;
          cell.classList.add('found');
          if (leftCells[i]) leftCells[i].classList.add('found');
          score += 1;
          happySound();
          setFeedback('You spotted it!', 'good');
          clearActions();
          next();
        } else {
          misses += 1;
          cell.classList.add('wrong');
          setTimeout(function () { cell.classList.remove('wrong'); }, 700);
          gentleNudge();
          if (misses >= 2) {
            setFeedback('Look closely. ' + (item.hint || 'One thing is different.'), 'bad');
          } else {
            setFeedback('Not that one. Look again.', 'bad');
          }
        }
      });
      rightCells.push(cell);
      rightScene.appendChild(cell);
    });

    pair.append(leftScene, rightScene);
    root.appendChild(pair);
    addHint(item.hint);
  }

  // ------------------------------------------------------------------ finish
  function finish() {
    if (finished) return;
    finished = true;
    progressWrap.hidden = true;
    clearActions();
    clear(root);
    setFeedback('', '');

    const support = supportToggle && supportToggle.checked ? 'supported' : 'independent';
    const ratio = total ? score / total : 0;
    const stars = ratio >= 0.999 ? 3 : ratio >= 0.5 ? 2 : 1;

    const done = el('div', 'play-done');
    done.appendChild(el('span', 'big-emoji', stars === 3 ? '🌟' : stars === 2 ? '🎈' : '🌱'));
    done.appendChild(el('h2', '', (stars === 3 ? 'Wonderful playing' : 'Lovely playing') + (childName ? ', ' + childName : '') + '!'));
    done.appendChild(el('p', '', 'You finished ' + title + '.'));
    const starRow = el('div', 'stars');
    for (let i = 0; i < stars; i += 1) starRow.appendChild(el('span', '', '⭐'));
    done.appendChild(starRow);
    done.appendChild(el('p', 'muted small', 'A grown-up can see this play session in the portfolio. There is no ranking and no score to beat.'));
    root.appendChild(done);

    const back = el('a', 'btn btn-sun', 'Choose another game');
    back.href = playHome;
    const again = el('button', 'btn btn-ghost', 'Play again');
    again.type = 'button';
    again.addEventListener('click', function () { window.location.reload(); });
    actions.append(back, again);

    if (completeUrl) {
      fetch(completeUrl, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ score: score, total: total, support: support })
      }).catch(function () {
        /* The child can keep playing even if saving fails. */
      });
    }
  }

  // ------------------------------------------------------------------ router
  function render() {
    if (finished) return;

    if (!items.length && template !== 'memory') {
      finish();
      return;
    }
    if (index >= items.length && template !== 'memory') {
      finish();
      return;
    }

    setProgress();
    setFeedback('', '');
    clearActions();
    clear(root);

    const item = items[index] || {};

    if (template === 'count') return renderCount(item);
    if (template === 'pattern') return renderPattern(item);
    if (template === 'sequence') return renderSequence(item);
    if (template === 'memory') return renderMemory();
    if (template === 'canvas') return renderCanvas(item);
    if (template === 'rhythm') return renderRhythm(item);
    if (template === 'placement') return renderPlacement(item);
    if (template === 'multi') return renderMulti(item);
    if (template === 'grid') return renderGrid(item);
    if (template === 'spot') return renderSpot(item);
    return renderChoice(item);
  }

  render();
})();
