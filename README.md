<div align="center">
  <img src="assets/icon.ico" alt="Square Tile Puzzle Logo" width="160" />

  <p>
    <img src="https://img.shields.io/badge/Web-HTML5%20%7C%20CSS3%20%7C%20JS-e34f26?style=flat-square&logo=html5&logoColor=white" alt="Web Edition" />
    <img src="https://img.shields.io/badge/Python-3.10%2B-3776ab?style=flat-square&logo=python&logoColor=white" alt="Python" />
    <img src="https://img.shields.io/badge/Desktop-tkinter%20%2B%20Pillow-22d3ee?style=flat-square" alt="Desktop Edition" />
    <img src="https://img.shields.io/badge/Mobile-Responsive-success?style=flat-square" alt="Responsive" />
  </p>
</div>

# Square Tile Puzzle

A lightweight image tile-placement puzzle game available in two editions:
1. **Responsive Web Edition** (`index.html`, `styles.css`, `app.js`) — works on desktop and mobile browsers with zero build steps or external dependencies.
2. **Python 3 Desktop Edition** (`puzzle.py`) — modernized `tkinter` + `Pillow` port replacing the legacy PyQt4 implementation.

---

## How to Play

1. Choose a grid size (**3×3**, **4×4**, or **5×5**; defaults to **5×5**).
2. Load the included default image (`assets/example.jpg`) or click **Open Image** to upload/open a PNG, JPEG, WebP, BMP, or GIF picture supported by your browser or Pillow (automatically center-cropped to a square).
3. Move shuffled pieces from the **Pieces** tray onto the **Puzzle Board**:
   - **Desktop**: Drag and drop pieces between the tray and board cells (dropping onto an occupied cell swaps pieces), or click to select a piece and click a target cell.
   - **Mobile / Touch**: Touch-drag pieces directly onto cells, or tap to select a piece and tap a cell to place/swap.
4. Use **Preview** at any time to peek at the full target image, or **Restart** to reshuffle.
5. Complete the puzzle by placing every piece in its matching grid position.

---

## Screenshots

### Responsive Web Edition — Desktop

![Desktop Web Edition](assets/screenshots/web-desktop.png)

### Python 3 Desktop Edition

![Python 3 Desktop Edition](assets/screenshots/python-desktop.png)

---

## Tech Stack & Project Structure

- **Web Edition**: HTML5, CSS3 (Grid + responsive media queries), Vanilla JavaScript (`PointerEvent` drag-and-drop + `<canvas>` tile slicing)
- **Desktop Edition**: Python 3.10+, `tkinter` (standard library), `Pillow` (`PIL.Image`, `PIL.ImageOps`, `PIL.ImageTk`)

```text
puzzle-game-/
├── assets/
│   ├── example.jpg       # Default puzzle image
│   ├── icon.ico          # README logo
│   └── icon.ico          # Application icon
├── index.html            # Web app entry point
├── styles.css            # Responsive desktop & mobile layout and theme
├── app.js                # Web puzzle logic, pointer drag/tap controls, timer & stats
├── puzzle.py             # Python 3 desktop edition (tkinter + Pillow)
├── requirements.txt      # Python dependency (Pillow)
├── .gitignore            # Ignores Python caches, venvs, OS junk, editors, archives
└── README.md             # Project documentation
```

---

## Running Locally

### Option 1: Web Version (Desktop & Mobile)

Serve the project directory over HTTP (recommended, especially for testing across devices on the same network):

```bash
python -m http.server 8000
```

Then open `http://localhost:8000` in your browser (or open `index.html` directly in a modern browser).

### Option 2: Python Desktop Version

1. Ensure Python 3.10+ (tested on Python 3.13) is installed with `tkinter` support.
2. Install Pillow:
   ```bash
   pip install -r requirements.txt
   ```
3. Run the desktop app:
   ```bash
   python puzzle.py
   ```

**Desktop Shortcuts**:
- `Ctrl+O` — Open Image
- `Ctrl+R` — Restart Puzzle
- `P` — Toggle Reference Preview
- `Esc` — Clear Selection / Hide Preview
- `Ctrl+Q` — Exit

---

## Notable Improvements in This Update

- **Extracted & cleaned repository**: Replaced the archived `puzzle.zip` with clean source files and removed dead/generated artifacts (`Thumbs.db`, `.pyc`, unused `B` icon binary, obsolete `PyQt4` `puzzle_rc2.py`/`puzzle_rc3.py`/`puzzle.qrc`).
- **Migrated off deprecated PyQt4**: Replaced unmaintainable `PyQt4` / `sip` code with standard-library `tkinter` + `Pillow` for Python 3.13 compatibility, and added a zero-dependency responsive web edition for desktop and mobile browsers.
- **Fixed core game bugs**:
  - Fixed the `hightlightedRect` typo so board cell highlights clear reliably on drop/leave/reset.
  - Fixed Python 3 integer division bugs (`//` instead of `/`) for tile slicing and coordinate math.
  - Added strict bounds checking for board coordinates and safe guards against null/invalid images or clicking empty tray space.
  - Replaced low-entropy cursor-XOR biased shuffling with a proper Fisher-Yates shuffle.
  - Replaced incremental `inPlace` counters with direct board-state verification and preserved the original image in memory so resizing never degrades tile quality.
- **Added UX & layout enhancements**: Grid-size selector (3×3, 4×4, 5×5), board grid lines, move/placed counters (plus timer on web), reference image preview toggle, piece swapping, click/tap-to-place accessibility, and responsive layouts.
