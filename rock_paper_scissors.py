import json
import random
import threading
from collections import Counter, defaultdict
from pathlib import Path
import tkinter as tk
from tkinter import messagebox

try:
    import winsound          # Windows only; other systems fall back to a bell
except ImportError:
    winsound = None

# ---------------------------------------------------------------------
#  Game data
# ---------------------------------------------------------------------
CHOICES = ["Rock", "Paper", "Scissors"]
EMOJI = {"Rock": "✊", "Paper": "✋", "Scissors": "✌", None: "❔"}
BEATS = {"Rock": "Scissors", "Paper": "Rock", "Scissors": "Paper"}      # key beats value
COUNTER = {"Rock": "Paper", "Paper": "Scissors", "Scissors": "Rock"}    # value beats key
MODES = {
    "Normal":    ("🎲", "The computer picks\ncompletely at random."),
    "Adaptive":  ("🧠", "The computer learns your\nhabits and fights back."),
    "2 Players": ("👥", "Challenge a friend on\nthe same keyboard."),
}
TIME_LIMIT = 5.0                 # seconds per move in Timer Challenge
STATS_FILE = Path(__file__).with_name("rps_stats.json")

ACHIEVEMENTS = [
    # key,            icon, title,               description
    ("first_win",     "🥇", "First Victory",     "Win your first match"),
    ("hat_trick",     "🎩", "Hat Trick",         "Win 3 rounds in a row"),
    ("on_fire",       "🔥", "On Fire",           "Win 5 rounds in a row"),
    ("flawless",      "💎", "Flawless",          "Win a match without losing a round"),
    ("mind_beater",   "🧠", "Mind Beater",       "Beat the Adaptive AI in a match"),
    ("unpredictable", "🎭", "Unpredictable",     "Keep the AI's accuracy under 34% (5+ guesses)"),
    ("lightning",     "⚡", "Lightning Reflexes", "Win a Timer Challenge match"),
    ("veteran",       "🎖", "Veteran",           "Play 10 matches"),
]

# ---------------------------------------------------------------------
#  Colours and fonts
# ---------------------------------------------------------------------
BG = "#1a1b2e"
CARD = "#262842"
CARD_2 = "#30335a"
TEXT = "#f2f2f7"
MUTED = "#9d9fbf"
ACCENT = "#7c6cf0"
ADAPT = "#e0647a"
DUO = "#2bb5a0"
GOLD = "#ffc94a"
WIN = "#4caf50"
LOSE = "#ef5350"
DRAW = "#ffb300"
MODE_COLOUR = {"Normal": ACCENT, "Adaptive": ADAPT, "2 Players": DUO}
CONFETTI = [ACCENT, ADAPT, DUO, GOLD, WIN, "#4fc3f7", "#ff8a65"]

FONT = "Segoe UI"
EMOJI_FONT = "Segoe UI Emoji"
S = 1.0                          # UI scale factor, set from the screen size at start-up

TUNES = {                        # (frequency Hz, duration ms)
    "click":   [(900, 30)],
    "tick":    [(700, 40)],
    "win":     [(660, 90), (880, 140)],
    "lose":    [(420, 140), (300, 200)],
    "draw":    [(520, 120)],
    "victory": [(523, 110), (659, 110), (784, 110), (1047, 280)],
    "defeat":  [(392, 200), (330, 200), (262, 350)],
    "unlock":  [(988, 90), (1319, 160)],
}


def f(size, weight="normal", family=FONT):
    """Font scaled to the screen."""
    return (family, max(8, int(size * S)), weight)


def px(value):
    """Pixel size scaled to the screen."""
    return int(value * S)


def lighten(colour, amount=0.15):
    r, g, b = (int(colour[i:i + 2], 16) for i in (1, 3, 5))
    r, g, b = (int(c + (255 - c) * amount) for c in (r, g, b))
    return f"#{r:02x}{g:02x}{b:02x}"


def make_button(parent, text, command, bg=ACCENT, fg="white", size=12, weight="bold", **kw):
    """Flat button with a hover effect."""
    btn = tk.Button(parent, text=text, command=command, bg=bg, fg=fg, font=f(size, weight),
                    activebackground=lighten(bg, 0.25), activeforeground=fg, relief="flat",
                    bd=0, cursor="hand2", **kw)
    btn.base_bg = bg
    btn.bind("<Enter>", lambda e: btn["state"] != "disabled" and btn.config(bg=lighten(btn.base_bg)))
    btn.bind("<Leave>", lambda e: btn.config(bg=btn.base_bg))
    return btn


def decide_winner(p1, p2):
    """Return 'win', 'lose' or 'draw' from player 1's point of view."""
    if p1 == p2:
        return "draw"
    return "win" if BEATS[p1] == p2 else "lose"


# =====================================================================
#  Computer opponents
# =====================================================================
class RandomAI:
    """Normal mode: every move is random."""

    def choose(self):
        return random.choice(CHOICES), None        # (move, predicted player move)

    def learn(self, player_move):
        pass


class AdaptiveAI:
    """
    Adaptive mode: predicts the player's next move and plays its counter.
    Patterns are checked in this order:
      1. what the player did after their last TWO moves
      2. what the player did after their last move
      3. the player's overall favourite move
    10% of moves are random so the AI is not completely predictable.
    """

    def __init__(self):
        self.history = []
        self.freq = Counter()
        self.after_one = defaultdict(Counter)
        self.after_two = defaultdict(Counter)

    def predict(self):
        h = self.history
        if len(h) >= 2:
            seen = self.after_two[(h[-2], h[-1])]
            if sum(seen.values()) >= 2:
                return seen.most_common(1)[0][0]
        if len(h) >= 1:
            seen = self.after_one[h[-1]]
            if sum(seen.values()) >= 2:
                return seen.most_common(1)[0][0]
        if len(h) >= 3:
            return self.freq.most_common(1)[0][0]
        return None

    def choose(self):
        guess = self.predict()
        if guess is None or random.random() < 0.10:
            return random.choice(CHOICES), guess
        return COUNTER[guess], guess

    def learn(self, player_move):
        h = self.history
        if h:
            self.after_one[h[-1]][player_move] += 1
        if len(h) >= 2:
            self.after_two[(h[-2], h[-1])][player_move] += 1
        self.freq[player_move] += 1
        h.append(player_move)


# =====================================================================
#  Saved statistics
# =====================================================================
class StatsStore:
    DEFAULT = {"games": 0, "wins": 0, "losses": 0, "rounds_won": 0, "rounds_lost": 0,
               "rounds_drawn": 0, "best_streak": 0, "adaptive_wins": 0,
               "moves": {"Rock": 0, "Paper": 0, "Scissors": 0}, "achievements": []}

    def __init__(self):
        try:
            self.data = json.loads(STATS_FILE.read_text(encoding="utf-8"))
            if not isinstance(self.data, dict):
                self.data = {}
        except (OSError, ValueError):
            self.data = {}

    def player(self, name):
        p = self.data.setdefault(name, {})
        for key, value in self.DEFAULT.items():
            if key not in p:
                p[key] = value.copy() if isinstance(value, (dict, list)) else value
        return p

    def save(self):
        try:
            STATS_FILE.write_text(json.dumps(self.data, indent=2), encoding="utf-8")
        except OSError:
            pass

    def reset(self):
        self.data = {}
        self.save()

    def leaderboard(self):
        rows = [(name, self.player(name)) for name in self.data]
        rows = [r for r in rows if r[1]["games"] > 0]
        rows.sort(key=lambda r: (r[1]["wins"], r[1]["wins"] / r[1]["games"]), reverse=True)
        return rows


# =====================================================================
#  Main window: holds the screens and switches between them
# =====================================================================
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        global S
        S = min(self.winfo_screenheight() / 900, self.winfo_screenwidth() / 1440)
        S = max(0.75, min(1.6, S))

        self.title("Rock Paper Scissors")
        self.configure(bg=BG)
        self.maximize()
        self.bind("<F11>", lambda e: self.attributes("-fullscreen", not self.attributes("-fullscreen")))
        self.bind("<Escape>", lambda e: self.attributes("-fullscreen", False))

        self.muted = False
        self.stats = StatsStore()

        container = tk.Frame(self, bg=BG)
        container.pack(fill="both", expand=True)
        container.rowconfigure(0, weight=1)
        container.columnconfigure(0, weight=1)

        self.home = HomeScreen(container, self)
        self.game = GameScreen(container, self)
        self.stats_screen = StatsScreen(container, self)
        for screen in (self.home, self.game, self.stats_screen):
            screen.grid(row=0, column=0, sticky="nsew")
        self.show_home()

    def maximize(self):
        try:
            self.state("zoomed")                      # Windows / macOS
        except tk.TclError:
            try:
                self.attributes("-zoomed", True)      # Linux
            except tk.TclError:
                self.geometry(f"{self.winfo_screenwidth()}x{self.winfo_screenheight()}+0+0")

    # ---------- navigation ----------
    def show_home(self):
        self.game.unbind_keys()
        self.home.tkraise()
        self.home.name1.focus_set()

    def show_stats(self):
        self.game.unbind_keys()
        self.stats_screen.refresh(self.home.player1_name())
        self.stats_screen.tkraise()

    def start_game(self, **settings):
        self.game.setup(**settings)
        self.game.tkraise()
        self.game.focus_set()
        self.game.bind_keys()

    # ---------- sound ----------
    def sound(self, kind):
        if self.muted:
            return
        if winsound:
            notes = TUNES[kind]
            threading.Thread(target=lambda: [winsound.Beep(fq, d) for fq, d in notes],
                             daemon=True).start()
        elif kind in ("victory", "defeat", "unlock"):
            self.bell()


# =====================================================================
#  Screen 1: Home
# =====================================================================
class HomeScreen(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=BG)
        self.app = app
        self.mode = tk.StringVar(value="Normal")
        self.best_of = tk.IntVar(value=5)
        self.timed = tk.BooleanVar(value=False)
        self.fast = tk.BooleanVar(value=False)
        self.cards = {}

        inner = tk.Frame(self, bg=BG)
        inner.place(relx=0.5, rely=0.5, anchor="center")

        # Title
        self.title_hands = tk.Label(inner, text="✊   ✋   ✌", font=f(54, family=EMOJI_FONT), bg=BG, fg=TEXT)
        self.title_hands.pack()
        tk.Label(inner, text="ROCK  PAPER  SCISSORS", font=f(40, "bold"), bg=BG, fg=TEXT).pack()
        tk.Label(inner, text="Can you outsmart the computer?", font=f(14), bg=BG, fg=MUTED).pack(pady=(0, px(26)))

        # Player names
        names = tk.Frame(inner, bg=BG)
        names.pack(pady=(0, px(18)))
        self.name1 = self.name_entry(names, "Player 1 name", "Player 1", 0)
        self.name2_widgets = []
        self.name2 = self.name_entry(names, "Player 2 name", "Player 2", 1, store=self.name2_widgets)

        # Mode cards
        self.section(inner, "CHOOSE A MODE")
        cards = tk.Frame(inner, bg=BG)
        cards.pack(pady=(px(8), px(18)))
        for col, mode in enumerate(MODES):
            self.mode_card(cards, mode, col)

        # Match length
        self.section(inner, "MATCH LENGTH")
        lengths = tk.Frame(inner, bg=BG)
        lengths.pack(pady=(px(8), px(18)))
        for n in (3, 5, 7, 9):
            tk.Radiobutton(lengths, text=f"Best of {n}", variable=self.best_of, value=n,
                           indicatoron=False, width=10, font=f(12), bg=CARD, fg=TEXT,
                           selectcolor=ACCENT, activebackground=CARD_2, activeforeground=TEXT,
                           relief="flat", bd=0, pady=px(8), cursor="hand2").pack(side="left", padx=px(5))

        # Options
        self.section(inner, "OPTIONS")
        opts = tk.Frame(inner, bg=BG)
        opts.pack(pady=(px(8), px(4)))
        self.timed_box = self.option(opts, "⏱  Timer Challenge (5 sec per move)", self.timed)
        self.option(opts, "⚡  Quick reveal (skip countdown)", self.fast)

        # Buttons
        make_button(inner, "▶   START GAME", self.start, size=18, width=20, pady=px(10)).pack(pady=(px(24), px(12)))
        bottom = tk.Frame(inner, bg=BG)
        bottom.pack()
        for label, cmd in (("📊  Stats & Achievements", app.show_stats),
                           ("❓  How to Play", self.how_to_play),
                           ("✖  Quit", app.destroy)):
            make_button(bottom, label, cmd, bg=CARD, size=12, weight="normal",
                        padx=px(14), pady=px(6)).pack(side="left", padx=px(6))
        tk.Label(inner, text="F11 = fullscreen   •   Esc = exit fullscreen", font=f(10),
                 bg=BG, fg=MUTED).pack(pady=(px(16), 0))

        self.select_mode("Normal")
        self.animate_title(0)

    # ---------- widgets ----------
    def section(self, parent, text):
        tk.Label(parent, text=text, font=f(10, "bold"), bg=BG, fg=MUTED).pack()

    def name_entry(self, parent, label, default, col, store=None):
        lbl = tk.Label(parent, text=label, font=f(10), bg=BG, fg=MUTED)
        lbl.grid(row=0, column=col, padx=px(12))
        entry = tk.Entry(parent, font=f(14), width=16, justify="center", bg=CARD, fg=TEXT,
                         insertbackground=TEXT, relief="flat", highlightthickness=2,
                         highlightbackground=CARD_2, highlightcolor=ACCENT)
        entry.insert(0, default)
        entry.grid(row=1, column=col, padx=px(12), ipady=px(6))
        entry.bind("<Return>", lambda e: self.start())
        if store is not None:
            store.extend([lbl, entry])
        return entry

    def mode_card(self, parent, mode, col):
        icon, desc = MODES[mode]
        colour = MODE_COLOUR[mode]
        card = tk.Frame(parent, bg=CARD, padx=px(22), pady=px(16), cursor="hand2",
                        highlightthickness=px(3), highlightbackground=CARD)
        card.grid(row=0, column=col, padx=px(10))
        widgets = [tk.Label(card, text=icon, font=f(34, family=EMOJI_FONT), bg=CARD, fg=TEXT),
                   tk.Label(card, text=mode, font=f(15, "bold"), bg=CARD, fg=colour),
                   tk.Label(card, text=desc, font=f(10), bg=CARD, fg=MUTED, justify="center")]
        for w in widgets:
            w.pack()
        for w in [card] + widgets:
            w.bind("<Button-1>", lambda e, m=mode: self.select_mode(m))
            w.bind("<Enter>", lambda e, m=mode: self.hover_card(m, True))
            w.bind("<Leave>", lambda e, m=mode: self.hover_card(m, False))
        self.cards[mode] = (card, widgets)

    def option(self, parent, text, var):
        box = tk.Checkbutton(parent, text=text, variable=var, font=f(12), bg=BG, fg=TEXT,
                             selectcolor=CARD, activebackground=BG, activeforeground=TEXT,
                             cursor="hand2")
        box.pack(side="left", padx=px(12))
        return box

    def hover_card(self, mode, inside):
        card, widgets = self.cards[mode]
        colour = CARD_2 if inside else CARD
        for w in [card] + widgets:
            w.config(bg=colour)

    def select_mode(self, mode):
        self.mode.set(mode)
        for name, (card, _) in self.cards.items():
            card.config(highlightbackground=MODE_COLOUR[name] if name == mode else CARD)
        two = mode == "2 Players"
        for w in self.name2_widgets:
            w.grid() if two else w.grid_remove()
        # Timer challenge only applies when playing the computer
        self.timed_box.config(state="disabled" if two else "normal")

    def animate_title(self, step):
        """Hands on the home screen take turns bouncing."""
        frames = ["✊   ✋   ✌", "✋   ✌   ✊", "✌   ✊   ✋"]
        self.title_hands.config(text=frames[step % 3])
        self.after(900, self.animate_title, step + 1)

    # ---------- actions ----------
    def player1_name(self):
        return self.name1.get().strip()[:14] or "Player 1"

    def start(self):
        mode = self.mode.get()
        p1 = self.player1_name()
        if mode == "2 Players":
            p2 = self.name2.get().strip()[:14] or "Player 2"
            if p2 == p1:
                p2 += " (2)"
        else:
            p2 = "Computer"
        self.app.start_game(mode=mode, best_of=self.best_of.get(), p1=p1, p2=p2,
                            timed=self.timed.get() and mode != "2 Players", fast=self.fast.get())

    def how_to_play(self):
        messagebox.showinfo(
            "How to Play",
            "RULES\nRock beats Scissors  •  Scissors beats Paper  •  Paper beats Rock\n"
            "Win the majority of rounds to win the match.\n\n"
            "MODES\nNormal: the computer plays randomly.\n"
            "Adaptive: the computer studies your moves and predicts your next one. Stay unpredictable!\n"
            "2 Players: both players press their keys secretly; moves are revealed together.\n\n"
            "OPTIONS\nTimer Challenge: you have 5 seconds per move or you lose the round.\n"
            "Quick reveal: skip the countdown animation.\n\n"
            "KEYS\n1 player: R / P / S  (or 1 / 2 / 3)\n"
            "2 players: Player 1 = A / S / D,  Player 2 = J / K / L\n"
            "H = Home,  M = Mute,  F11 = Fullscreen")


# =====================================================================
#  Screen 2: Game
# =====================================================================
class GameScreen(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=BG)
        self.app = app
        self.mode, self.best_of, self.timed, self.fast = "Normal", 5, False, False
        self.p1, self.p2 = "Player 1", "Computer"
        self.jobs = []
        self.timer_job = None
        self.overlay = None
        self.toast_queue = []
        self.toast_showing = False
        self.bound = []
        self.build_ui()

    # ----------------------------------------------------------------
    #  Layout
    # ----------------------------------------------------------------
    def build_ui(self):
        # Top bar
        top = tk.Frame(self, bg=BG)
        top.pack(fill="x", padx=px(24), pady=(px(16), 0))
        make_button(top, "←  Home", self.go_home, bg=CARD, size=12, weight="normal",
                    padx=px(14), pady=px(5)).pack(side="left")
        self.sound_btn = make_button(top, "🔊  Sound on", self.toggle_sound, bg=CARD, size=12,
                                     weight="normal", padx=px(14), pady=px(5))
        self.sound_btn.pack(side="right")
        self.mode_lbl = tk.Label(top, text="", font=f(18, "bold"), bg=BG, fg=ACCENT)
        self.mode_lbl.pack(side="left", expand=True)

        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True, padx=px(24), pady=px(18))
        body.columnconfigure(0, weight=3)
        body.columnconfigure(1, weight=1)
        body.rowconfigure(0, weight=1)

        main = tk.Frame(body, bg=BG)
        main.grid(row=0, column=0, sticky="nsew")
        side = tk.Frame(body, bg=CARD, padx=px(22), pady=px(22))
        side.grid(row=0, column=1, sticky="nsew", padx=(px(20), 0))

        self.build_main(main)
        self.build_side(side)

        # Achievement toast (hidden until needed)
        self.toast = tk.Label(self, text="", font=f(15, "bold"), bg=GOLD, fg=BG,
                              padx=px(24), pady=px(10))

    def build_main(self, main):
        inner = tk.Frame(main, bg=BG)
        inner.place(relx=0.5, rely=0.5, anchor="center")

        self.round_lbl = tk.Label(inner, text="", font=f(13), bg=BG, fg=MUTED)
        self.round_lbl.pack(pady=(0, px(10)))

        # Scoreboard
        board = tk.Frame(inner, bg=CARD, padx=px(30), pady=px(12))
        board.pack(fill="x")
        self.p1_title, self.p1_score = self.score_box(board, 0)
        _, self.draw_score = self.score_box(board, 1, "Draws")
        self.p2_title, self.p2_score = self.score_box(board, 2)
        for i in range(3):
            board.columnconfigure(i, weight=1, minsize=px(170))

        # Arena: fixed-size area so the shaking animation doesn't move the layout
        self.arena = tk.Frame(inner, bg=BG, width=px(640), height=px(250))
        self.arena.pack(pady=px(10))
        hand_font = f(100, family=EMOJI_FONT)
        self.hand1 = tk.Label(self.arena, text=EMOJI[None], font=hand_font, bg=BG, fg=TEXT)
        self.hand2 = tk.Label(self.arena, text=EMOJI[None], font=hand_font, bg=BG, fg=TEXT)
        self.hand1.place(relx=0.2, rely=0.42, anchor="center")
        self.hand2.place(relx=0.8, rely=0.42, anchor="center")
        tk.Label(self.arena, text="VS", font=f(26, "bold"), bg=BG, fg=MUTED).place(
            relx=0.5, rely=0.42, anchor="center")
        self.cap1 = tk.Label(self.arena, text="", font=f(13), bg=BG, fg=MUTED)
        self.cap2 = tk.Label(self.arena, text="", font=f(13), bg=BG, fg=MUTED)
        self.cap1.place(relx=0.2, rely=0.92, anchor="center")
        self.cap2.place(relx=0.8, rely=0.92, anchor="center")

        self.result_lbl = tk.Label(inner, text="", font=f(24, "bold"), bg=BG, fg=TEXT)
        self.result_lbl.pack()
        self.insight_lbl = tk.Label(inner, text="", font=f(13, "italic"), bg=BG, fg=ADAPT)
        self.insight_lbl.pack(pady=(px(4), px(10)))

        # Timer bar
        timer_row = tk.Frame(inner, bg=BG, height=px(30))
        timer_row.pack(pady=(0, px(14)))
        self.timer_w, self.timer_h = px(420), px(14)
        self.timer_cv = tk.Canvas(timer_row, width=self.timer_w, height=self.timer_h,
                                  bg=BG, highlightthickness=0)
        self.timer_cv.pack(side="left")
        self.timer_bg = self.timer_cv.create_rectangle(0, 0, self.timer_w, self.timer_h, fill=BG, width=0)
        self.timer_bar = self.timer_cv.create_rectangle(0, 0, 0, self.timer_h, fill=WIN, width=0)
        self.timer_lbl = tk.Label(timer_row, text="", font=f(12, "bold"), bg=BG, fg=TEXT, width=7)
        self.timer_lbl.pack(side="left", padx=px(10))

        # Controls: buttons (1 player) or key guide (2 players)
        self.controls = tk.Frame(inner, bg=BG)
        self.controls.pack()
        self.buttons_frame = tk.Frame(self.controls, bg=BG)
        self.choice_buttons = []
        for i, choice in enumerate(CHOICES):
            btn = make_button(self.buttons_frame, f"{EMOJI[choice]}\n{choice}",
                              lambda c=choice: self.play(c), size=18, width=9, height=3)
            btn.pack(side="left", padx=px(10))
            tk.Label(self.buttons_frame, text="", bg=BG)  # spacer keeps packing simple
            self.choice_buttons.append(btn)
        self.keys_hint = tk.Label(self.buttons_frame, text="Keys: R / P / S  or  1 / 2 / 3",
                                  font=f(10), bg=BG, fg=MUTED)

        self.duo_frame = tk.Frame(self.controls, bg=BG)
        self.duo_lbl1 = tk.Label(self.duo_frame, text="", font=f(15, "bold"), bg=CARD, fg=TEXT,
                                 padx=px(24), pady=px(16), width=24)
        self.duo_lbl2 = tk.Label(self.duo_frame, text="", font=f(15, "bold"), bg=CARD, fg=TEXT,
                                 padx=px(24), pady=px(16), width=24)
        self.duo_lbl1.pack(side="left", padx=px(10))
        self.duo_lbl2.pack(side="left", padx=px(10))

        make_button(inner, "↻  Restart Match", self.reset, bg=CARD, size=11, weight="normal",
                    padx=px(14), pady=px(5)).pack(pady=(px(20), 0))

    def build_side(self, side):
        tk.Label(side, text="MATCH STATS", font=f(12, "bold"), bg=CARD, fg=MUTED).pack(anchor="w")

        self.streak_lbl = tk.Label(side, text="🔥 0", font=f(34, "bold"), bg=CARD, fg=GOLD)
        self.streak_lbl.pack(anchor="w", pady=(px(10), 0))
        self.streak_cap = tk.Label(side, text="Win streak", font=f(11), bg=CARD, fg=MUTED)
        self.streak_cap.pack(anchor="w")
        self.best_lbl = tk.Label(side, text="", font=f(11), bg=CARD, fg=TEXT)
        self.best_lbl.pack(anchor="w", pady=(px(4), px(16)))

        tk.Label(side, text="MOVES PLAYED", font=f(11, "bold"), bg=CARD, fg=MUTED).pack(anchor="w")
        self.moves_w, self.moves_h = px(280), px(170)
        self.moves_cv = tk.Canvas(side, width=self.moves_w, height=self.moves_h, bg=CARD,
                                  highlightthickness=0)
        self.moves_cv.pack(anchor="w", pady=(px(6), px(16)))

        tk.Label(side, text="ROUND HISTORY", font=f(11, "bold"), bg=CARD, fg=MUTED).pack(anchor="w")
        self.hist_w, self.hist_h = px(280), px(90)
        self.hist_cv = tk.Canvas(side, width=self.hist_w, height=self.hist_h, bg=CARD,
                                 highlightthickness=0)
        self.hist_cv.pack(anchor="w", pady=(px(6), px(16)))

        self.brain_title = tk.Label(side, text="🧠 AI BRAIN", font=f(11, "bold"), bg=CARD, fg=ADAPT)
        self.brain_lbl = tk.Label(side, text="", font=f(11), bg=CARD, fg=TEXT, justify="left",
                                  wraplength=px(280))
        self.brain_title.pack(anchor="w")
        self.brain_lbl.pack(anchor="w", pady=(px(4), 0))

        tk.Label(side, text="H = Home   •   M = Mute   •   F11 = Fullscreen", font=f(9),
                 bg=CARD, fg=MUTED).pack(side="bottom", anchor="w")

    def score_box(self, parent, col, title=""):
        t = tk.Label(parent, text=title, font=f(12), bg=CARD, fg=MUTED)
        t.grid(row=0, column=col)
        v = tk.Label(parent, text="0", font=f(34, "bold"), bg=CARD, fg=TEXT)
        v.grid(row=1, column=col)
        return t, v

    # ----------------------------------------------------------------
    #  Setup / navigation
    # ----------------------------------------------------------------
    def setup(self, mode, best_of, p1, p2, timed, fast):
        self.mode, self.best_of, self.p1, self.p2 = mode, best_of, p1, p2
        self.timed, self.fast = timed, fast
        colour = MODE_COLOUR[mode]
        extra = "   •   ⏱ Timer Challenge" if timed else ""
        self.mode_lbl.config(text=f"{MODES[mode][0]}  {mode} Mode{extra}", fg=colour)
        self.p1_title.config(text=p1)
        self.p2_title.config(text=p2)
        self.cap1.config(text=p1)
        self.cap2.config(text=p2)
        for btn in self.choice_buttons:
            btn.base_bg = colour
            btn.config(bg=colour, activebackground=lighten(colour, 0.25))

        two = mode == "2 Players"
        self.buttons_frame.pack_forget()
        self.duo_frame.pack_forget()
        if two:
            self.duo_frame.pack()
        else:
            self.buttons_frame.pack()
            self.keys_hint.pack(side="bottom", pady=(px(8), 0))
        if mode == "Adaptive":
            self.brain_title.pack(anchor="w")
            self.brain_lbl.pack(anchor="w", pady=(px(4), 0))
        else:
            self.brain_title.pack_forget()
            self.brain_lbl.pack_forget()
        self.reset()

    def reset(self):
        self.cleanup()
        self.ai = AdaptiveAI() if self.mode == "Adaptive" else RandomAI()
        self.score1 = self.score2 = self.draws = 0
        self.round_no = 0
        self.history = []
        self.moves1, self.moves2 = Counter(), Counter()
        self.streak_owner, self.streak = 0, 0
        self.best_streak = 0                    # best streak for player 1 this match
        self.ai_correct = self.ai_guesses = 0
        self.c1 = self.c2 = None
        self.busy = False
        self.match_done = False

        self.hand1.config(text=EMOJI[None])
        self.hand2.config(text=EMOJI[None])
        if self.mode == "2 Players":
            self.result_lbl.config(text="Both players choose a move!", fg=TEXT)
            self.insight_lbl.config(text="Moves stay secret until both players have chosen.", fg=DUO)
        else:
            self.result_lbl.config(text="Make your move!", fg=TEXT)
            self.insight_lbl.config(
                text="The computer is watching your moves..." if self.mode == "Adaptive" else "",
                fg=ADAPT)
        self.update_duo_labels()
        self.set_buttons("normal")
        self.draw_timer(1.0 if self.timed else None)
        self.refresh()
        if self.timed:
            self.schedule(900, self.start_timer)

    def cleanup(self):
        """Cancel animations / timers and remove the result overlay."""
        for job in self.jobs:
            try:
                self.after_cancel(job)
            except tk.TclError:
                pass
        self.jobs = []
        self.stop_timer()
        if self.overlay is not None:
            self.overlay.destroy()
            self.overlay = None

    def schedule(self, ms, func):
        """after() that is cancelled automatically on reset / leaving the screen."""
        holder = []

        def run():
            if holder[0] in self.jobs:
                self.jobs.remove(holder[0])
            func()
        holder.append(self.after(ms, run))
        self.jobs.append(holder[0])

    def go_home(self):
        if self.round_no and not self.match_done:
            if not messagebox.askyesno("Leave game?", "Your current match will be lost. Go home?"):
                return
        self.cleanup()
        self.app.show_home()

    def toggle_sound(self):
        self.app.muted = not self.app.muted
        self.sound_btn.config(text="🔇  Sound off" if self.app.muted else "🔊  Sound on")

    # ---------- keyboard ----------
    def bind_keys(self):
        self.unbind_keys()
        if self.mode == "2 Players":
            keys = {"a": (1, "Rock"), "s": (1, "Paper"), "d": (1, "Scissors"),
                    "j": (2, "Rock"), "k": (2, "Paper"), "l": (2, "Scissors")}
            for key, (player, move) in keys.items():
                self.bind_key(key, lambda e, p=player, m=move: self.duo_pick(p, m))
        else:
            for key, move in (("r", "Rock"), ("p", "Paper"), ("s", "Scissors"),
                              ("1", "Rock"), ("2", "Paper"), ("3", "Scissors")):
                self.bind_key(key, lambda e, m=move: self.play(m))
        self.bind_key("h", lambda e: self.go_home())
        self.bind_key("m", lambda e: self.toggle_sound())
        self.bound.append("<Return>")
        self.app.bind("<Return>", lambda e: self.overlay is not None and self.reset())

    def bind_key(self, key, func):
        for k in {key.lower(), key.upper()}:
            self.app.bind(f"<KeyPress-{k}>", func)
            self.bound.append(f"<KeyPress-{k}>")

    def unbind_keys(self):
        for seq in self.bound:
            self.app.unbind(seq)
        self.bound = []

    # ----------------------------------------------------------------
    #  Playing a round
    # ----------------------------------------------------------------
    def set_buttons(self, state):
        for btn in self.choice_buttons:
            btn.config(state=state)
            if state == "disabled":
                btn.config(bg=btn.base_bg)

    def play(self, choice):
        """Player 1 picks a move against the computer."""
        if self.busy or self.match_done or self.mode == "2 Players" or self.overlay:
            return
        self.stop_timer()
        self.app.sound("click")
        computer, predicted = self.ai.choose()
        self.ai.learn(choice)
        self.set_buttons("disabled")
        self.reveal(lambda: self.resolve(choice, computer, predicted))

    def duo_pick(self, player, choice):
        """A player picks a move in 2-player mode (kept secret)."""
        if self.mode != "2 Players" or self.busy or self.match_done or self.overlay:
            return
        if player == 1 and self.c1 is None:
            self.c1 = choice
        elif player == 2 and self.c2 is None:
            self.c2 = choice
        else:
            return
        self.app.sound("click")
        self.update_duo_labels()
        if self.c1 and self.c2:
            c1, c2 = self.c1, self.c2
            self.reveal(lambda: self.resolve(c1, c2, None))

    def update_duo_labels(self):
        if self.mode != "2 Players":
            return
        for lbl, name, keys, chosen in ((self.duo_lbl1, self.p1, "A / S / D", self.c1),
                                        (self.duo_lbl2, self.p2, "J / K / L", self.c2)):
            if chosen:
                lbl.config(text=f"{name}\n✔ Ready!", fg=WIN)
            else:
                lbl.config(text=f"{name}\nPress  {keys}", fg=TEXT)

    def reveal(self, then):
        """Rock... Paper... Scissors... Shoot! animation with shaking fists."""
        self.busy = True
        if self.fast:
            then()
            return
        self.hand1.config(text=EMOJI["Rock"])
        self.hand2.config(text=EMOJI["Rock"])
        words = ["Rock...", "Paper...", "Scissors..."]

        def step(i):
            if i < len(words):
                self.result_lbl.config(text=words[i], fg=MUTED)
                self.app.sound("tick")
                self.move_hands(0.30)
                self.schedule(130, lambda: self.move_hands(0.42))
                self.schedule(300, lambda: step(i + 1))
            else:
                self.result_lbl.config(text="SHOOT!", fg=GOLD)
                self.schedule(160, then)
        step(0)

    def move_hands(self, rely):
        self.hand1.place_configure(rely=rely)
        self.hand2.place_configure(rely=rely)

    def resolve(self, c1, c2, predicted, timeout=False):
        """Work out the result of a round and update everything."""
        self.busy = False
        self.round_no += 1
        self.move_hands(0.42)
        self.hand1.config(text="⏰" if timeout else EMOJI[c1])
        self.hand2.config(text=EMOJI[c2])
        self.c1 = self.c2 = None
        self.update_duo_labels()

        outcome = "lose" if timeout else decide_winner(c1, c2)
        if c1:
            self.moves1[c1] += 1
        self.moves2[c2] += 1
        solo = self.mode != "2 Players"
        you = "You" if solo else self.p1

        if timeout:
            self.score2 += 1
            msg, colour = "⏰ Too slow! The computer takes the round.", LOSE
        elif outcome == "win":
            self.score1 += 1
            msg = f"{you} win{'' if solo else 's'}!  {c1} beats {c2}."
            colour = WIN
        elif outcome == "lose":
            self.score2 += 1
            loser = "You lose!" if solo else f"{self.p2} wins!"
            msg, colour = f"{loser}  {c2} beats {c1}.", LOSE
        else:
            self.draws += 1
            msg, colour = f"Draw!  Both chose {c1}.", DRAW
        self.result_lbl.config(text=msg, fg=colour)
        self.app.sound(outcome)
        self.flash_score(outcome)

        # Streaks (draws don't break a streak)
        if outcome != "draw":
            owner = 1 if outcome == "win" else 2
            self.streak = self.streak + 1 if owner == self.streak_owner else 1
            self.streak_owner = owner
            if owner == 1:
                self.best_streak = max(self.best_streak, self.streak)
                if solo and self.streak >= 3:
                    self.unlock("hat_trick")
                if solo and self.streak >= 5:
                    self.unlock("on_fire")

        # Adaptive AI insight
        if self.mode == "Adaptive" and not timeout:
            if predicted is None:
                self.insight_lbl.config(text="🧠 Still learning your style...", fg=ADAPT)
            else:
                self.ai_guesses += 1
                if predicted == c1:
                    self.ai_correct += 1
                    note = f"🧠 I predicted {predicted} — I read your mind!"
                else:
                    note = f"🧠 I predicted {predicted}, but you played {c1}. Sneaky!"
                self.insight_lbl.config(text=note, fg=ADAPT)

        self.history.append(outcome)
        self.refresh()

        if self.match_over():
            self.match_done = True
            self.set_buttons("disabled")
            self.schedule(900, self.end_match)
        else:
            self.set_buttons("normal")
            if self.timed:
                self.schedule(600, self.start_timer)

    def flash_score(self, outcome):
        label = {"win": self.p1_score, "lose": self.p2_score, "draw": self.draw_score}[outcome]
        colour = {"win": WIN, "lose": LOSE, "draw": DRAW}[outcome]
        label.config(fg=colour, font=f(42, "bold"))
        self.schedule(450, lambda: label.config(fg=TEXT, font=f(34, "bold")))

    def wins_needed(self):
        return self.best_of // 2 + 1

    def match_over(self):
        need = self.wins_needed()
        return self.score1 >= need or self.score2 >= need

    # ----------------------------------------------------------------
    #  Timer challenge
    # ----------------------------------------------------------------
    def start_timer(self):
        if not self.timed or self.match_done or self.busy:
            return
        self.stop_timer()
        self.time_left = TIME_LIMIT
        self.tick_timer()

    def tick_timer(self):
        self.draw_timer(self.time_left / TIME_LIMIT)
        if self.time_left <= 0:
            self.timer_job = None
            self.timeout()
            return
        self.time_left -= 0.05
        self.timer_job = self.after(50, self.tick_timer)

    def stop_timer(self):
        if self.timer_job is not None:
            self.after_cancel(self.timer_job)
            self.timer_job = None

    def draw_timer(self, frac):
        if frac is None:                     # timer not in use: hide it
            self.timer_cv.itemconfig(self.timer_bg, fill=BG)
            self.timer_cv.coords(self.timer_bar, 0, 0, 0, self.timer_h)
            self.timer_lbl.config(text="")
            return
        frac = max(0.0, min(1.0, frac))
        colour = WIN if frac > 0.5 else DRAW if frac > 0.25 else LOSE
        self.timer_cv.itemconfig(self.timer_bg, fill=CARD)
        self.timer_cv.coords(self.timer_bar, 0, 0, int(self.timer_w * frac), self.timer_h)
        self.timer_cv.itemconfig(self.timer_bar, fill=colour)
        self.timer_lbl.config(text=f"⏱ {frac * TIME_LIMIT:.1f}s", fg=colour)

    def timeout(self):
        if self.busy or self.match_done:
            return
        computer, _ = self.ai.choose()
        self.set_buttons("disabled")
        self.resolve(None, computer, None, timeout=True)

    # ----------------------------------------------------------------
    #  Side panel drawing
    # ----------------------------------------------------------------
    def refresh(self):
        self.p1_score.config(text=str(self.score1))
        self.p2_score.config(text=str(self.score2))
        self.draw_score.config(text=str(self.draws))
        self.round_lbl.config(text=f"Round {self.round_no + 1}   •   Best of {self.best_of}   •   "
                                   f"First to {self.wins_needed()} wins")
        if self.streak_owner:
            name = self.p1 if self.streak_owner == 1 else self.p2
            self.streak_lbl.config(text=f"🔥 {self.streak}")
            self.streak_cap.config(text=f"{name}'s win streak")
        else:
            self.streak_lbl.config(text="🔥 0")
            self.streak_cap.config(text="Win streak")
        self.best_lbl.config(text=f"Best streak ({self.p1}): {self.best_streak}")
        self.draw_moves()
        self.draw_history()
        if self.mode == "Adaptive":
            if self.ai_guesses:
                acc = round(100 * self.ai_correct / self.ai_guesses)
                tip = ("You're too predictable — mix it up!" if acc >= 50 else
                       "You're keeping it guessing. Nice!")
                self.brain_lbl.config(text=f"Prediction accuracy: {acc}%  "
                                           f"({self.ai_correct}/{self.ai_guesses})\n{tip}")
            else:
                self.brain_lbl.config(text="Needs a few rounds to learn your patterns.")

    def draw_moves(self):
        """Grouped bar chart: how often each player used each move."""
        cv, w, h = self.moves_cv, self.moves_w, self.moves_h
        cv.delete("all")
        top, bottom = px(26), h - px(30)
        cv.create_rectangle(0, px(4), px(12), px(16), fill=ACCENT, width=0)
        cv.create_text(px(18), px(10), text=self.p1, anchor="w", fill=TEXT, font=f(9))
        cv.create_rectangle(w // 2, px(4), w // 2 + px(12), px(16), fill=MODE_COLOUR["Adaptive"], width=0)
        cv.create_text(w // 2 + px(18), px(10), text=self.p2, anchor="w", fill=TEXT, font=f(9))
        biggest = max([1] + list(self.moves1.values()) + list(self.moves2.values()))
        group = w / 3
        bar = group * 0.28
        for i, move in enumerate(CHOICES):
            cx = group * i + group / 2
            for j, (counts, colour) in enumerate(((self.moves1, ACCENT), (self.moves2, ADAPT))):
                n = counts[move]
                x0 = cx - bar - 2 if j == 0 else cx + 2
                y0 = bottom - (bottom - top) * n / biggest
                cv.create_rectangle(x0, y0, x0 + bar, bottom, fill=colour, width=0)
                if n:
                    cv.create_text(x0 + bar / 2, y0 - px(8), text=str(n), fill=TEXT, font=f(9))
            cv.create_text(cx, h - px(14), text=f"{EMOJI[move]} {move}", fill=MUTED, font=f(9))

    def draw_history(self):
        """Coloured dots for each round: green = P1 won, red = P2 won, yellow = draw."""
        cv = self.hist_cv
        cv.delete("all")
        r, gap = px(9), px(6)
        per_row = max(1, self.hist_w // (2 * r + gap))
        colours = {"win": WIN, "lose": LOSE, "draw": DRAW}
        shown = self.history[-per_row * 3:]
        if not shown:
            cv.create_text(0, px(12), text="No rounds yet", anchor="w", fill=MUTED, font=f(10))
        for i, outcome in enumerate(shown):
            row, col = divmod(i, per_row)
            x = col * (2 * r + gap) + r
            y = row * (2 * r + gap) + r + 2
            cv.create_oval(x - r, y - r, x + r, y + r, fill=colours[outcome], width=0)

    # ----------------------------------------------------------------
    #  Achievements
    # ----------------------------------------------------------------
    def unlock(self, key):
        """Unlock an achievement for player 1 (vs-computer modes only)."""
        if self.mode == "2 Players":
            return
        player = self.app.stats.player(self.p1)
        if key in player["achievements"]:
            return
        player["achievements"].append(key)
        self.app.stats.save()
        icon, title = next((a[1], a[2]) for a in ACHIEVEMENTS if a[0] == key)
        self.toast_queue.append(f"{icon}  Achievement unlocked: {title}")
        if not self.toast_showing:
            self.show_next_toast()

    def show_next_toast(self):
        if not self.toast_queue:
            self.toast_showing = False
            self.toast.place_forget()
            return
        self.toast_showing = True
        self.toast.config(text=self.toast_queue.pop(0))
        self.toast.place(relx=0.5, y=px(70), anchor="n")
        self.toast.lift()
        self.app.sound("unlock")
        self.after(2600, self.show_next_toast)

    # ----------------------------------------------------------------
    #  End of match
    # ----------------------------------------------------------------
    def end_match(self):
        won = self.score1 > self.score2
        solo = self.mode != "2 Players"
        if solo:
            self.save_stats(won)
        self.show_result(won)

    def save_stats(self, won):
        stats = self.app.stats
        p = stats.player(self.p1)
        p["games"] += 1
        p["wins" if won else "losses"] += 1
        p["rounds_won"] += self.score1
        p["rounds_lost"] += self.score2
        p["rounds_drawn"] += self.draws
        p["best_streak"] = max(p["best_streak"], self.best_streak)
        for move, n in self.moves1.items():
            p["moves"][move] = p["moves"].get(move, 0) + n
        if won and self.mode == "Adaptive":
            p["adaptive_wins"] += 1
        stats.save()

        if won:
            self.unlock("first_win")
            if self.score2 == 0:
                self.unlock("flawless")
            if self.mode == "Adaptive":
                self.unlock("mind_beater")
            if self.timed:
                self.unlock("lightning")
        if self.mode == "Adaptive" and self.ai_guesses >= 5 and self.ai_correct / self.ai_guesses < 0.34:
            self.unlock("unpredictable")
        if p["games"] >= 10:
            self.unlock("veteran")

    def show_result(self, won):
        """Full-screen result panel, with confetti if player 1 won."""
        solo = self.mode != "2 Players"
        cv = tk.Canvas(self, bg=BG, highlightthickness=0)
        cv.place(relx=0, rely=0, relwidth=1, relheight=1)
        self.overlay = cv
        self.toast.lift()
        w, h = max(self.winfo_width(), 400), max(self.winfo_height(), 400)

        panel = tk.Frame(cv, bg=CARD, padx=px(60), pady=px(36))
        if solo:
            title, colour = ("🏆  VICTORY!", GOLD) if won else ("💀  DEFEAT", LOSE)
            sub = (f"Well played, {self.p1}! You beat the computer." if won
                   else "The computer wins this time. Try again!")
        else:
            winner = self.p1 if won else self.p2
            title, colour = f"🏆  {winner.upper()} WINS!", GOLD
            sub = "What a match! Ready for a rematch?"
        tk.Label(panel, text=title, font=f(44, "bold"), bg=CARD, fg=colour).pack()
        tk.Label(panel, text=sub, font=f(15), bg=CARD, fg=TEXT).pack(pady=(px(6), px(18)))
        tk.Label(panel, text=f"{self.p1}   {self.score1}  –  {self.score2}   {self.p2}",
                 font=f(26, "bold"), bg=CARD, fg=TEXT).pack()

        lines = [f"Rounds played: {self.round_no}", f"Draws: {self.draws}",
                 f"Best streak ({self.p1}): {self.best_streak}"]
        if self.mode == "Adaptive" and self.ai_guesses:
            lines.append(f"AI prediction accuracy: {round(100 * self.ai_correct / self.ai_guesses)}%")
        tk.Label(panel, text="     •     ".join(lines), font=f(12), bg=CARD, fg=MUTED).pack(pady=(px(14), px(24)))

        row = tk.Frame(panel, bg=CARD)
        row.pack()
        make_button(row, "▶  Play Again", self.reset, bg=MODE_COLOUR[self.mode], size=15,
                    padx=px(20), pady=px(8)).pack(side="left", padx=px(8))
        make_button(row, "🏠  Home", self.go_home, bg=CARD_2, size=15, padx=px(20),
                    pady=px(8)).pack(side="left", padx=px(8))
        if solo:
            make_button(row, "📊  Stats", self.app.show_stats, bg=CARD_2, size=15, padx=px(20),
                        pady=px(8)).pack(side="left", padx=px(8))
        tk.Label(panel, text="Press Enter to play again", font=f(10), bg=CARD, fg=MUTED).pack(pady=(px(14), 0))
        cv.create_window(w / 2, h / 2, window=panel)

        if won or not solo:
            self.app.sound("victory")
            self.confetti(cv, w, h)
        else:
            self.app.sound("defeat")

    def confetti(self, cv, w, h):
        pieces = []
        for _ in range(160):
            x, y = random.uniform(0, w), random.uniform(-h, 0)
            size = random.uniform(px(6), px(14))
            shape = cv.create_rectangle if random.random() < 0.6 else cv.create_oval
            item = shape(x, y, x + size, y + size * 0.6, fill=random.choice(CONFETTI), width=0)
            pieces.append([item, random.uniform(-1.5, 1.5) * S, random.uniform(3, 7) * S])

        def fall(frame):
            if self.overlay is not cv:
                return
            for p in pieces:
                p[1] += random.uniform(-0.3, 0.3)       # drift sideways
                cv.move(p[0], p[1], p[2])
            if frame < 170:
                self.schedule(30, lambda: fall(frame + 1))
        fall(0)


# =====================================================================
#  Screen 3: Stats & Achievements
# =====================================================================
class StatsScreen(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=BG)
        self.app = app

        top = tk.Frame(self, bg=BG)
        top.pack(fill="x", padx=px(24), pady=(px(16), 0))
        make_button(top, "←  Home", app.show_home, bg=CARD, size=12, weight="normal",
                    padx=px(14), pady=px(5)).pack(side="left")
        make_button(top, "🗑  Reset all stats", self.reset_stats, bg=CARD, size=12, weight="normal",
                    padx=px(14), pady=px(5)).pack(side="right")
        tk.Label(top, text="📊  Stats & Achievements", font=f(22, "bold"), bg=BG,
                 fg=TEXT).pack(side="left", expand=True)

        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True, padx=px(40), pady=px(24))
        body.columnconfigure(0, weight=1, uniform="col")
        body.columnconfigure(1, weight=1, uniform="col")
        body.rowconfigure(0, weight=1)
        self.left = tk.Frame(body, bg=CARD, padx=px(26), pady=px(22))
        self.left.grid(row=0, column=0, sticky="nsew", padx=(0, px(12)))
        self.right = tk.Frame(body, bg=CARD, padx=px(26), pady=px(22))
        self.right.grid(row=0, column=1, sticky="nsew", padx=(px(12), 0))

    def refresh(self, current_player):
        for frame in (self.left, self.right):
            for w in frame.winfo_children():
                w.destroy()
        self.build_leaderboard()
        self.build_profile(current_player)

    def build_leaderboard(self):
        tk.Label(self.left, text="🏆  LEADERBOARD", font=f(16, "bold"), bg=CARD, fg=GOLD).pack(anchor="w")
        tk.Label(self.left, text="Ranked by matches won against the computer", font=f(10),
                 bg=CARD, fg=MUTED).pack(anchor="w", pady=(0, px(14)))
        table = tk.Frame(self.left, bg=CARD)
        table.pack(fill="x")
        headers = ["#", "Player", "Played", "Won", "Win %", "Best streak"]
        for c, text in enumerate(headers):
            tk.Label(table, text=text, font=f(11, "bold"), bg=CARD, fg=MUTED).grid(
                row=0, column=c, sticky="w", padx=px(8), pady=(0, px(6)))
            table.columnconfigure(c, weight=1 if c == 1 else 0)
        rows = self.app.stats.leaderboard()[:10]
        if not rows:
            tk.Label(table, text="No matches played yet. Go win some!", font=f(12), bg=CARD,
                     fg=TEXT).grid(row=1, column=0, columnspan=6, sticky="w", padx=px(8), pady=px(10))
        medals = {1: "🥇", 2: "🥈", 3: "🥉"}
        for r, (name, p) in enumerate(rows, start=1):
            values = [medals.get(r, str(r)), name, p["games"], p["wins"],
                      f"{round(100 * p['wins'] / p['games'])}%", p["best_streak"]]
            for c, value in enumerate(values):
                tk.Label(table, text=str(value), font=f(12, "bold" if c == 1 else "normal"),
                         bg=CARD, fg=TEXT).grid(row=r, column=c, sticky="w", padx=px(8), pady=px(4))

    def build_profile(self, name):
        p = self.app.stats.player(name) if name in self.app.stats.data else None
        tk.Label(self.right, text=f"👤  {name}", font=f(16, "bold"), bg=CARD, fg=ACCENT).pack(anchor="w")

        summary = tk.Frame(self.right, bg=CARD)
        summary.pack(fill="x", pady=(px(12), px(18)))
        if p and p["games"]:
            fav_move = max(p["moves"], key=p["moves"].get) if sum(p["moves"].values()) else "—"
            items = [("Matches", p["games"]), ("Win rate", f"{round(100 * p['wins'] / p['games'])}%"),
                     ("Best streak", p["best_streak"]), ("Favourite", fav_move)]
        else:
            items = [("Matches", 0), ("Win rate", "—"), ("Best streak", 0), ("Favourite", "—")]
        for c, (label, value) in enumerate(items):
            box = tk.Frame(summary, bg=CARD_2, padx=px(14), pady=px(10))
            box.grid(row=0, column=c, padx=px(5), sticky="nsew")
            summary.columnconfigure(c, weight=1)
            tk.Label(box, text=str(value), font=f(18, "bold"), bg=CARD_2, fg=TEXT).pack()
            tk.Label(box, text=label, font=f(10), bg=CARD_2, fg=MUTED).pack()

        unlocked = set(p["achievements"]) if p else set()
        tk.Label(self.right, text=f"🏅  ACHIEVEMENTS  ({len(unlocked)}/{len(ACHIEVEMENTS)})",
                 font=f(14, "bold"), bg=CARD, fg=GOLD).pack(anchor="w", pady=(0, px(8)))
        grid = tk.Frame(self.right, bg=CARD)
        grid.pack(fill="x")
        for i, (key, icon, title, desc) in enumerate(ACHIEVEMENTS):
            have = key in unlocked
            bg = CARD_2 if have else CARD
            cell = tk.Frame(grid, bg=bg, padx=px(10), pady=px(8),
                            highlightthickness=1, highlightbackground=GOLD if have else CARD_2)
            cell.grid(row=i // 2, column=i % 2, sticky="nsew", padx=px(4), pady=px(4))
            grid.columnconfigure(i % 2, weight=1)
            tk.Label(cell, text=icon if have else "🔒", font=f(20, family=EMOJI_FONT),
                     bg=bg, fg=TEXT).pack(side="left", padx=(0, px(10)))
            txt = tk.Frame(cell, bg=bg)
            txt.pack(side="left", fill="x")
            tk.Label(txt, text=title, font=f(12, "bold"), bg=bg, fg=TEXT if have else MUTED).pack(anchor="w")
            tk.Label(txt, text=desc, font=f(9), bg=bg, fg=MUTED).pack(anchor="w")

    def reset_stats(self):
        if messagebox.askyesno("Reset stats", "Delete all saved stats and achievements?"):
            self.app.stats.reset()
            self.refresh(self.app.home.player1_name())


if __name__ == "__main__":
    App().mainloop()