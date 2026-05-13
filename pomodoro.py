import ctypes
import sys

# ── DPI awareness: must happen before tkinter is imported ──
if sys.platform == "win32":
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)  # PerMonitorV2
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass

import tkinter as tk
from tkinter import ttk
import winsound


class PomodoroTimer:
    FOCUS_MINUTES = 25
    SHORT_BREAK_MINUTES = 5
    LONG_BREAK_MINUTES = 15
    POMODOROS_PER_CYCLE = 4

    MODE_LABELS = {
        "focus": "专注中",
        "short_break": "短休中",
        "long_break": "长休中",
    }

    MODE_COLORS = {
        "focus": "#E03131",
        "short_break": "#2F9E44",
        "long_break": "#1971C2",
    }

    def __init__(self):
        self.root = tk.Tk()
        self.root.title("番茄钟")
        self.root.configure(bg="#F1F3F5")
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        self.focus_seconds = self.FOCUS_MINUTES * 60
        self.short_break_seconds = self.SHORT_BREAK_MINUTES * 60
        self.long_break_seconds = self.LONG_BREAK_MINUTES * 60

        self.remaining = self.focus_seconds
        self.mode = "focus"
        self.state = "idle"
        self.pomodoro_count = 0
        self.after_id = None
        self.always_on_top = tk.BooleanVar(value=False)

        self._setup_styles()
        self._build_ui()
        self._refresh()

        # Size to content and center
        self.root.update_idletasks()
        w = self.root.winfo_reqwidth() + 40
        h = self.root.winfo_reqheight() + 40
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = (sw - w) // 2
        y = (sh - h) // 2
        self.root.geometry(f"{w}x{h}+{x}+{y}")
        self.root.minsize(w, h)

    def _on_close(self):
        if self.after_id:
            self.root.after_cancel(self.after_id)
        self.root.destroy()

    def _setup_styles(self):
        style = ttk.Style()
        style.theme_use("default")
        style.configure(
            "Pomodoro.Horizontal.TProgressbar",
            troughcolor="#DEE2E6",
            background="#E03131",
            thickness=8,
            borderwidth=0,
        )

    def _build_ui(self):
        main = tk.Frame(self.root, bg="#F1F3F5", padx=30, pady=30)
        main.pack(fill="both", expand=True)

        # ── Title ──
        tk.Label(
            main, text="番茄钟",
            font=("Segoe UI", 16, "bold"),
            fg="#212529", bg="#F1F3F5",
        ).pack()

        # ── Mode badge ──
        self.mode_badge = tk.Label(
            main, text="",
            font=("Segoe UI", 11, "bold"),
            fg="#FFFFFF", bg="#E03131",
            padx=24, pady=4,
        )
        self.mode_badge.pack(pady=(14, 0))

        # ── Timer ──
        self.timer_label = tk.Label(
            main, text="",
            font=("Consolas", 56, "bold"),
            fg="#212529", bg="#F1F3F5",
        )
        self.timer_label.pack(pady=(16, 10))

        # ── Progress bar ──
        self.progress = ttk.Progressbar(
            main, mode="determinate",
            style="Pomodoro.Horizontal.TProgressbar",
        )
        self.progress.pack(fill="x", pady=(0, 18))

        # ── Buttons ──
        btn_row = tk.Frame(main, bg="#F1F3F5")
        btn_row.pack()

        self.start_btn = tk.Button(
            btn_row, text="开始", command=self.start,
            font=("Segoe UI", 11, "bold"),
            fg="#FFFFFF", bg="#212529",
            activeforeground="#FFFFFF", activebackground="#495057",
            relief="flat", padx=24, pady=8,
            cursor="hand2", borderwidth=0,
        )
        self.start_btn.pack(side="left", padx=4)

        self.pause_btn = tk.Button(
            btn_row, text="暂停", command=self.pause,
            font=("Segoe UI", 11, "bold"),
            fg="#FFFFFF", bg="#868E96",
            activeforeground="#FFFFFF", activebackground="#ADB5BD",
            relief="flat", padx=24, pady=8,
            cursor="hand2", borderwidth=0,
            state="disabled",
        )
        self.pause_btn.pack(side="left", padx=4)

        self.reset_btn = tk.Button(
            btn_row, text="重置", command=self.reset,
            font=("Segoe UI", 11, "bold"),
            fg="#495057", bg="#DEE2E6",
            activeforeground="#212529", activebackground="#CED4DA",
            relief="flat", padx=24, pady=8,
            cursor="hand2", borderwidth=0,
        )
        self.reset_btn.pack(side="left", padx=4)

        # ── Pomodoro counter ──
        self.dots_label = tk.Label(
            main, text="",
            font=("Segoe UI", 14),
            fg="#E03131", bg="#F1F3F5",
        )
        self.dots_label.pack(pady=(18, 2))

        self.count_label = tk.Label(
            main, text="",
            font=("Segoe UI", 9),
            fg="#868E96", bg="#F1F3F5",
        )
        self.count_label.pack()

        # ── Bottom bar ──
        bottom = tk.Frame(main, bg="#F1F3F5")
        bottom.pack(pady=(14, 0))

        self.top_cb = tk.Checkbutton(
            bottom, text="窗口置顶", variable=self.always_on_top,
            command=self._toggle_top,
            font=("Segoe UI", 9),
            fg="#868E96", bg="#F1F3F5",
            activebackground="#F1F3F5",
            selectcolor="#F1F3F5",
            cursor="hand2",
        )
        self.top_cb.pack(side="left")

        tk.Label(
            bottom, text="  |  Space 开始/暂停  R 重置",
            font=("Segoe UI", 9),
            fg="#ADB5BD", bg="#F1F3F5",
        ).pack(side="left")

        # ── Keyboard bindings ──
        self.root.bind("<space>", lambda e: self._on_space())
        self.root.bind("<r>", lambda e: self.reset())
        self.root.bind("<R>", lambda e: self.reset())

    # ── Timer logic ──────────────────────────────────────────

    def start(self):
        if self.state in ("idle", "paused"):
            self.state = "running"
            self.start_btn.config(state="disabled")
            self.pause_btn.config(state="normal")
            self._tick()

    def pause(self):
        if self.state == "running":
            self.state = "paused"
            if self.after_id:
                self.root.after_cancel(self.after_id)
                self.after_id = None
            self.start_btn.config(state="normal", text="继续")
            self.pause_btn.config(state="disabled")

    def reset(self):
        self.state = "idle"
        if self.after_id:
            self.root.after_cancel(self.after_id)
            self.after_id = None
        self.remaining = self._duration_for(self.mode)
        self.start_btn.config(state="normal", text="开始")
        self.pause_btn.config(state="disabled")
        self._refresh()

    def _tick(self):
        if self.state != "running":
            return
        if self.remaining <= 0:
            self._finish()
            return
        self.remaining -= 1
        self._refresh()
        self.after_id = self.root.after(1000, self._tick)

    def _finish(self):
        self._alarm()
        if self.mode == "focus":
            self.pomodoro_count += 1
            if self.pomodoro_count % self.POMODOROS_PER_CYCLE == 0:
                self.mode = "long_break"
                self.remaining = self.long_break_seconds
            else:
                self.mode = "short_break"
                self.remaining = self.short_break_seconds
        else:
            self.mode = "focus"
            self.remaining = self.focus_seconds

        self.state = "idle"
        self.start_btn.config(state="normal", text="开始")
        self.pause_btn.config(state="disabled")
        self._pop_to_front()
        self._refresh()

    # ── Alerts ────────────────────────────────────────────────

    def _alarm(self):
        for _ in range(3):
            winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)

    def _pop_to_front(self):
        self.root.lift()
        self.root.focus_force()
        self.root.attributes("-topmost", True)
        self.root.after(2500, lambda: self.root.attributes(
            "-topmost", self.always_on_top.get()))

    # ── UI refresh ────────────────────────────────────────────

    def _refresh(self):
        mins, secs = divmod(self.remaining, 60)
        self.timer_label.config(text=f"{mins:02d}:{secs:02d}")

        total = self._duration_for(self.mode)
        pct = (total - self.remaining) / total * 100
        self.progress["value"] = pct

        color = self.MODE_COLORS[self.mode]
        self.mode_badge.config(
            text=self.MODE_LABELS[self.mode],
            bg=color,
        )
        style = ttk.Style()
        style.configure("Pomodoro.Horizontal.TProgressbar", background=color)

        cycle_pos = self.pomodoro_count % self.POMODOROS_PER_CYCLE
        dots = "●" * cycle_pos + "○" * (self.POMODOROS_PER_CYCLE - cycle_pos)
        self.dots_label.config(text=dots)
        self.count_label.config(text=f"已完成: {self.pomodoro_count}")

    def _duration_for(self, mode):
        return {
            "focus": self.focus_seconds,
            "short_break": self.short_break_seconds,
            "long_break": self.long_break_seconds,
        }[mode]

    # ── Misc ──────────────────────────────────────────────────

    def _toggle_top(self):
        self.root.attributes("-topmost", self.always_on_top.get())

    def _on_space(self):
        if self.state == "running":
            self.pause()
        else:
            self.start()

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    PomodoroTimer().run()
