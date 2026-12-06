(() => {
  'use strict';

  const DEFAULT_IMAGE = 'assets/example.jpg';
  const PIECE_RESOLUTION = 180;
  const DRAG_THRESHOLD_PX = 6;

  const boardEl = document.getElementById('puzzle-board');
  const trayEl = document.getElementById('piece-tray');
  const gridSizeSelect = document.getElementById('grid-size');
  const imageUploadInput = document.getElementById('image-upload');
  const previewBtn = document.getElementById('preview-btn');
  const restartBtn = document.getElementById('restart-btn');
  const playAgainBtn = document.getElementById('play-again-btn');
  const placedStat = document.getElementById('placed-stat');
  const movesStat = document.getElementById('moves-stat');
  const timerStat = document.getElementById('timer-stat');
  const trayCountEl = document.getElementById('tray-count');
  const statusMessageEl = document.getElementById('status-message');
  const referenceOverlay = document.getElementById('reference-overlay');
  const referenceImg = document.getElementById('reference-img');
  const winOverlay = document.getElementById('win-overlay');
  const winSummary = document.getElementById('win-summary');

  const state = {
    gridSize: 5,
    sourceImage: null,
    objectUrl: null,
    imageLoadRequestId: 0,
    pendingObjectUrls: new Map(),
    moves: 0,
    elapsedSeconds: 0,
    timerStartedAt: null,
    timerId: null,
    solved: false,
    selectedPiece: null,
    drag: null,
  };

  function setStatus(message = '') {
    statusMessageEl.textContent = message;
  }

  function formatTime(totalSeconds) {
    const mins = Math.floor(totalSeconds / 60);
    const secs = totalSeconds % 60;
    return `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
  }

  function stopTimer() {
    if (state.timerId !== null) {
      state.elapsedSeconds = Math.floor((Date.now() - state.timerStartedAt) / 1000);
      clearInterval(state.timerId);
      state.timerId = null;
      state.timerStartedAt = null;
      timerStat.textContent = formatTime(state.elapsedSeconds);
    }
  }

  function startTimerIfNeeded() {
    if (state.timerId !== null || state.solved) {
      return;
    }
    state.timerStartedAt = Date.now() - state.elapsedSeconds * 1000;
    state.timerId = setInterval(() => {
      state.elapsedSeconds = Math.floor((Date.now() - state.timerStartedAt) / 1000);
      timerStat.textContent = formatTime(state.elapsedSeconds);
    }, 1000);
  }

  function shuffleArray(items) {
    for (let i = items.length - 1; i > 0; i -= 1) {
      const j = Math.floor(Math.random() * (i + 1));
      [items[i], items[j]] = [items[j], items[i]];
    }
    // Avoid starting completely unshuffled when more than 1 piece exists.
    if (items.length > 1 && items.every((piece, idx) => Number(piece.dataset.index) === idx)) {
      [items[0], items[1]] = [items[1], items[0]];
    }
    return items;
  }

  function clearSelection() {
    if (state.selectedPiece) {
      state.selectedPiece.classList.remove('is-selected');
      state.selectedPiece = null;
    }
  }

  function selectPiece(pieceEl) {
    if (state.solved) {
      return;
    }
    if (state.selectedPiece === pieceEl) {
      clearSelection();
      return;
    }
    clearSelection();
    state.selectedPiece = pieceEl;
    pieceEl.classList.add('is-selected');
  }

  function createPieceElement(row, col, index, crop) {
    const piece = document.createElement('div');
    piece.className = 'puzzle-piece';
    piece.dataset.row = String(row);
    piece.dataset.col = String(col);
    piece.dataset.index = String(index);
    piece.tabIndex = 0;
    piece.setAttribute('role', 'button');
    piece.setAttribute('aria-label', `Puzzle piece ${index + 1}`);

    const canvas = document.createElement('canvas');
    canvas.width = PIECE_RESOLUTION;
    canvas.height = PIECE_RESOLUTION;
    const ctx = canvas.getContext('2d');

    const tileSrcSize = crop.size / state.gridSize;
    const sx = crop.offsetX + col * tileSrcSize;
    const sy = crop.offsetY + row * tileSrcSize;
    ctx.drawImage(
      state.sourceImage,
      sx,
      sy,
      tileSrcSize,
      tileSrcSize,
      0,
      0,
      PIECE_RESOLUTION,
      PIECE_RESOLUTION
    );

    piece.appendChild(canvas);
    piece.addEventListener('pointerdown', onPiecePointerDown);
    piece.addEventListener('keydown', (event) => {
      if (event.key === 'Enter' || event.key === ' ') {
        event.preventDefault();
        selectPiece(piece);
      }
    });

    return piece;
  }

  function buildBoard() {
    boardEl.innerHTML = '';
    boardEl.style.setProperty('--grid-size', String(state.gridSize));

    for (let row = 0; row < state.gridSize; row += 1) {
      for (let col = 0; col < state.gridSize; col += 1) {
        const cell = document.createElement('div');
        cell.className = 'board-cell';
        cell.dataset.row = String(row);
        cell.dataset.col = String(col);
        cell.tabIndex = 0;
        cell.setAttribute('role', 'gridcell');
        cell.setAttribute('aria-label', `Row ${row + 1}, Column ${col + 1}`);

        cell.addEventListener('click', () => onCellClick(cell));
        cell.addEventListener('keydown', (event) => {
          if (event.key === 'Enter' || event.key === ' ') {
            event.preventDefault();
            onCellClick(cell);
          }
        });

        boardEl.appendChild(cell);
      }
    }
  }

  function updateStatsAndCheckWin() {
    const total = state.gridSize * state.gridSize;
    const cells = boardEl.querySelectorAll('.board-cell');
    let placedCount = 0;
    let correctCount = 0;

    cells.forEach((cell) => {
      const piece = cell.querySelector('.puzzle-piece');
      if (!piece) {
        return;
      }
      placedCount += 1;
      if (piece.dataset.row === cell.dataset.row && piece.dataset.col === cell.dataset.col) {
        correctCount += 1;
      }
    });

    placedStat.textContent = `${placedCount} / ${total}`;
    movesStat.textContent = String(state.moves);
    const remaining = trayEl.querySelectorAll('.puzzle-piece').length;
    trayCountEl.textContent = `${remaining} remaining`;

    if (placedCount === total && correctCount === total && !state.solved) {
      state.solved = true;
      stopTimer();
      clearSelection();
      setPreviewVisible(false);
      winSummary.textContent = `Completed ${state.gridSize}×${state.gridSize} in ${formatTime(state.elapsedSeconds)} with ${state.moves} moves.`;
      winOverlay.hidden = false;
    }
  }

  function movePieceToCell(pieceEl, targetCell) {
    if (!pieceEl || !targetCell || state.solved) {
      return;
    }

    const sourceContainer = pieceEl.parentElement;
    if (sourceContainer === targetCell) {
      return;
    }

    const existingPiece = targetCell.querySelector('.puzzle-piece');
    if (existingPiece && existingPiece !== pieceEl) {
      if (sourceContainer && sourceContainer.classList.contains('board-cell')) {
        sourceContainer.appendChild(existingPiece);
      } else {
        trayEl.appendChild(existingPiece);
      }
    }

    targetCell.appendChild(pieceEl);
    startTimerIfNeeded();
    state.moves += 1;
    clearSelection();
    updateStatsAndCheckWin();
  }

  function movePieceToTray(pieceEl) {
    if (!pieceEl || state.solved) {
      return;
    }
    if (pieceEl.parentElement === trayEl) {
      clearSelection();
      return;
    }
    trayEl.appendChild(pieceEl);
    startTimerIfNeeded();
    state.moves += 1;
    clearSelection();
    updateStatsAndCheckWin();
  }

  function onCellClick(cell) {
    if (state.solved || !state.selectedPiece) {
      return;
    }
    movePieceToCell(state.selectedPiece, cell);
  }

  function clearDropHighlights() {
    boardEl.querySelectorAll('.board-cell.is-highlighted').forEach((cell) => {
      cell.classList.remove('is-highlighted');
    });
    trayEl.classList.remove('is-highlighted');
  }

  function getDropTargetAt(clientX, clientY) {
    const el = document.elementFromPoint(clientX, clientY);
    if (!el) {
      return null;
    }
    const cell = el.closest('.board-cell');
    if (cell && boardEl.contains(cell)) {
      return { type: 'cell', element: cell };
    }
    if (el === trayEl || trayEl.contains(el)) {
      return { type: 'tray', element: trayEl };
    }
    return null;
  }

  function createDragGhost(pieceEl, width, height) {
    const ghost = document.createElement('div');
    ghost.className = 'drag-ghost';
    ghost.style.width = `${width}px`;
    ghost.style.height = `${height}px`;

    const srcCanvas = pieceEl.querySelector('canvas');
    const ghostCanvas = document.createElement('canvas');
    ghostCanvas.width = srcCanvas.width;
    ghostCanvas.height = srcCanvas.height;
    ghostCanvas.getContext('2d').drawImage(srcCanvas, 0, 0);

    ghost.appendChild(ghostCanvas);
    document.body.appendChild(ghost);
    return ghost;
  }

  function onPiecePointerDown(event) {
    if (state.solved) {
      return;
    }
    if (event.pointerType === 'mouse' && event.button !== 0) {
      return;
    }

    const pieceEl = event.currentTarget;
    event.preventDefault();

    const rect = pieceEl.getBoundingClientRect();
    state.drag = {
      pieceEl,
      pointerId: event.pointerId,
      startX: event.clientX,
      startY: event.clientY,
      width: rect.width,
      height: rect.height,
      active: false,
      ghost: null,
    };

    window.addEventListener('pointermove', onWindowPointerMove);
    window.addEventListener('pointerup', onWindowPointerUp);
    window.addEventListener('pointercancel', onWindowPointerCancel);
  }

  function onWindowPointerMove(event) {
    const drag = state.drag;
    if (!drag || event.pointerId !== drag.pointerId) {
      return;
    }

    const dx = event.clientX - drag.startX;
    const dy = event.clientY - drag.startY;
    if (!drag.active && Math.hypot(dx, dy) >= DRAG_THRESHOLD_PX) {
      drag.active = true;
      clearSelection();
      drag.pieceEl.classList.add('is-dragging-source');
      const boardCellSample = boardEl.querySelector('.board-cell');
      const ghostSize = boardCellSample
        ? boardCellSample.getBoundingClientRect().width
        : drag.width;
      drag.ghost = createDragGhost(drag.pieceEl, ghostSize, ghostSize);
    }

    if (!drag.active) {
      return;
    }

    drag.ghost.style.left = `${event.clientX}px`;
    drag.ghost.style.top = `${event.clientY}px`;

    clearDropHighlights();
    const target = getDropTargetAt(event.clientX, event.clientY);
    if (target) {
      target.element.classList.add('is-highlighted');
    }
  }

  function cleanupDrag() {
    if (!state.drag) {
      return;
    }
    state.drag.pieceEl.classList.remove('is-dragging-source');
    if (state.drag.ghost) {
      state.drag.ghost.remove();
    }
    clearDropHighlights();
    state.drag = null;

    window.removeEventListener('pointermove', onWindowPointerMove);
    window.removeEventListener('pointerup', onWindowPointerUp);
    window.removeEventListener('pointercancel', onWindowPointerCancel);
  }

  function onWindowPointerUp(event) {
    const drag = state.drag;
    if (!drag || event.pointerId !== drag.pointerId) {
      return;
    }

    const wasActive = drag.active;
    const pieceEl = drag.pieceEl;
    cleanupDrag();

    if (!wasActive) {
      // Tap/click behavior: if another piece is selected on a board cell,
      // tapping an occupied board cell swaps/places onto that cell.
      const clickedCell = pieceEl.closest('.board-cell');
      if (state.selectedPiece && state.selectedPiece !== pieceEl && clickedCell) {
        movePieceToCell(state.selectedPiece, clickedCell);
      } else {
        selectPiece(pieceEl);
      }
      return;
    }

    const target = getDropTargetAt(event.clientX, event.clientY);
    if (!target) {
      return;
    }
    if (target.type === 'cell') {
      movePieceToCell(pieceEl, target.element);
    } else if (target.type === 'tray') {
      movePieceToTray(pieceEl);
    }
  }

  function onWindowPointerCancel() {
    cleanupDrag();
  }

  function setPreviewVisible(visible) {
    referenceOverlay.hidden = !visible;
    previewBtn.setAttribute('aria-pressed', String(visible));
  }

  function setupPuzzle() {
    if (!state.sourceImage) {
      return;
    }

    cleanupDrag();
    clearSelection();
    stopTimer();
    setPreviewVisible(false);
    winOverlay.hidden = true;

    state.moves = 0;
    state.elapsedSeconds = 0;
    state.solved = false;
    timerStat.textContent = '00:00';
    setStatus('');

    buildBoard();
    trayEl.innerHTML = '';

    const imgW = state.sourceImage.naturalWidth || state.sourceImage.width;
    const imgH = state.sourceImage.naturalHeight || state.sourceImage.height;
    const size = Math.min(imgW, imgH);
    const crop = {
      size,
      offsetX: Math.floor((imgW - size) / 2),
      offsetY: Math.floor((imgH - size) / 2),
    };

    const pieces = [];
    let index = 0;
    for (let row = 0; row < state.gridSize; row += 1) {
      for (let col = 0; col < state.gridSize; col += 1) {
        pieces.push(createPieceElement(row, col, index, crop));
        index += 1;
      }
    }

    shuffleArray(pieces).forEach((piece) => trayEl.appendChild(piece));
    updateStatsAndCheckWin();
  }

  function loadImageFromSrc(src, { isObjectUrl = false } = {}) {
    const requestId = ++state.imageLoadRequestId;

    // A newer request makes pending uploads obsolete; release their URLs now.
    state.pendingObjectUrls.forEach((pendingUrl) => URL.revokeObjectURL(pendingUrl));
    state.pendingObjectUrls.clear();
    if (isObjectUrl) {
      state.pendingObjectUrls.set(requestId, src);
    }

    const img = new Image();
    img.onload = () => {
      if (requestId !== state.imageLoadRequestId) {
        if (isObjectUrl) URL.revokeObjectURL(src);
        return;
      }
      state.pendingObjectUrls.delete(requestId);
      if (state.objectUrl && state.objectUrl !== src) {
        URL.revokeObjectURL(state.objectUrl);
        state.objectUrl = null;
      }
      if (isObjectUrl) {
        state.objectUrl = src;
      }
      state.sourceImage = img;
      referenceImg.src = src;
      restartBtn.disabled = false;
      previewBtn.disabled = false;
      setupPuzzle();
    };
    img.onerror = () => {
      if (isObjectUrl) {
        URL.revokeObjectURL(src);
        state.pendingObjectUrls.delete(requestId);
      }
      if (requestId !== state.imageLoadRequestId) {
        return;
      }
      setStatus('Could not decode that image. Choose a supported PNG, JPEG, WebP, BMP, or GIF image.');
      if (!state.sourceImage) {
        restartBtn.disabled = true;
        previewBtn.disabled = true;
      }
    };
    img.src = src;
  }

  trayEl.addEventListener('click', (event) => {
    if (event.target === trayEl && state.selectedPiece) {
      movePieceToTray(state.selectedPiece);
    }
  });

  gridSizeSelect.addEventListener('change', () => {
    const nextSize = Number(gridSizeSelect.value);
    if ([3, 4, 5].includes(nextSize)) {
      state.gridSize = nextSize;
      setupPuzzle();
    }
  });

  imageUploadInput.addEventListener('change', (event) => {
    const file = event.target.files && event.target.files[0];
    if (!file) {
      return;
    }
    const url = URL.createObjectURL(file);
    loadImageFromSrc(url, { isObjectUrl: true });
    imageUploadInput.value = '';
  });

  previewBtn.addEventListener('click', () => {
    if (!state.sourceImage) {
      return;
    }
    setPreviewVisible(referenceOverlay.hidden);
  });

  restartBtn.addEventListener('click', setupPuzzle);
  playAgainBtn.addEventListener('click', setupPuzzle);

  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') {
      clearSelection();
      setPreviewVisible(false);
    }
  });

  loadImageFromSrc(DEFAULT_IMAGE);
})();
