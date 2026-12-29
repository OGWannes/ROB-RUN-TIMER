"""Rob Run weed timer: a small always-on-top window (Windows).

Pick your two keys in the window that opens first.
Start key or button  start or restart the grow timer
Hide key             hide or show the window
Exit button          close the program
It pops up in green when the weed is ready.
Tick Fan / Water Pump / UV Lamp to match your grow table.
Drag to move, right-click to close.
"""
import ctypes
import json
import sys
import time
import tkinter as tk
from pathlib import Path

BASE_MINUTES = 60
BOOSTS = [("Fan", 0.12), ("Water Pump", 0.14), ("UV Lamp", 0.24)]
# Guides disagree. False: all three boosters give 40 min. True: they give 30 min.
SUBTRACT_TIME = False

# As an .exe, save next to the .exe instead of PyInstaller's temporary folder.
HERE = Path(sys.executable if getattr(sys, "frozen", False) else __file__)
OPTIONS = HERE.with_name(HERE.stem + "_boosts.json")
KEYS = HERE.with_name(HERE.stem + "_keys.json")


def choose_keys():
    """Setup window: returns [(code, name), (code, name)] for start and hide."""
    try:
        keys = json.loads(KEYS.read_text())
        assert len(keys) == 2
    except Exception:
        keys = [[0x65, "KP_5"], [0x66, "KP_6"]]
    win = tk.Tk()
    win.title("Choose your keys")
    win.configure(padx=15, pady=10)
    buttons, waiting, done = [], [None], [False]
    info = tk.Label(win, text="Click a box, then press the key you want.")
    info.grid(row=0, column=0, columnspan=2, pady=(0, 8))

    def pick(i):
        waiting[0] = i
        buttons[i].config(text="Press a key...")

    def pressed(event):
        i = waiting[0]
        if i is None:
            return None
        if event.keycode == keys[1 - i][0]:
            info.config(text="That key is already used. Press another.")
        else:
            keys[i] = [event.keycode, event.keysym]
            buttons[i].config(text=event.keysym)
            info.config(text="Click a box, then press the key you want.")
            waiting[0] = None
        return "break"

    for i, title in enumerate(["Start timer", "Hide / show"]):
        tk.Label(win, text=title).grid(row=i + 1, column=0, sticky="w")
        b = tk.Button(win, text=keys[i][1], width=16, command=lambda i=i: pick(i))
        b.grid(row=i + 1, column=1, pady=2)
        buttons.append(b)

    def confirm():
        done[0] = True
        win.destroy()

    tk.Button(win, text="Open timer", command=confirm).grid(
        row=3, column=0, columnspan=2, sticky="ew", pady=(8, 0))
    win.bind_all("<KeyPress>", pressed)
    win.mainloop()
    if not done[0]:
        sys.exit()
    try:
        KEYS.write_text(json.dumps(keys))
    except OSError:
        pass
    return keys


(START_KEY, START_NAME), (HIDE_KEY, HIDE_NAME) = choose_keys()
GREEN = "#1f9d45"
BG = "#17191d"

root = tk.Tk()
root.overrideredirect(True)
root.attributes("-topmost", True)
root.attributes("-alpha", 0.85)
root.configure(bg=BG, padx=10, pady=8)
root.geometry("+20+200")

try:
    ticked = json.loads(OPTIONS.read_text())
    assert len(ticked) == len(BOOSTS)
except Exception:
    ticked = [False] * len(BOOSTS)

switches = [tk.BooleanVar(value=v) for v in ticked]
started = None
was_down = False
hide_was_down = False
hidden = False
announced = False


def save_options():
    try:
        OPTIONS.write_text(json.dumps([v.get() for v in switches]))
    except OSError:
        pass


def grow_seconds():
    bonus = sum(b for (_, b), on in zip(BOOSTS, switches) if on.get())
    base = BASE_MINUTES * 60
    return base * (1 - bonus) if SUBTRACT_TIME else base / (1 + bonus)


def start_timer():
    global started, announced
    started = time.time()
    announced = False
    paint(BG)


def paint(colour):
    root.configure(bg=colour)
    for widget in root.winfo_children():
        if isinstance(widget, (tk.Label, tk.Checkbutton)):
            widget.configure(bg=colour)
        if isinstance(widget, tk.Checkbutton):
            widget.configure(selectcolor=colour, activebackground=colour)


def set_hidden(hide):
    global hidden
    hidden = hide
    if hide:
        root.withdraw()
    else:
        root.deiconify()
        root.attributes("-topmost", True)
        root.lift()


def mmss(seconds):
    m, s = divmod(int(seconds + 0.999), 60)
    return f"{m:02}:{s:02}"


timer = tk.Label(root, bg=BG, width=16, font=("Segoe UI", 15, "bold"))
timer.pack()
for (name, _), var in zip(BOOSTS, switches):
    tk.Checkbutton(root, text=name, variable=var, command=save_options,
                   fg="white", bg=BG, selectcolor=BG, activebackground=BG,
                   activeforeground="white", font=("Segoe UI", 10)
                   ).pack(anchor="w")
tk.Button(root, text=f"Start ({START_NAME})", command=start_timer).pack(fill="x")
tk.Button(root, text=f"Hide ({HIDE_NAME})",
          command=lambda: set_hidden(True)).pack(fill="x")
tk.Button(root, text="Exit", command=root.destroy).pack(fill="x")
tk.Label(root, text="Made by TakeN \u2665", fg="white", bg=BG,
         font=("Segoe UI", 9)).pack(pady=(4, 0))


def poll():
    """Read the hotkey while the game has focus, then update the time."""
    global was_down, hide_was_down, announced
    down = bool(ctypes.windll.user32.GetAsyncKeyState(START_KEY) & 0x8000)
    if down and not was_down:
        start_timer()
    was_down = down

    down = bool(ctypes.windll.user32.GetAsyncKeyState(HIDE_KEY) & 0x8000)
    if down and not hide_was_down:
        set_hidden(not hidden)
    hide_was_down = down

    total = grow_seconds()
    if started is None:
        timer.config(text=f"Grow {mmss(total)}", fg="white")
    else:
        left = total - (time.time() - started)
        timer.config(text=f"Left {mmss(left)}" if left > 0 else "Ready to harvest",
                     fg="white")
        if left <= 0 and not announced:
            announced = True
            paint(GREEN)
            set_hidden(False)
        elif left > 0 and announced:  # a booster was unticked after "ready"
            announced = False
            paint(BG)
    root.after(30, poll)


drag = {}
root.bind("<Button-1>", lambda e: drag.update(
    x=e.x_root - root.winfo_x(), y=e.y_root - root.winfo_y()))
root.bind("<B1-Motion>", lambda e: root.geometry(
    f"+{e.x_root - drag['x']}+{e.y_root - drag['y']}"))
root.bind("<Button-3>", lambda e: root.destroy())

poll()
root.mainloop()
