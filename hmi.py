"""Tkinter HMI for the marker production-line simulation. Run: python hmi.py"""

from __future__ import annotations

import queue
import random
import threading
import tkinter as tk
from tkinter import ttk

from prod import ProductionLine


BG = "#172332"
PANEL = "#223349"
HEADER = "#0c1825"
FG = "#e8eef5"
DIM = "#91a4b9"
GREEN = "#39c578"
RED = "#ed5965"
AMBER = "#f4b942"
ACCENT = "#55c4dd"
PART_COLORS = {
    "tip": "#ad75d4", "ink_tube": "#4e9be8", "body": "#37b77a",
    "cap": "#ed7e72", "marker": "#e4a13b",
}
PART_LABELS = {"tip": "TIP", "ink_tube": "INK TUBE", "body": "BODY", "cap": "CAP"}


class MarkerHMI(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Marker Production Line - HMI")
        self.geometry("980x700")
        self.minsize(850, 620)
        self.configure(bg=BG)
        self.events: queue.Queue = queue.Queue()
        self.stop_event: threading.Event | None = None
        self.worker: threading.Thread | None = None
        self.faulted = False
        self.count_vars = {key: tk.StringVar(value="0") for key in
                           ("tip", "ink_tube", "body", "cap", "assembled", "rejected", "shipped")}
        self.status_var = tk.StringVar(value="Idle - ready to start")
        self.target_var = tk.StringVar(value="10")
        self.stage_items: dict[str, tuple[int, int]] = {}
        self.active_stage: str | None = None
        self._build()
        self.after(60, self._poll)
        self.protocol("WM_DELETE_WINDOW", self._close)

    def _build(self) -> None:
        header = tk.Frame(self, bg=HEADER, pady=14)
        header.pack(fill="x")
        tk.Label(header, text="MARKER PRODUCTION LINE  |  OPERATOR HMI",
                 bg=HEADER, fg=ACCENT, font=("Segoe UI", 17, "bold")).pack()

        controls = tk.Frame(self, bg=BG, padx=20, pady=14)
        controls.pack(fill="x")
        tk.Label(controls, text="Production target", bg=BG, fg=DIM,
                 font=("Segoe UI", 10, "bold")).grid(row=0, column=0, sticky="w")
        tk.Spinbox(controls, from_=1, to=500, textvariable=self.target_var,
                   width=7, font=("Segoe UI", 12), justify="center").grid(row=1, column=0, padx=(0, 12), sticky="w")
        self.start_button = tk.Button(controls, text="▶  START", command=self._start,
                                      bg=GREEN, fg="#102019", activebackground="#58d98f",
                                      font=("Segoe UI", 11, "bold"), width=12, relief="flat")
        self.start_button.grid(row=1, column=1, padx=5)
        self.stop_button = tk.Button(controls, text="■  STOP", command=self._stop,
                                     bg=RED, fg="white", activebackground="#d94a56",
                                     font=("Segoe UI", 11, "bold"), width=12,
                                     relief="flat", state="disabled")
        self.stop_button.grid(row=1, column=2, padx=5)
        self.reset_button = tk.Button(controls, text="↻  RESET", command=self._reset,
                                      bg="#d6e0ea", fg="#172332", activebackground="white",
                                      font=("Segoe UI", 11, "bold"), width=12, relief="flat")
        self.reset_button.grid(row=1, column=3, padx=5)
        tk.Label(controls, textvariable=self.status_var, bg=BG, fg=AMBER,
                 font=("Segoe UI", 10, "bold")).grid(row=1, column=4, padx=18, sticky="w")

        counters = tk.Frame(self, bg=BG, padx=16)
        counters.pack(fill="x", pady=(2, 10))
        tiles = [("Tips made", "tip", PART_COLORS["tip"]),
                 ("Ink tubes made", "ink_tube", PART_COLORS["ink_tube"]),
                 ("Bodies made", "body", PART_COLORS["body"]),
                 ("Caps made", "cap", PART_COLORS["cap"]),
                 ("Assembled", "assembled", ACCENT),
                 ("Rejected", "rejected", RED),
                 ("Shipped", "shipped", GREEN)]
        for col, (label, key, color) in enumerate(tiles):
            tile = tk.Frame(counters, bg=PANEL, padx=10, pady=7)
            tile.grid(row=0, column=col, padx=4, sticky="ew")
            counters.grid_columnconfigure(col, weight=1)
            tk.Label(tile, text=label, bg=PANEL, fg=DIM, font=("Segoe UI", 8, "bold")).pack()
            tk.Label(tile, textvariable=self.count_vars[key], bg=PANEL, fg=color,
                     font=("Segoe UI", 17, "bold")).pack()

        tk.Label(self, text="LIVE PRODUCTION FLOW", bg=BG, fg=DIM,
                 font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=22, pady=(8, 4))
        self.canvas = tk.Canvas(self, bg=PANEL, height=280, highlightthickness=0)
        self.canvas.pack(fill="x", padx=18)
        self._draw_pipeline()

        log_frame = tk.Frame(self, bg=BG, padx=18, pady=12)
        log_frame.pack(fill="both", expand=True)
        tk.Label(log_frame, text="REJECTION LOG", bg=BG, fg=DIM,
                 font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(0, 5))
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("Treeview", background=PANEL, fieldbackground=PANEL,
                        foreground=FG, rowheight=23, font=("Segoe UI", 9))
        style.configure("Treeview.Heading", background=HEADER, foreground=ACCENT,
                        font=("Segoe UI", 9, "bold"), relief="flat")
        self.log = ttk.Treeview(log_frame, columns=("item", "station", "reason"),
                                show="headings", height=7)
        for col, width in (("item", 180), ("station", 190), ("reason", 520)):
            self.log.heading(col, text=col.title())
            self.log.column(col, width=width, anchor="w")
        scroll = ttk.Scrollbar(log_frame, orient="vertical", command=self.log.yview)
        self.log.configure(yscrollcommand=scroll.set)
        self.log.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

    def _draw_pipeline(self) -> None:
        c = self.canvas
        c.delete("all")
        c.update_idletasks()
        width = max(c.winfo_width(), 850)
        lane_y = {"tip": 43, "ink_tube": 94, "body": 145, "cap": 196}
        x_make, x_qc, x_bin = 72, 210, 348
        x_assm, x_fqc, x_pack, x_ship = width - 465, width - 340, width - 220, width - 85
        center = 119

        def box(cx: int, cy: int, w: int, h: int, label: str, key: str) -> None:
            r = c.create_rectangle(cx-w//2, cy-h//2, cx+w//2, cy+h//2,
                                   fill="#2a3c52", outline="#71849a", width=2)
            t = c.create_text(cx, cy, text=label, fill=FG,
                              font=("Segoe UI", 9, "bold"), justify="center")
            self.stage_items[key] = (r, t)

        def arrow(x1: int, y1: int, x2: int, y2: int) -> None:
            c.create_line(x1, y1, x2, y2, fill="#61758b", width=2, arrow=tk.LAST)

        for key, y in lane_y.items():
            label = PART_LABELS[key]
            box(x_make, y, 85, 32, f"MAKE\n{label}", f"make_{key}")
            box(x_qc, y, 62, 32, f"QC\n{label}", f"qc_{key}")
            box(x_bin, y, 62, 32, "BIN", f"bin_{key}")
            arrow(x_make+43, y, x_qc-32, y)
            arrow(x_qc+32, y, x_bin-32, y)
            arrow(x_bin+32, y, x_assm-49, center)
        box(x_assm, center, 96, 142, "ASSEMBLY", "assembly")
        box(x_fqc, center, 80, 46, "FINAL QC", "final_qc")
        box(x_pack, center, 75, 46, "PACK", "packaging")
        box(x_ship, center, 82, 142, "SHIPPED", "shipped")
        arrow(x_assm+49, center, x_fqc-41, center)
        arrow(x_fqc+41, center, x_pack-39, center)
        arrow(x_pack+39, center, x_ship-42, center)

    def _highlight(self, stage: str, part: str) -> None:
        if self.active_stage in self.stage_items:
            r, t = self.stage_items[self.active_stage]
            self.canvas.itemconfig(r, fill="#2a3c52", outline="#71849a")
            self.canvas.itemconfig(t, fill=FG)
        self.active_stage = stage
        if stage in self.stage_items:
            r, t = self.stage_items[stage]
            color = PART_COLORS.get(part, ACCENT)
            self.canvas.itemconfig(r, fill=color, outline=color)
            self.canvas.itemconfig(t, fill="#14202b")

    def _start(self) -> None:
        if self.worker and self.worker.is_alive():
            return
        if self.faulted:
            self.status_var.set("Faulted - press RESET before restarting")
            return
        try:
            target = int(self.target_var.get())
            if target < 1:
                raise ValueError
        except ValueError:
            self.status_var.set("Enter a target greater than zero")
            return
        self._reset(clear_log=True)
        random.seed(42)
        self.stop_event = threading.Event()
        line = ProductionLine(self.events.put, self.stop_event, step_delay=0.28)
        self.worker = threading.Thread(target=self._run_line, args=(line, target), daemon=True)
        self.worker.start()
        self.start_button.config(state="disabled")
        self.stop_button.config(state="normal")

    def _stop(self) -> None:
        if self.stop_event:
            self.stop_event.set()
        self.stop_button.config(state="disabled")

    def _run_line(self, line: ProductionLine, target: int) -> None:
        try:
            line.run_until_stopped(target)
        except Exception as exc:
            self.events.put({"type": "fault", "message": f"Machine fault: {exc}"})
            self.events.put({"type": "stopped"})

    def _reset(self, clear_log: bool = True) -> None:
        if self.stop_event and self.worker and self.worker.is_alive():
            self.stop_event.set()
            self.after(100, lambda: self._reset(clear_log))
            return
        for var in self.count_vars.values():
            var.set("0")
        self.status_var.set("Idle - ready to start")
        self.faulted = False
        while True:
            try:
                self.events.get_nowait()
            except queue.Empty:
                break
        if clear_log:
            self.log.delete(*self.log.get_children())
        self.active_stage = None
        for r, t in self.stage_items.values():
            self.canvas.itemconfig(r, fill="#2a3c52", outline="#71849a")
            self.canvas.itemconfig(t, fill=FG)
        self.start_button.config(state="normal")
        self.stop_button.config(state="disabled")

    def _poll(self) -> None:
        try:
            while True:
                event = self.events.get_nowait()
                kind = event["type"]
                if kind == "stage":
                    self._highlight(event["stage"], event["component"])
                elif kind == "rejected":
                    self.log.insert("", "end", values=(event["item"], event["station"], event["reason"]))
                    self.log.yview_moveto(1.0)
                elif kind == "status":
                    self.status_var.set(event["message"])
                elif kind == "fault":
                    self.faulted = True
                    self.status_var.set(f"FAULTED - {event['message']}")
                    self.log.insert("", "end", values=("Machine", "Fault", event["message"]))
                    self.log.yview_moveto(1.0)
                if "counts" in event:
                    counts = event["counts"]
                    for part, count in counts["made"].items():
                        self.count_vars[part].set(str(count))
                    for key in ("assembled", "rejected", "shipped"):
                        self.count_vars[key].set(str(counts[key]))
                if kind == "stopped":
                    self.start_button.config(state="disabled" if self.faulted else "normal")
                    self.stop_button.config(state="disabled")
        except queue.Empty:
            pass
        self.after(60, self._poll)

    def _close(self) -> None:
        if self.stop_event:
            self.stop_event.set()
        self.destroy()


if __name__ == "__main__":
    MarkerHMI().mainloop()
