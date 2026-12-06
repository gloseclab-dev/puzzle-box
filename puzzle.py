#!/usr/bin/env python3
"""Square Tile Puzzle — Python 3 desktop edition using tkinter and Pillow."""

from __future__ import annotations

import random
import tkinter as tk
import warnings
from pathlib import Path
from tkinter import filedialog, messagebox
from PIL import Image, ImageOps, ImageTk

APP_DIR = Path(__file__).resolve().parent
ASSETS_DIR = APP_DIR / "assets"
DEFAULT_IMAGE_PATH = ASSETS_DIR / "example.jpg"
DEFAULT_ICON_PATH = ASSETS_DIR / "icon.ico"

GRID_OPTIONS = (3, 4, 5)
DEFAULT_GRID_SIZE = 5
TRAY_TILE_PX = 68
TRAY_GAP_PX = 8
DRAG_THRESHOLD_PX = 6
MAX_IMAGE_PIXELS = 40_000_000

BG_COLOR = "#0f172a"
SURFACE_COLOR = "#1e293b"
CANVAS_BG = "#0b1220"
BORDER_COLOR = "#334155"
TEXT_COLOR = "#f8fafc"
MUTED_COLOR = "#94a3b8"
ACCENT_COLOR = "#38bdf8"
HIGHLIGHT_FILL = "#7f1d1d"
HIGHLIGHT_OUTLINE = "#f87171"


def compute_center_crop_box(width: int, height: int) -> tuple[int, int, int, int]:
    """Return an integer (left, top, right, bottom) centered square crop box."""
    if width <= 0 or height <= 0:
        raise ValueError("Image dimensions must be positive.")
    side = min(width, height)
    left = (width - side) // 2
    top = (height - side) // 2
    return (left, top, left + side, top + side)


def target_cell_from_coords(
    x: int, y: int, board_px: int, grid_size: int
) -> tuple[int, int] | None:
    """Map canvas (x, y) coordinates to a bounded (row, col) cell, or None if out of bounds."""
    if grid_size <= 0 or board_px <= 0:
        return None
    if x < 0 or y < 0 or x >= board_px or y >= board_px:
        return None
    cell_px = board_px // grid_size
    if cell_px <= 0:
        return None
    col = min(x // cell_px, grid_size - 1)
    row = min(y // cell_px, grid_size - 1)
    return (row, col)


def shuffle_piece_ids(piece_ids: list[int], rng: random.Random | None = None) -> list[int]:
    """Return a Fisher-Yates shuffled copy of piece_ids, avoiding trivial identity order."""
    shuffled = list(piece_ids)
    generator = rng if rng is not None else random.SystemRandom()
    generator.shuffle(shuffled)
    if len(shuffled) > 1 and shuffled == sorted(shuffled):
        shuffled[0], shuffled[1] = shuffled[1], shuffled[0]
    return shuffled


def is_board_solved(
    board_grid: dict[tuple[int, int], int],
    pieces_by_id: dict[int, dict],
    grid_size: int,
) -> bool:
    """Validate that every cell in the grid holds the matching piece."""
    expected_count = grid_size * grid_size
    if len(board_grid) != expected_count:
        return False
    for row in range(grid_size):
        for col in range(grid_size):
            piece_id = board_grid.get((row, col))
            if piece_id is None:
                return False
            piece = pieces_by_id.get(piece_id)
            if piece is None:
                return False
            if piece["correct_row"] != row or piece["correct_col"] != col:
                return False
    return True


class PuzzleApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Tile Puzzle")
        self.root.configure(bg=BG_COLOR)
        self.root.minsize(680, 480)

        self._load_window_icon()

        self.grid_size = DEFAULT_GRID_SIZE
        self.board_px = 400
        self.cell_px = self.board_px // self.grid_size

        self.original_image: Image.Image | None = None
        self.reference_photo: ImageTk.PhotoImage | None = None
        self.pieces_by_id: dict[int, dict] = {}
        self.board_grid: dict[tuple[int, int], int] = {}
        self.tray_order: list[int] = []
        self.tray_item_bounds: list[tuple[int, int, int, int, int]] = []

        self.moves = 0
        self.solved = False
        self.preview_visible = False
        self.selected_piece_id: int | None = None
        self.hovered_cell: tuple[int, int] | None = None
        self.hovered_tray = False
        self.drag_state: dict | None = None
        self._resize_after_id: str | None = None

        self._build_menu()
        self._build_ui()
        self._bind_events()

        if DEFAULT_IMAGE_PATH.is_file():
            self.load_image(DEFAULT_IMAGE_PATH, show_error=False)
        else:
            self.status_var.set("Default image not found. Use File -> Open Image...")

    def _load_window_icon(self) -> None:
        if not DEFAULT_ICON_PATH.is_file():
            return
        try:
            self.root.iconbitmap(str(DEFAULT_ICON_PATH))
        except tk.TclError:
            pass

    def _build_menu(self) -> None:
        menubar = tk.Menu(self.root)

        file_menu = tk.Menu(menubar, tearoff=False)
        file_menu.add_command(label="Open Image...", accelerator="Ctrl+O", command=self.prompt_open_image)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", accelerator="Ctrl+Q", command=self.root.quit)
        menubar.add_cascade(label="File", menu=file_menu)

        game_menu = tk.Menu(menubar, tearoff=False)
        game_menu.add_command(label="Restart", accelerator="Ctrl+R", command=self.restart_puzzle)
        game_menu.add_command(label="Toggle Preview", accelerator="P", command=self.toggle_preview)
        game_menu.add_separator()

        self.grid_var = tk.IntVar(value=self.grid_size)
        for size in GRID_OPTIONS:
            game_menu.add_radiobutton(
                label=f"{size} x {size}",
                variable=self.grid_var,
                value=size,
                command=self._on_grid_size_changed,
            )
        menubar.add_cascade(label="Game", menu=game_menu)

        self.root.config(menu=menubar)

    def _build_ui(self) -> None:
        toolbar = tk.Frame(self.root, bg=SURFACE_COLOR, padx=12, pady=10)
        toolbar.pack(fill=tk.X, padx=12, pady=(12, 8))

        tk.Button(
            toolbar,
            text="Open Image",
            command=self.prompt_open_image,
            bg="#334155",
            fg=TEXT_COLOR,
            activebackground="#475569",
            activeforeground=TEXT_COLOR,
            relief=tk.FLAT,
            padx=10,
            pady=4,
            cursor="hand2",
        ).pack(side=tk.LEFT, padx=(0, 8))

        tk.Label(toolbar, text="Grid:", bg=SURFACE_COLOR, fg=MUTED_COLOR).pack(side=tk.LEFT)
        for size in GRID_OPTIONS:
            tk.Radiobutton(
                toolbar,
                text=f"{size}x{size}",
                variable=self.grid_var,
                value=size,
                command=self._on_grid_size_changed,
                bg=SURFACE_COLOR,
                fg=TEXT_COLOR,
                selectcolor="#0284c7",
                activebackground=SURFACE_COLOR,
                activeforeground=TEXT_COLOR,
                indicatoron=False,
                padx=8,
                pady=3,
                relief=tk.FLAT,
                cursor="hand2",
            ).pack(side=tk.LEFT, padx=2)

        self.preview_btn = tk.Button(
            toolbar,
            text="Preview",
            command=self.toggle_preview,
            bg="#334155",
            fg=TEXT_COLOR,
            activebackground="#475569",
            activeforeground=TEXT_COLOR,
            relief=tk.FLAT,
            padx=10,
            pady=4,
            cursor="hand2",
        )
        self.preview_btn.pack(side=tk.LEFT, padx=(10, 6))

        self.restart_btn = tk.Button(
            toolbar,
            text="Restart",
            command=self.restart_puzzle,
            bg="#0284c7",
            fg="#ffffff",
            activebackground="#38bdf8",
            activeforeground="#082f49",
            relief=tk.FLAT,
            padx=12,
            pady=4,
            cursor="hand2",
        )
        self.restart_btn.pack(side=tk.LEFT)

        self.stats_var = tk.StringVar(value="Placed: 0 / 25   Moves: 0")
        tk.Label(
            toolbar,
            textvariable=self.stats_var,
            bg=SURFACE_COLOR,
            fg=TEXT_COLOR,
            font=("Segoe UI", 10, "bold"),
        ).pack(side=tk.RIGHT)

        self.status_var = tk.StringVar(value="")
        tk.Label(
            self.root,
            textvariable=self.status_var,
            bg=BG_COLOR,
            fg=MUTED_COLOR,
            anchor="w",
            padx=14,
        ).pack(fill=tk.X)

        self.main_pane = tk.Frame(self.root, bg=BG_COLOR)
        self.main_pane.pack(fill=tk.BOTH, expand=True, padx=12, pady=(4, 12))

        board_container = tk.Frame(self.main_pane, bg=SURFACE_COLOR, padx=10, pady=10)
        board_container.pack(side=tk.LEFT, fill=tk.BOTH, expand=False, padx=(0, 10))

        self.board_canvas = tk.Canvas(
            board_container,
            width=self.board_px,
            height=self.board_px,
            bg=CANVAS_BG,
            highlightthickness=2,
            highlightbackground=BORDER_COLOR,
        )
        self.board_canvas.pack(anchor="center", expand=True)

        tray_container = tk.Frame(self.main_pane, bg=SURFACE_COLOR, padx=10, pady=10)
        tray_container.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        tk.Label(
            tray_container,
            text="Pieces (drag or click to select & place)",
            bg=SURFACE_COLOR,
            fg=MUTED_COLOR,
            anchor="w",
        ).pack(fill=tk.X, pady=(0, 6))

        tray_scroll_frame = tk.Frame(tray_container, bg=CANVAS_BG)
        tray_scroll_frame.pack(fill=tk.BOTH, expand=True)

        self.tray_canvas = tk.Canvas(
            tray_scroll_frame,
            bg=CANVAS_BG,
            highlightthickness=1,
            highlightbackground=BORDER_COLOR,
        )
        self.tray_scrollbar = tk.Scrollbar(
            tray_scroll_frame, orient=tk.VERTICAL, command=self.tray_canvas.yview
        )
        self.tray_canvas.configure(yscrollcommand=self.tray_scrollbar.set)

        self.tray_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.tray_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

    def _bind_events(self) -> None:
        self.root.bind("<Control-o>", lambda _e: self.prompt_open_image())
        self.root.bind("<Control-q>", lambda _e: self.root.quit())
        self.root.bind("<Control-r>", lambda _e: self.restart_puzzle())
        self.root.bind("<Escape>", lambda _e: self._clear_selection())
        self.root.bind("p", lambda _e: self.toggle_preview())

        self.main_pane.bind("<Configure>", self._on_workspace_resize)
        self.tray_canvas.bind("<Configure>", lambda _e: self._render_tray())
        self.tray_canvas.bind("<MouseWheel>", self._on_tray_mousewheel)

        self.board_canvas.bind("<ButtonPress-1>", self._on_board_press)
        self.board_canvas.bind("<B1-Motion>", self._on_drag_motion)
        self.board_canvas.bind("<ButtonRelease-1>", self._on_drag_release)

        self.tray_canvas.bind("<ButtonPress-1>", self._on_tray_press)
        self.tray_canvas.bind("<B1-Motion>", self._on_drag_motion)
        self.tray_canvas.bind("<ButtonRelease-1>", self._on_drag_release)

    def _on_tray_mousewheel(self, event: tk.Event) -> None:
        if event.delta:
            self.tray_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def _on_workspace_resize(self, event: tk.Event) -> None:
        if event.widget is not self.main_pane:
            return
        if self._resize_after_id is not None:
            self.root.after_cancel(self._resize_after_id)
        self._resize_after_id = self.root.after(80, self._apply_responsive_board_size)

    def _apply_responsive_board_size(self) -> None:
        self._resize_after_id = None
        pane_w = self.main_pane.winfo_width()
        pane_h = self.main_pane.winfo_height()
        if pane_w < 100 or pane_h < 100:
            return

        available = min(max(240, pane_w - 300), max(240, pane_h - 36), 600)
        new_board_px = max(self.grid_size * 40, (available // self.grid_size) * self.grid_size)
        if new_board_px != self.board_px:
            self.board_px = new_board_px
            self.cell_px = self.board_px // self.grid_size
            self.board_canvas.config(width=self.board_px, height=self.board_px)
            if self.original_image is not None:
                self._rebuild_scaled_pixmaps()
                self._render_all()

    def prompt_open_image(self) -> None:
        selected = filedialog.askopenfilename(
            parent=self.root,
            title="Open Puzzle Image",
            filetypes=[
                ("Image Files", "*.png *.jpg *.jpeg *.bmp *.webp *.gif"),
                ("All Files", "*.*"),
            ],
        )
        if selected:
            self.load_image(Path(selected), show_error=True)

    def load_image(self, path: Path, show_error: bool = True) -> None:
        try:
            # Treat Pillow's decompression-bomb warning as a load failure too.
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                with Image.open(path) as img:
                    if img.width * img.height > MAX_IMAGE_PIXELS:
                        raise ValueError(
                            f"Image is too large. Maximum size is {MAX_IMAGE_PIXELS:,} pixels."
                        )
                    transposed = ImageOps.exif_transpose(img)
                    if transposed.width * transposed.height > MAX_IMAGE_PIXELS:
                        raise ValueError(
                            f"Image is too large. Maximum size is {MAX_IMAGE_PIXELS:,} pixels."
                        )
                    rgb_img = transposed.convert("RGB")
        except Exception as exc:
            if show_error:
                messagebox.showerror(
                    "Open Image", f"Could not load image:\n{path}\n\n{exc}", parent=self.root
                )
            else:
                self.status_var.set(f"Could not load default image ({path.name}).")
            return

        crop_box = compute_center_crop_box(rgb_img.width, rgb_img.height)
        self.original_image = rgb_img.crop(crop_box)
        self.status_var.set(f"Loaded: {path.name} — Drag pieces or click to select and place.")
        self.restart_puzzle()

    def _on_grid_size_changed(self) -> None:
        new_size = self.grid_var.get()
        if new_size in GRID_OPTIONS and new_size != self.grid_size:
            self.grid_size = new_size
            self._apply_responsive_board_size()
            if self.original_image is not None:
                self.restart_puzzle()

    def restart_puzzle(self) -> None:
        if self.original_image is None:
            messagebox.showinfo(
                "No Image Loaded",
                "Please open an image first using File -> Open Image.",
                parent=self.root,
            )
            return

        self._destroy_drag_ghost()
        self.drag_state = None
        self.selected_piece_id = None
        self.hovered_cell = None
        self.hovered_tray = False
        self.preview_visible = False
        self._update_preview_button()

        self.moves = 0
        self.solved = False
        self.board_grid.clear()
        self.pieces_by_id.clear()

        self.cell_px = self.board_px // self.grid_size
        self.board_px = self.cell_px * self.grid_size
        self.board_canvas.config(width=self.board_px, height=self.board_px)

        idx = 0
        for row in range(self.grid_size):
            for col in range(self.grid_size):
                self.pieces_by_id[idx] = {
                    "id": idx,
                    "correct_row": row,
                    "correct_col": col,
                    "board_photo": None,
                    "tray_photo": None,
                }
                idx += 1

        self.tray_order = shuffle_piece_ids(list(self.pieces_by_id.keys()))
        self._rebuild_scaled_pixmaps()
        self._render_all()
        self._update_stats()

    def _rebuild_scaled_pixmaps(self) -> None:
        if self.original_image is None:
            return
        resample = getattr(Image, "Resampling", Image).LANCZOS
        board_img = self.original_image.resize((self.board_px, self.board_px), resample)
        self.reference_photo = ImageTk.PhotoImage(board_img)

        for piece in self.pieces_by_id.values():
            r = piece["correct_row"]
            c = piece["correct_col"]
            left = c * self.cell_px
            top = r * self.cell_px
            tile = board_img.crop((left, top, left + self.cell_px, top + self.cell_px))
            piece["board_photo"] = ImageTk.PhotoImage(tile)
            tray_tile = tile.resize((TRAY_TILE_PX, TRAY_TILE_PX), resample)
            piece["tray_photo"] = ImageTk.PhotoImage(tray_tile)

    def toggle_preview(self) -> None:
        if self.original_image is None:
            return
        self.preview_visible = not self.preview_visible
        self._update_preview_button()
        self._render_board()

    def _update_preview_button(self) -> None:
        self.preview_btn.config(
            bg=ACCENT_COLOR if self.preview_visible else "#334155",
            fg="#082f49" if self.preview_visible else TEXT_COLOR,
        )

    def _clear_selection(self) -> None:
        self.selected_piece_id = None
        if self.preview_visible:
            self.preview_visible = False
            self._update_preview_button()
        self._render_all()

    def _render_all(self) -> None:
        self._render_board()
        self._render_tray()

    def _render_board(self) -> None:
        canvas = self.board_canvas
        canvas.delete("all")

        for row in range(self.grid_size):
            for col in range(self.grid_size):
                x0 = col * self.cell_px
                y0 = row * self.cell_px
                x1 = x0 + self.cell_px
                y1 = y0 + self.cell_px

                is_hover = self.hovered_cell == (row, col)
                fill = HIGHLIGHT_FILL if is_hover else CANVAS_BG
                outline = HIGHLIGHT_OUTLINE if is_hover else "#1e293b"
                canvas.create_rectangle(x0, y0, x1, y1, fill=fill, outline=outline, width=1)

                piece_id = self.board_grid.get((row, col))
                if piece_id is not None:
                    piece = self.pieces_by_id.get(piece_id)
                    if piece and piece["board_photo"] is not None:
                        canvas.create_image(x0, y0, image=piece["board_photo"], anchor="nw")
                    if piece_id == self.selected_piece_id:
                        canvas.create_rectangle(
                            x0 + 2, y0 + 2, x1 - 2, y1 - 2, outline=ACCENT_COLOR, width=3
                        )
                if is_hover:
                    canvas.create_rectangle(
                        x0 + 1, y0 + 1, x1 - 1, y1 - 1, outline=HIGHLIGHT_OUTLINE, width=2
                    )

        if self.preview_visible and self.reference_photo is not None:
            canvas.create_image(0, 0, image=self.reference_photo, anchor="nw")

    def _render_tray(self) -> None:
        canvas = self.tray_canvas
        canvas.delete("all")
        self.tray_item_bounds.clear()

        tray_w = max(canvas.winfo_width(), TRAY_TILE_PX + TRAY_GAP_PX * 2)
        cols = max(1, (tray_w - TRAY_GAP_PX) // (TRAY_TILE_PX + TRAY_GAP_PX))

        canvas.config(
            highlightbackground=ACCENT_COLOR if self.hovered_tray else BORDER_COLOR
        )

        for idx, piece_id in enumerate(self.tray_order):
            row = idx // cols
            col = idx % cols
            x0 = TRAY_GAP_PX + col * (TRAY_TILE_PX + TRAY_GAP_PX)
            y0 = TRAY_GAP_PX + row * (TRAY_TILE_PX + TRAY_GAP_PX)
            x1 = x0 + TRAY_TILE_PX
            y1 = y0 + TRAY_TILE_PX

            piece = self.pieces_by_id.get(piece_id)
            if piece and piece["tray_photo"] is not None:
                canvas.create_image(x0, y0, image=piece["tray_photo"], anchor="nw")
            if piece_id == self.selected_piece_id:
                canvas.create_rectangle(
                    x0 + 1, y0 + 1, x1 - 1, y1 - 1, outline=ACCENT_COLOR, width=3
                )
            else:
                canvas.create_rectangle(x0, y0, x1, y1, outline=BORDER_COLOR, width=1)
            self.tray_item_bounds.append((x0, y0, x1, y1, piece_id))

        rows = (len(self.tray_order) + cols - 1) // cols if self.tray_order else 1
        total_h = max(120, TRAY_GAP_PX + rows * (TRAY_TILE_PX + TRAY_GAP_PX))
        canvas.configure(scrollregion=(0, 0, tray_w, total_h))

    def _update_stats(self) -> None:
        total = self.grid_size * self.grid_size
        placed = len(self.board_grid)
        self.stats_var.set(f"Placed: {placed} / {total}   Moves: {self.moves}")

    def _hit_test_tray(self, canvas_x: int, canvas_y: int) -> int | None:
        cy = self.tray_canvas.canvasy(canvas_y)
        cx = self.tray_canvas.canvasx(canvas_x)
        for x0, y0, x1, y1, piece_id in self.tray_item_bounds:
            if x0 <= cx <= x1 and y0 <= cy <= y1:
                return piece_id
        return None

    def _on_board_press(self, event: tk.Event) -> None:
        if self.solved or self.preview_visible or self.original_image is None:
            return
        cell = target_cell_from_coords(event.x, event.y, self.board_px, self.grid_size)
        if cell is None:
            return

        piece_id = self.board_grid.get(cell)
        if piece_id is None:
            if self.selected_piece_id is not None:
                self._place_piece_at_cell(self.selected_piece_id, cell)
            return

        self.drag_state = {
            "piece_id": piece_id,
            "source_cell": cell,
            "start_x": event.x_root,
            "start_y": event.y_root,
            "active": False,
            "ghost": None,
        }

    def _on_tray_press(self, event: tk.Event) -> None:
        if self.solved or self.original_image is None:
            return
        piece_id = self._hit_test_tray(event.x, event.y)
        if piece_id is None:
            if self.selected_piece_id is not None:
                self._move_piece_to_tray(self.selected_piece_id)
            return

        self.drag_state = {
            "piece_id": piece_id,
            "source_cell": None,
            "start_x": event.x_root,
            "start_y": event.y_root,
            "active": False,
            "ghost": None,
        }

    def _create_drag_ghost(self, piece_id: int, x_root: int, y_root: int) -> tk.Toplevel | None:
        piece = self.pieces_by_id.get(piece_id)
        if not piece or piece["board_photo"] is None:
            return None
        ghost = tk.Toplevel(self.root)
        ghost.overrideredirect(True)
        try:
            ghost.wm_attributes("-topmost", True)
        except tk.TclError:
            pass
        lbl = tk.Label(
            ghost,
            image=piece["board_photo"],
            bd=2,
            relief=tk.SOLID,
            bg=ACCENT_COLOR,
        )
        lbl.pack()
        self._position_ghost(ghost, x_root, y_root)
        return ghost

    def _position_ghost(self, ghost: tk.Toplevel, x_root: int, y_root: int) -> None:
        offset = self.cell_px // 2
        ghost.geometry(f"+{x_root - offset}+{y_root - offset}")

    def _destroy_drag_ghost(self) -> None:
        if self.drag_state and self.drag_state.get("ghost") is not None:
            try:
                self.drag_state["ghost"].destroy()
            except tk.TclError:
                pass
            self.drag_state["ghost"] = None

    def _widget_contains_root_point(
        self, widget: tk.Widget, x_root: int, y_root: int
    ) -> tuple[int, int] | None:
        wx = widget.winfo_rootx()
        wy = widget.winfo_rooty()
        ww = widget.winfo_width()
        wh = widget.winfo_height()
        if wx <= x_root < wx + ww and wy <= y_root < wy + wh:
            return (x_root - wx, y_root - wy)
        return None

    def _on_drag_motion(self, event: tk.Event) -> None:
        if not self.drag_state:
            return
        dx = event.x_root - self.drag_state["start_x"]
        dy = event.y_root - self.drag_state["start_y"]

        if not self.drag_state["active"]:
            if dx * dx + dy * dy < DRAG_THRESHOLD_PX * DRAG_THRESHOLD_PX:
                return
            self.drag_state["active"] = True
            self.selected_piece_id = None
            self.drag_state["ghost"] = self._create_drag_ghost(
                self.drag_state["piece_id"], event.x_root, event.y_root
            )

        if self.drag_state["ghost"] is not None:
            self._position_ghost(self.drag_state["ghost"], event.x_root, event.y_root)

        board_rel = self._widget_contains_root_point(
            self.board_canvas, event.x_root, event.y_root
        )
        tray_rel = self._widget_contains_root_point(
            self.tray_canvas, event.x_root, event.y_root
        )

        new_hover_cell = (
            target_cell_from_coords(board_rel[0], board_rel[1], self.board_px, self.grid_size)
            if board_rel is not None
            else None
        )
        new_hover_tray = tray_rel is not None and new_hover_cell is None

        if new_hover_cell != self.hovered_cell or new_hover_tray != self.hovered_tray:
            self.hovered_cell = new_hover_cell
            self.hovered_tray = new_hover_tray
            self._render_all()

    def _on_drag_release(self, event: tk.Event) -> None:
        if not self.drag_state:
            return
        state = self.drag_state
        self._destroy_drag_ghost()
        self.drag_state = None
        self.hovered_cell = None
        self.hovered_tray = False

        piece_id = state["piece_id"]
        source_cell = state["source_cell"]

        if not state["active"]:
            # Click/tap behavior
            if (
                self.selected_piece_id is not None
                and self.selected_piece_id != piece_id
                and source_cell is not None
            ):
                self._place_piece_at_cell(self.selected_piece_id, source_cell)
            elif self.selected_piece_id == piece_id:
                self.selected_piece_id = None
                self._render_all()
            else:
                self.selected_piece_id = piece_id
                self._render_all()
            return

        board_rel = self._widget_contains_root_point(
            self.board_canvas, event.x_root, event.y_root
        )
        if board_rel is not None:
            target_cell = target_cell_from_coords(
                board_rel[0], board_rel[1], self.board_px, self.grid_size
            )
            if target_cell is not None:
                self._place_piece_at_cell(piece_id, target_cell)
                return

        tray_rel = self._widget_contains_root_point(
            self.tray_canvas, event.x_root, event.y_root
        )
        if tray_rel is not None:
            self._move_piece_to_tray(piece_id)
            return

        self._render_all()

    def _find_piece_cell(self, piece_id: int) -> tuple[int, int] | None:
        for cell, pid in self.board_grid.items():
            if pid == piece_id:
                return cell
        return None

    def _place_piece_at_cell(self, piece_id: int, target_cell: tuple[int, int]) -> None:
        source_cell = self._find_piece_cell(piece_id)
        if source_cell == target_cell:
            self.selected_piece_id = None
            self._render_all()
            return

        displaced_id = self.board_grid.get(target_cell)

        if source_cell is not None:
            del self.board_grid[source_cell]
        elif piece_id in self.tray_order:
            self.tray_order.remove(piece_id)

        if displaced_id is not None:
            if source_cell is not None:
                self.board_grid[source_cell] = displaced_id
            else:
                self.tray_order.append(displaced_id)

        self.board_grid[target_cell] = piece_id
        self.selected_piece_id = None
        self.moves += 1

        self._render_all()
        self._update_stats()
        self._check_victory()

    def _move_piece_to_tray(self, piece_id: int) -> None:
        source_cell = self._find_piece_cell(piece_id)
        if source_cell is None:
            self.selected_piece_id = None
            self._render_all()
            return

        del self.board_grid[source_cell]
        if piece_id not in self.tray_order:
            self.tray_order.append(piece_id)
        self.selected_piece_id = None
        self.moves += 1

        self._render_all()
        self._update_stats()

    def _check_victory(self) -> None:
        if self.solved:
            return
        if is_board_solved(self.board_grid, self.pieces_by_id, self.grid_size):
            self.solved = True
            self.selected_piece_id = None
            self._render_all()
            messagebox.showinfo(
                "Puzzle Completed",
                f"Congratulations! You solved the {self.grid_size}x{self.grid_size} puzzle in {self.moves} moves!\n\nClick OK to play again.",
                parent=self.root,
            )
            self.restart_puzzle()


def main() -> None:
    root = tk.Tk()
    PuzzleApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
