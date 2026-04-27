"""
Schule Arena – Enhanced Interactive Brain Training Game
Improvements:
  • Responsive buttons that always fit the window
  • Animated score counter on result screen
  • Streak / combo tracking
  • Tile click-to-highlight interaction during reading
  • Pulse animation on timer when low
  • Better proportional layouts
  • Sound-like visual flash feedback
"""

import numpy as np
import threading
import time
import tkinter as tk
from tkinter import font as tkfont

# ─────────────────────────────────────────────
#  COLOR PALETTE
# ─────────────────────────────────────────────
BG          = "#0d0d1a"
PANEL       = "#13132b"
BORDER      = "#2a2a5a"
ACCENT1     = "#00e5ff"
ACCENT2     = "#ff4081"
ACCENT3     = "#ffd600"
GREEN       = "#00e676"
RED         = "#ff1744"
TEXT_MAIN   = "#e8eaf6"
TEXT_DIM    = "#7986cb"
TILE_BG     = "#1a1a3e"
TILE_HOVER  = "#2d2d6e"
TILE_BORDER = "#3949ab"
TILE_DONE   = "#1b3a2e"   # checked-off tile bg

# Base difficulty defaults (always square grids, can be overridden by custom settings)
DIFF = {
    "Easy":   {"rows": 4, "cols": 4, "time": 45, "color": GREEN,   "emoji": "🟢"},
    "Medium": {"rows": 5, "cols": 5, "time": 35, "color": ACCENT3, "emoji": "🟡"},
    "Hard":   {"rows": 6, "cols": 6, "time": 25, "color": RED,     "emoji": "🔴"},
}


# ─────────────────────────────────────────────
#  HELPER – rounded rectangle
# ─────────────────────────────────────────────
def rounded_rect(canvas, x1, y1, x2, y2, r=12, **kwargs):
    pts = [
        x1+r, y1,  x2-r, y1,
        x2,   y1,  x2,   y1+r,
        x2,   y2-r, x2,  y2,
        x2-r, y2,  x1+r, y2,
        x1,   y2,  x1,   y2-r,
        x1,   y1+r, x1,  y1,
    ]
    return canvas.create_polygon(pts, smooth=True, **kwargs)


# ─────────────────────────────────────────────
#  MAIN APPLICATION
# ─────────────────────────────────────────────
class SchuleArena:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Schule Arena")
        self.root.resizable(True, True)
        self.root.configure(bg=BG)
        self.root.minsize(680, 560)

        # state
        self._timer_running = False
        self._stop_flag     = False
        self.time_left      = 0
        self.total_time     = 0
        self.score          = 0
        self._high_score    = 0
        self._streak        = 0
        self._total_games   = 0
        self._wins          = 0
        self._custom_active  = False
        # Per-difficulty applied custom overrides: {"Easy": {"time":40,"rows":4,"cols":4}, ...}
        self._applied_custom = {}
        self.selected_diff   = tk.StringVar(value="Medium")
        self.custom_time     = tk.StringVar(value="")
        self.custom_rows     = tk.StringVar(value="")
        self.custom_cols     = tk.StringVar(value="")
        # Temp vars used while custom panel is open (before OK)
        self._tmp_time       = tk.StringVar(value="")
        self._tmp_rows       = tk.StringVar(value="")
        self._tmp_cols       = tk.StringVar(value="")

        # tile interaction state
        self._checked_tiles = set()   # (r, c) of tiles user has clicked

        self.f_title  = ("Courier", 26, "bold")
        self.f_sub    = ("Courier", 12)
        self.f_btn    = ("Courier", 12, "bold")
        self.f_tile   = ("Courier", 15, "bold")
        self.f_timer  = ("Courier", 34, "bold")
        self.f_score  = ("Courier", 17, "bold")
        self.f_label  = ("Courier", 11)
        self.f_result = ("Courier", 21, "bold")

        self.container = tk.Frame(self.root, bg=BG)
        self.container.pack(fill="both", expand=True)

        self._show_title_screen()

    # ══════════════════════════════════════════
    #  SCREEN 1 – TITLE / MENU
    # ══════════════════════════════════════════
    def _show_title_screen(self):
        self._clear()
        self.root.geometry("720x700")

        # Outer scrollable-safe frame
        frame = tk.Frame(self.container, bg=BG)
        frame.pack(fill="both", expand=True, padx=30, pady=18)

        # ── banner
        banner = tk.Canvas(frame, bg=BG, highlightthickness=0, height=110)
        banner.pack(fill="x", pady=(0, 6))
        banner.update_idletasks()

        def draw_banner(event=None):
            w = banner.winfo_width() or 660
            banner.delete("all")
            rounded_rect(banner, 4, 4, w - 4, 106, r=16, fill=PANEL, outline=ACCENT1, width=2)
            banner.create_text(w // 2, 40, text="⚡ SCHULE ARENA ⚡",
                               font=("Courier", 28, "bold"), fill=ACCENT1)
            banner.create_text(w // 2, 78, text="🧠  Brain-Training Number Reading Challenge  🧠",
                               font=("Courier", 12), fill=TEXT_DIM)

        banner.bind("<Configure>", draw_banner)
        self.root.after(50, draw_banner)

        # ── stats strip (streak / win rate)
        stats_strip = tk.Frame(frame, bg=PANEL, pady=6, padx=12)
        stats_strip.pack(fill="x", pady=(0, 8))
        win_rate = int(self._wins / max(1, self._total_games) * 100)
        tk.Label(stats_strip, text=f"🔥 Streak: {self._streak}",
                 font=("Courier", 10, "bold"), bg=PANEL, fg=ACCENT2).pack(side="left", padx=12)
        tk.Label(stats_strip, text=f"🎮 Games: {self._total_games}",
                 font=("Courier", 10), bg=PANEL, fg=TEXT_DIM).pack(side="left", padx=12)
        tk.Label(stats_strip, text=f"✅ Win Rate: {win_rate}%",
                 font=("Courier", 10), bg=PANEL, fg=GREEN).pack(side="left", padx=12)
        tk.Label(stats_strip, text=f"🏆 Best: {self._high_score}",
                 font=("Courier", 10, "bold"), bg=PANEL, fg=ACCENT3).pack(side="right", padx=12)

        # ── difficulty selector
        diff_frame = tk.Frame(frame, bg=BG)
        diff_frame.pack(pady=8, fill="x")
        tk.Label(diff_frame, text="SELECT DIFFICULTY", font=("Courier", 10, "bold"),
                 bg=BG, fg=TEXT_DIM).pack(pady=(0, 6))

        btn_row = tk.Frame(diff_frame, bg=BG)
        btn_row.pack()
        for name, cfg in DIFF.items():
            self._diff_btn(btn_row, name, cfg)

        # ── custom settings
        self._custom_open = False
        toggle_btn = tk.Button(frame, text="⚙  Custom Settings  ▾",
                               font=self.f_label, bg=PANEL, fg=TEXT_DIM,
                               activebackground=BORDER, activeforeground=ACCENT1,
                               relief="flat", bd=0, cursor="hand2",
                               command=lambda: self._toggle_custom(custom_panel, toggle_btn, btn_row))
        toggle_btn.pack(pady=(6, 2))

        custom_panel = tk.Frame(frame, bg=PANEL, padx=16, pady=10)
        self._build_custom_panel(custom_panel, btn_row)

        # ── how to play
        how = tk.Canvas(frame, bg=BG, highlightthickness=0, height=90)
        how.pack(fill="x", pady=8)

        def draw_how(event=None):
            w = how.winfo_width() or 660
            how.delete("all")
            rounded_rect(how, 4, 4, w - 4, 86, r=12, fill=PANEL, outline=BORDER, width=1)
            how.create_text(w // 2, 26, text="HOW TO PLAY",
                            font=("Courier", 10, "bold"), fill=TEXT_DIM)
            how.create_text(w // 2, 58,
                            text="①  Pick difficulty  ②  Click tiles as you read them  ③  Press 'READ IT!' when done  ④  Score = time left × 10",
                            font=("Courier", 9), fill=TEXT_MAIN, width=w - 30)

        how.bind("<Configure>", draw_how)
        self.root.after(60, draw_how)

        # ── START button (full-width, prominent)
        start_frame = tk.Frame(frame, bg=BG)
        start_frame.pack(fill="x", pady=(10, 4))
        self._make_glow_button(start_frame, "▶  START GAME", self._start_game,
                               ACCENT1, fill=True, pady=16, font=("Courier", 14, "bold"))

    def _diff_btn(self, parent, name, cfg):
        is_sel = lambda: self.selected_diff.get() == name
        c = tk.Canvas(parent, width=160, height=90, bg=BG, highlightthickness=0, cursor="hand2")
        c.pack(side="left", padx=10)

        def draw(hover=False):
            c.delete("all")
            selected  = is_sel()
            ov        = self._applied_custom.get(name, {})
            rows      = ov.get("rows", cfg["rows"])
            cols      = ov.get("cols", cfg["cols"])
            t         = ov.get("time", cfg["time"])
            has_custom = bool(ov)
            color     = cfg["color"] if selected else (BORDER if not hover else TEXT_DIM)
            bg_fill   = TILE_BG if selected else (PANEL if not hover else BORDER)
            rounded_rect(c, 2, 2, 158, 88, r=10,
                         fill=bg_fill, outline=color, width=2 if selected else 1)
            c.create_text(80, 24, text=f"{cfg['emoji']} {name}",
                          font=("Courier", 12, "bold"),
                          fill=cfg["color"] if selected else TEXT_DIM)
            c.create_text(80, 48,
                          text=f"{rows}×{cols}  |  {t}s",
                          font=("Courier", 10), fill=TEXT_DIM if not selected else TEXT_MAIN)
            if has_custom:
                c.create_text(80, 70, text="⚙ custom",
                              font=("Courier", 8), fill=ACCENT2)

        draw()
        c.bind("<Enter>",    lambda e: draw(True))
        c.bind("<Leave>",    lambda e: draw(False))
        c.bind("<Button-1>", lambda e: (self.selected_diff.set(name),
                                        self._refresh_diff_btns(parent)))
        c._draw = lambda: draw(False)
        c._name = name

    def _refresh_diff_btns(self, parent):
        for child in parent.winfo_children():
            if hasattr(child, "_draw"):
                child._draw()

    def _toggle_custom(self, panel, btn, diff_btn_row):
        self._custom_open = not self._custom_open
        if self._custom_open:
            # Pre-fill temp vars from whatever is already applied for this diff
            diff = self.selected_diff.get()
            ov   = self._applied_custom.get(diff, {})
            cfg  = DIFF[diff]
            self._tmp_time.set(str(ov.get("time", cfg["time"])))
            self._tmp_rows.set(str(ov.get("rows", cfg["rows"])))
            self._tmp_cols.set(str(ov.get("cols", cfg["cols"])))
            panel.pack(fill="x", pady=(0, 8))
            btn.config(text="⚙  Custom Settings  ▴")
        else:
            panel.pack_forget()
            btn.config(text="⚙  Custom Settings  ▾")

    def _build_custom_panel(self, panel, diff_btn_row):
        """
        Custom panel with OK / Cancel.
        OK  → saves values into _applied_custom[selected_diff] and redraws the diff buttons.
        Cancel → discards changes and collapses the panel.
        Uses _tmp_* StringVars so nothing commits until OK is pressed.
        """
        fields = [
            ("Timer (sec)", self._tmp_time),
            ("Rows",        self._tmp_rows),
            ("Columns",     self._tmp_cols),
        ]
        entries = {}
        for label, var in fields:
            row = tk.Frame(panel, bg=PANEL)
            row.pack(fill="x", pady=4)
            tk.Label(row, text=f"{label}:", font=self.f_label,
                     bg=PANEL, fg=TEXT_DIM, width=13, anchor="w").pack(side="left")
            e = tk.Entry(row, textvariable=var, font=self.f_label,
                         bg=TILE_BG, fg=TEXT_MAIN, insertbackground=ACCENT1,
                         relief="flat", bd=4, width=14)
            e.pack(side="left", padx=(4, 0))
            entries[label] = e

        # hint
        hint_var = tk.StringVar(value="Sets apply to the selected difficulty only.")
        hint_lbl = tk.Label(panel, textvariable=hint_var,
                            font=("Courier", 9), bg=PANEL, fg=TEXT_DIM)
        hint_lbl.pack(pady=(2, 6))

        # ── OK / Cancel buttons row
        btn_row = tk.Frame(panel, bg=PANEL)
        btn_row.pack(fill="x", pady=(0, 4))
        btn_row.columnconfigure(0, weight=1)
        btn_row.columnconfigure(1, weight=1)

        # --- OK ---
        ok_c = tk.Canvas(btn_row, height=36, bg=PANEL, highlightthickness=0, cursor="hand2")
        ok_c.grid(row=0, column=0, sticky="ew", padx=(0, 4))

        def draw_ok(hover=False):
            ok_c.update_idletasks()
            w = ok_c.winfo_width() or 120
            ok_c.delete("all")
            fill = GREEN if hover else PANEL
            fg   = BG    if hover else GREEN
            rounded_rect(ok_c, 2, 2, w-2, 34, r=8, fill=fill, outline=GREEN, width=2)
            ok_c.create_text(w//2, 18, text="✔  OK", font=("Courier", 11, "bold"), fill=fg)

        ok_c.bind("<Configure>", lambda e: draw_ok(False))
        ok_c.bind("<Enter>",     lambda e: draw_ok(True))
        ok_c.bind("<Leave>",     lambda e: draw_ok(False))

        def on_ok():
            diff = self.selected_diff.get()
            cfg  = DIFF[diff]

            def _int(v, default):
                try:
                    n = int(str(v).strip())
                    return n if n > 0 else default
                except Exception:
                    return default

            t = _int(self._tmp_time.get(), cfg["time"])
            r = _int(self._tmp_rows.get(), cfg["rows"])
            c = _int(self._tmp_cols.get(), cfg["cols"])

            # Save into applied_custom for this difficulty
            self._applied_custom[diff] = {"time": t, "rows": r, "cols": c}

            # Also update the live custom_* vars so _start_game picks them up
            self.custom_time.set(str(t))
            self.custom_rows.set(str(r))
            self.custom_cols.set(str(c))

            # Redraw diff buttons to show updated grid/time
            self._refresh_diff_btns(diff_btn_row)

            # Visual feedback
            hint_var.set(f"✅  Applied to {diff}: {r}×{c}, {t}s")
            hint_lbl.config(fg=GREEN)
            panel.after(1800, lambda: (
                hint_var.set("Sets apply to the selected difficulty only."),
                hint_lbl.config(fg=TEXT_DIM)
            ))

        ok_c.bind("<Button-1>", lambda e: on_ok())
        panel.after(80, lambda: draw_ok(False))

        # --- Cancel ---
        ca_c = tk.Canvas(btn_row, height=36, bg=PANEL, highlightthickness=0, cursor="hand2")
        ca_c.grid(row=0, column=1, sticky="ew", padx=(4, 0))

        def draw_ca(hover=False):
            ca_c.update_idletasks()
            w = ca_c.winfo_width() or 120
            ca_c.delete("all")
            fill = RED if hover else PANEL
            fg   = BG  if hover else RED
            rounded_rect(ca_c, 2, 2, w-2, 34, r=8, fill=fill, outline=RED, width=2)
            ca_c.create_text(w//2, 18, text="✖  Cancel", font=("Courier", 11, "bold"), fill=fg)

        ca_c.bind("<Configure>", lambda e: draw_ca(False))
        ca_c.bind("<Enter>",     lambda e: draw_ca(True))
        ca_c.bind("<Leave>",     lambda e: draw_ca(False))

        def on_cancel():
            # Restore temp vars to whatever was last applied (or default)
            diff = self.selected_diff.get()
            ov   = self._applied_custom.get(diff, {})
            cfg  = DIFF[diff]
            self._tmp_time.set(str(ov.get("time", cfg["time"])))
            self._tmp_rows.set(str(ov.get("rows", cfg["rows"])))
            self._tmp_cols.set(str(ov.get("cols", cfg["cols"])))
            hint_var.set("Sets apply to the selected difficulty only.")
            hint_lbl.config(fg=TEXT_DIM)

        ca_c.bind("<Button-1>", lambda e: on_cancel())
        panel.after(80, lambda: draw_ca(False))

    # ══════════════════════════════════════════
    #  SCREEN 2 – GAME SCREEN
    # ══════════════════════════════════════════
    def _start_game(self):
        diff_name = self.selected_diff.get()
        cfg = DIFF[diff_name]

        def _int(v, default):
            try:
                n = int(v)
                return n if n > 0 else default
            except Exception:
                return default

        # Read from applied custom overrides for this difficulty (set by OK button)
        ov = self._applied_custom.get(diff_name, {})
        rows = ov.get("rows", cfg["rows"])
        cols = ov.get("cols", cfg["cols"])
        self.total_time = ov.get("time", cfg["time"])
        self._custom_active = bool(ov)

        self.time_left      = self.total_time
        self._stop_flag     = False
        self._timer_running = False
        self._diff_color    = cfg["color"]
        self._diff_name     = diff_name
        self._checked_tiles = set()
        self._total_games  += 1

        self._numbers = np.random.choice(
            np.arange(1, rows * cols + 1), size=(rows, cols), replace=False
        )

        self._show_game_screen(rows, cols)
        self.root.after(100, self._begin_countdown)

    def _show_game_screen(self, rows, cols):
        self._clear()

        TILE_W = max(60, min(88, 640 // cols))
        TILE_H = 56
        PAD    = 8
        grid_w = cols * (TILE_W + PAD) + PAD
        grid_h = rows * (TILE_H + PAD) + PAD
        win_w  = max(700, grid_w + 80)
        win_h  = grid_h + 300
        self.root.geometry(f"{win_w}x{win_h}")

        outer = tk.Frame(self.container, bg=BG)
        outer.pack(fill="both", expand=True, padx=20, pady=14)

        # ── top bar
        top = tk.Frame(outer, bg=BG)
        top.pack(fill="x", pady=(0, 6))
        tk.Label(top, text="⚡ SCHULE ARENA", font=("Courier", 15, "bold"),
                 bg=BG, fg=ACCENT1).pack(side="left")

        # streak badge
        if self._streak > 0:
            tk.Label(top, text=f"🔥 ×{self._streak}",
                     font=("Courier", 11, "bold"), bg=BG, fg=ACCENT2).pack(side="left", padx=12)

        badge = tk.Label(top,
                         text=f" {DIFF[self._diff_name]['emoji']} {self._diff_name} ",
                         font=("Courier", 10, "bold"),
                         bg=self._diff_color, fg=BG, padx=8, pady=3)
        badge.pack(side="right")

        # Show a "Custom" tag if any custom values were applied
        if self._custom_active:
            tk.Label(top, text=" ⚙ Custom ",
                     font=("Courier", 9, "bold"),
                     bg=ACCENT2, fg=BG, padx=6, pady=3).pack(side="right", padx=(0, 6))

        # ── timer arc
        arc_size = 110
        self._arc_canvas = tk.Canvas(outer, width=arc_size, height=arc_size,
                                     bg=BG, highlightthickness=0)
        self._arc_canvas.pack(pady=(0, 4))
        self._arc_size = arc_size
        self._draw_arc(self.time_left, self.total_time)

        # ── progress bar (tiles read)
        prog_frame = tk.Frame(outer, bg=BG)
        prog_frame.pack(fill="x", pady=(0, 6))
        tk.Label(prog_frame, text="Progress:", font=("Courier", 9),
                 bg=BG, fg=TEXT_DIM).pack(side="left")
        self._progress_var = tk.StringVar(value="0 / " + str(rows * cols))
        tk.Label(prog_frame, textvariable=self._progress_var,
                 font=("Courier", 9, "bold"), bg=BG, fg=ACCENT1).pack(side="left", padx=6)
        self._prog_canvas = tk.Canvas(prog_frame, height=8, bg=BORDER, highlightthickness=0)
        self._prog_canvas.pack(side="left", fill="x", expand=True, padx=(4, 0))
        self._total_tiles = rows * cols
        self.root.after(80, self._redraw_progress_bar)

        # ── instruction
        tk.Label(outer,
                 text="📖  Click each tile as you read it — then press the button when done!",
                 font=("Courier", 9), bg=BG, fg=TEXT_DIM).pack(pady=(0, 6))

        # ── number grid (interactive tiles)
        grid_canvas = tk.Canvas(outer, width=grid_w, height=grid_h,
                                bg=BG, highlightthickness=0)
        grid_canvas.pack()
        self._grid_canvas = grid_canvas
        self._tile_items  = {}   # (r,c) → (rect_id, text_id)
        self._render_interactive_grid(grid_canvas, self._numbers, TILE_W, TILE_H, PAD)

        # ── bottom button area (two full-width buttons)
        btn_area = tk.Frame(outer, bg=BG)
        btn_area.pack(fill="x", pady=(12, 6))

        # "I've Read It!" — prominent green
        self._make_glow_button(btn_area, "✅  I'VE READ IT!",
                               self._player_done, GREEN,
                               fill=True, pady=14, font=("Courier", 13, "bold"))

        # Back to menu — smaller, secondary
        back_frame = tk.Frame(outer, bg=BG)
        back_frame.pack(fill="x")
        self._make_glow_button(back_frame, "← Back to Menu",
                               self._back_to_menu, TEXT_DIM,
                               fill=True, pady=8, font=("Courier", 10))

    def _render_interactive_grid(self, canvas, grid, tile_w, tile_h, pad):
        rows, cols = grid.shape
        hues = [ACCENT1, "#7c4dff", "#ff6d00", ACCENT3, "#00e676", "#ff4081"]

        for r in range(rows):
            for c in range(cols):
                x1 = c * (tile_w + pad) + pad
                y1 = r * (tile_h + pad) + pad
                x2 = x1 + tile_w
                y2 = y1 + tile_h
                cx = (x1 + x2) // 2
                cy = (y1 + y2) // 2
                num = int(grid[r, c])
                accent = hues[num % len(hues)]

                rect_id = rounded_rect(canvas, x1, y1, x2, y2, r=8,
                                       fill=TILE_BG, outline=accent, width=1)
                text_id = canvas.create_text(cx, cy, text=str(num),
                                             font=self.f_tile, fill=TEXT_MAIN)
                check_id = canvas.create_text(x2 - 10, y1 + 10, text="",
                                              font=("Courier", 9), fill=GREEN)
                self._tile_items[(r, c)] = (rect_id, text_id, check_id, x1, y1, x2, y2, cx, cy, accent)

                # bind click on both rect and text
                for item in (rect_id, text_id):
                    canvas.tag_bind(item, "<Button-1>",
                                    lambda e, pos=(r, c): self._toggle_tile(pos))
                    canvas.tag_bind(item, "<Enter>",
                                    lambda e, pos=(r, c): self._tile_hover(pos, True))
                    canvas.tag_bind(item, "<Leave>",
                                    lambda e, pos=(r, c): self._tile_hover(pos, False))

    def _toggle_tile(self, pos):
        if pos in self._checked_tiles:
            self._checked_tiles.discard(pos)
        else:
            self._checked_tiles.add(pos)
        self._redraw_tile(pos)
        self._redraw_progress_bar()
        n = len(self._checked_tiles)
        self._progress_var.set(f"{n} / {self._total_tiles}")

    def _tile_hover(self, pos, entering):
        if pos in self._checked_tiles:
            return  # keep checked appearance
        data = self._tile_items.get(pos)
        if not data:
            return
        rect_id, text_id, check_id, x1, y1, x2, y2, cx, cy, accent = data
        fill = TILE_HOVER if entering else TILE_BG
        self._grid_canvas.itemconfig(rect_id, fill=fill)

    def _redraw_tile(self, pos):
        data = self._tile_items.get(pos)
        if not data:
            return
        rect_id, text_id, check_id, x1, y1, x2, y2, cx, cy, accent = data
        checked = pos in self._checked_tiles
        self._grid_canvas.itemconfig(rect_id,
                                     fill=TILE_DONE if checked else TILE_BG,
                                     outline=GREEN if checked else accent,
                                     width=2 if checked else 1)
        self._grid_canvas.itemconfig(text_id,
                                     fill=GREEN if checked else TEXT_MAIN)
        self._grid_canvas.itemconfig(check_id,
                                     text="✓" if checked else "")

    def _redraw_progress_bar(self):
        c = self._prog_canvas
        c.update_idletasks()
        w = c.winfo_width()
        if w < 2:
            return
        c.delete("all")
        c.create_rectangle(0, 0, w, 8, fill=BORDER, outline="")
        frac = len(self._checked_tiles) / max(1, self._total_tiles)
        bar_w = int(w * frac)
        if bar_w > 0:
            color = GREEN if frac == 1.0 else ACCENT1
            c.create_rectangle(0, 0, bar_w, 8, fill=color, outline="")

    def _draw_arc(self, left, total):
        c = self._arc_canvas
        s = self._arc_size
        c.delete("all")
        pad = 10
        c.create_arc(pad, pad, s - pad, s - pad, start=90, extent=360,
                     style="arc", outline=BORDER, width=8)
        frac   = left / total if total > 0 else 0
        extent = 360 * frac
        color  = GREEN if frac > 0.5 else (ACCENT3 if frac > 0.25 else RED)
        if extent > 0:
            c.create_arc(pad, pad, s - pad, s - pad, start=90, extent=-extent,
                         style="arc", outline=color, width=8)
        # pulse when low
        text_color = RED if left <= 5 else color
        c.create_text(s // 2, s // 2 - 6, text=str(left),
                      font=("Courier", 24, "bold"), fill=text_color)
        c.create_text(s // 2, s // 2 + 16, text="sec", font=("Courier", 9), fill=TEXT_DIM)

        # extra pulse ring when ≤ 5s
        if left <= 5 and left > 0:
            c.create_arc(pad - 4, pad - 4, s - pad + 4, s - pad + 4,
                         start=90, extent=-extent, style="arc",
                         outline=RED, width=2, dash=(4, 4))

    def _begin_countdown(self):
        self._timer_running = True
        threading.Thread(target=self._countdown_thread, daemon=True).start()

    def _countdown_thread(self):
        while self.time_left > 0 and not self._stop_flag:
            self.root.after(0, self._draw_arc, self.time_left, self.total_time)
            time.sleep(1)
            self.time_left -= 1
        self._timer_running = False
        if not self._stop_flag:
            self.root.after(0, self._draw_arc, 0, self.total_time)
            self.root.after(50, lambda: self._show_result(success=False))

    def _player_done(self):
        if not self._timer_running and self.time_left == 0:
            return
        self._stop_flag = True
        self.score = self.time_left * 10
        prev = self._high_score
        self._high_score = max(prev, self.score)
        self._wins   += 1
        self._streak += 1
        self.root.after(120, lambda: self._show_result(success=True))

    def _back_to_menu(self):
        self._stop_flag = True
        self._streak = 0  # forfeit breaks streak
        self.root.after(150, self._show_title_screen)

    # ══════════════════════════════════════════
    #  SCREEN 3 – RESULT SCREEN
    # ══════════════════════════════════════════
    def _show_result(self, success: bool):
        self._clear()
        self.root.geometry("660x580")

        frame = tk.Frame(self.container, bg=BG)
        frame.pack(fill="both", expand=True, padx=36, pady=26)

        if success:
            headline = "🎉  CHALLENGE COMPLETE!"
            sub      = "Excellent focus! You read all numbers in time."
            color    = GREEN
        else:
            self._streak = 0
            headline = "⏰  TIME'S UP!"
            sub      = "Keep training — your brain gets sharper every round!"
            color    = RED

        # result card
        card = tk.Canvas(frame, bg=BG, highlightthickness=0, height=210)
        card.pack(fill="x", pady=(0, 14))

        def draw_card(event=None):
            w = card.winfo_width() or 590
            card.delete("all")
            rounded_rect(card, 4, 4, w - 4, 206, r=18,
                         fill=PANEL, outline=color, width=3)
            card.create_text(w // 2, 62, text=headline,
                             font=("Courier", 18, "bold"), fill=color)
            card.create_text(w // 2, 100, text=sub,
                             font=("Courier", 10), fill=TEXT_MAIN, width=w - 40)
            if success:
                card.create_text(w // 2, 148,
                                 text=f"⏱  Time remaining: {self.time_left}s   |   Score: +{self.score}",
                                 font=("Courier", 12, "bold"), fill=ACCENT3)
                card.create_text(w // 2, 180,
                                 text=f"🔥 Streak: {self._streak}",
                                 font=("Courier", 11), fill=ACCENT2)
            else:
                card.create_text(w // 2, 155, text="Score: 0",
                                 font=("Courier", 12, "bold"), fill=TEXT_DIM)

        card.bind("<Configure>", draw_card)
        self.root.after(50, draw_card)

        # ── animated score counter
        if success:
            score_frame = tk.Frame(frame, bg=BG)
            score_frame.pack(pady=(0, 10))
            self._score_display = tk.Label(score_frame, text="0",
                                           font=("Courier", 40, "bold"), bg=BG, fg=ACCENT3)
            self._score_display.pack()
            tk.Label(score_frame, text="POINTS", font=("Courier", 10),
                     bg=BG, fg=TEXT_DIM).pack()
            self._animate_score(0, self.score)

        # high score
        hs = self._high_score
        tk.Label(frame, text=f"🏆  All-Time High Score: {hs}",
                 font=("Courier", 12), bg=BG, fg=ACCENT3).pack(pady=(0, 10))

        # stats row
        tiles_checked = len(self._checked_tiles)
        total_tiles   = self._total_tiles if hasattr(self, "_total_tiles") else (self._numbers.shape[0] * self._numbers.shape[1])
        stats_row = tk.Frame(frame, bg=BG)
        stats_row.pack(pady=(0, 18))
        for label, val in [
            ("Difficulty",  self._diff_name),
            ("Grid Size",   f"{self._numbers.shape[0]}×{self._numbers.shape[1]}"),
            ("Time Limit",  f"{self.total_time}s"),
            ("Tiles Read",  f"{tiles_checked}/{total_tiles}"),
        ]:
            self._stat_pill(stats_row, label, val)

        # ── 3 equal buttons in a row
        btn_row = tk.Frame(frame, bg=BG)
        btn_row.pack(fill="x")
        btn_row.columnconfigure(0, weight=1)
        btn_row.columnconfigure(1, weight=1)
        btn_row.columnconfigure(2, weight=1)

        self._make_grid_button(btn_row, "🔁  PLAY AGAIN", self._start_game,  ACCENT1, 0)
        self._make_grid_button(btn_row, "🏠  MENU",       self._show_title_screen, TEXT_DIM, 1)
        self._make_grid_button(btn_row, "❌  EXIT",       self.root.destroy, RED,    2)

    def _animate_score(self, current, target, step=1):
        """Counts score up from 0 to target."""
        if current >= target:
            self._score_display.config(text=str(target))
            return
        increment = max(1, (target - current) // 15)
        next_val  = min(current + increment, target)
        self._score_display.config(text=str(next_val))
        self.root.after(30, lambda: self._animate_score(next_val, target))

    def _stat_pill(self, parent, label, value):
        pill = tk.Canvas(parent, width=130, height=64, bg=BG, highlightthickness=0)
        pill.pack(side="left", padx=5)
        rounded_rect(pill, 2, 2, 128, 62, r=10, fill=PANEL, outline=BORDER, width=1)
        pill.create_text(64, 22, text=label, font=("Courier", 8),  fill=TEXT_DIM)
        pill.create_text(64, 44, text=value,  font=("Courier", 12, "bold"), fill=TEXT_MAIN)

    # ══════════════════════════════════════════
    #  SHARED WIDGETS
    # ══════════════════════════════════════════
    def _make_glow_button(self, parent, text, command, color,
                          fill=False, pady=10, side=None, padx=0,
                          font=None):
        """Responsive canvas button. fill=True → stretches to parent width."""
        font = font or self.f_btn
        height = 48

        wrapper = tk.Frame(parent, bg=BG)
        if fill:
            wrapper.pack(fill="x", pady=(0, pady // 3))
        elif side:
            wrapper.pack(side=side, padx=padx)
        else:
            wrapper.pack(pady=pady)

        c = tk.Canvas(wrapper, height=height, bg=BG, highlightthickness=0, cursor="hand2")
        if fill:
            c.pack(fill="x", expand=True)
        else:
            c.pack(fill="x")

        def draw(hover=False):
            c.update_idletasks()
            w = c.winfo_width()
            if w < 4:
                w = 300
            c.delete("all")
            bg_fill = color if hover else PANEL
            fg      = BG    if hover else color
            rounded_rect(c, 2, 2, w - 2, height - 2, r=10,
                         fill=bg_fill, outline=color, width=2)
            c.create_text(w // 2, height // 2, text=text,
                          font=font, fill=fg)

        c.bind("<Configure>", lambda e: draw(False))
        c.bind("<Enter>",     lambda e: draw(True))
        c.bind("<Leave>",     lambda e: draw(False))
        c.bind("<Button-1>",  lambda e: command())
        self.root.after(60, lambda: draw(False))

    def _make_grid_button(self, parent, text, command, color, col):
        """Button placed in a grid cell for equal sizing."""
        c = tk.Canvas(parent, height=46, bg=BG, highlightthickness=0, cursor="hand2")
        c.grid(row=0, column=col, sticky="ew", padx=5, pady=4)

        def draw(hover=False):
            c.update_idletasks()
            w = c.winfo_width()
            if w < 4:
                w = 160
            c.delete("all")
            bg_fill = color if hover else PANEL
            fg      = BG    if hover else color
            rounded_rect(c, 2, 2, w - 2, 42, r=10,
                         fill=bg_fill, outline=color, width=2)
            c.create_text(w // 2, 22, text=text,
                          font=("Courier", 10, "bold"), fill=fg)

        c.bind("<Configure>", lambda e: draw(False))
        c.bind("<Enter>",     lambda e: draw(True))
        c.bind("<Leave>",     lambda e: draw(False))
        c.bind("<Button-1>",  lambda e: command())
        self.root.after(70, lambda: draw(False))

    # ══════════════════════════════════════════
    #  UTILITIES
    # ══════════════════════════════════════════
    def _clear(self):
        for w in self.container.winfo_children():
            w.destroy()


# ─────────────────────────────────────────────
#  ENTRY POINT
# ─────────────────────────────────────────────
if __name__ == "__main__":
    root = tk.Tk()
    app  = SchuleArena(root)
    root.mainloop()
