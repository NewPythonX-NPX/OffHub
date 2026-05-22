import os
import sys
import subprocess
import json
import datetime
import traceback
import customtkinter as ctk

# ---------- Configuration ----------
if getattr(sys, 'frozen', False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Hardcoded category lists – add exact folder names here to curate
RECOMMENDED_GAMES = ["8 PM", "Hide From Angry Mom", "Steal Candy From Kids"]
FUN_GAMES = ["Block Placing", "Space Defense"]
TOOLS_GAMES = ["Time Calcuator (YT)", "Listener"]

# Last played storage
SAVES_DIR = os.path.join(BASE_DIR, "saves")
LAST_PLAYED_FILE = os.path.join(SAVES_DIR, "last_played.json")
CONFIG_FILE = os.path.join(SAVES_DIR, "config.json")

VERSION = "1.0"


# ---------- Core Functions ----------
def discover_games():
    """Auto-discover all game folders containing main.pyw, main.py or main.exe."""
    games = []
    try:
        for item in os.listdir(BASE_DIR):
            item_path = os.path.join(BASE_DIR, item)
            if os.path.isdir(item_path):
                if any(os.path.isfile(os.path.join(item_path, exe)) for exe in ("main.pyw", "main.exe", "main.py")):
                    games.append(item)
    except OSError:
        pass
    return sorted(games)


def launch_game(game_name):
    """Launch a game using the same priority as before: .pyw → .py → .exe"""
    pyw_path = os.path.join(BASE_DIR, game_name, "main.pyw")
    py_path = os.path.join(BASE_DIR, game_name, "main.py")
    exe_path = os.path.join(BASE_DIR, game_name, "main.exe")

    if os.path.isfile(pyw_path):
        subprocess.run([sys.executable, pyw_path])
    elif os.path.isfile(py_path):
        subprocess.run([sys.executable, py_path])
    elif os.path.isfile(exe_path):
        subprocess.run([exe_path])


def _accumulate_size(entry, total_list):
    """Recursively add file sizes to total_list (list with one element)."""
    if entry.is_file(follow_symlinks=False):
        try:
            total_list[0] += entry.stat().st_size
        except OSError:
            pass
    elif entry.is_dir(follow_symlinks=False):
        try:
            for sub in os.scandir(entry.path):
                _accumulate_size(sub, total_list)
        except OSError:
            pass


def get_total_size():
    """Calculate total size of the OffHub folder. Returns formatted string."""
    total = 0

    # First attempt: walk entire BASE_DIR (fast with os.walk)
    try:
        for root, dirs, files in os.walk(BASE_DIR):
            for name in files:
                try:
                    total += os.path.getsize(os.path.join(root, name))
                except OSError:
                    pass
    except Exception as e:
        print(f"Error walking BASE_DIR: {e}")
        total = 0

    # If total is 0 (empty dir, permission error, or only symlinks), fallback
    if total == 0:
        total_list = [0]   # mutable counter for recursion
        for game in discover_games():
            game_path = os.path.join(BASE_DIR, game)
            try:
                for entry in os.scandir(game_path):
                    _accumulate_size(entry, total_list)
            except OSError:
                pass
        total = total_list[0]

    # Convert to readable string
    size_mb = total / (1024 * 1024)
    if size_mb >= 1024:
        return f"{size_mb / 1024:.1f} GB"
    return f"{size_mb:.0f} MB"


# ---------- Last Played Helpers ----------
def update_last_played(game_name):
    """Record a game launch in the last_played.json file."""
    os.makedirs(SAVES_DIR, exist_ok=True)
    data = []
    if os.path.exists(LAST_PLAYED_FILE):
        try:
            with open(LAST_PLAYED_FILE, "r") as f:
                data = json.load(f)
        except (json.JSONDecodeError, FileNotFoundError):
            data = []
    data.append({"name": game_name, "timestamp": datetime.datetime.now().isoformat()})
    with open(LAST_PLAYED_FILE, "w") as f:
        json.dump(data, f, indent=2)


def get_last_played_games(discovered_set):
    """Return the 5 most recently played games that still exist."""
    if not os.path.exists(LAST_PLAYED_FILE):
        return []
    try:
        with open(LAST_PLAYED_FILE, "r") as f:
            data = json.load(f)
    except (json.JSONDecodeError, FileNotFoundError):
        return []

    latest = {}
    for entry in data:
        name = entry.get("name")
        ts = entry.get("timestamp")
        if name and ts:
            if name not in latest or ts > latest[name]:
                latest[name] = ts

    sorted_names = sorted(latest.keys(), key=lambda n: latest[n], reverse=True)
    return [g for g in sorted_names if g in discovered_set][:5]


# ---------- GUI Class ----------
class OffHubLauncher(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("OffHub Game Launcher")
        self.geometry("700x500")
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self.games = discover_games()
        self.build_ui()

        # Show the one‑time disclaimer if it hasn't been accepted yet
        self.after(100, self.check_disclaimer)

    # ---------- Disclaimer handling ----------
    def load_config(self):
        os.makedirs(SAVES_DIR, exist_ok=True)
        if not os.path.exists(CONFIG_FILE):
            return {"disclaimer_accepted": False}
        try:
            with open(CONFIG_FILE, "r") as f:
                return json.load(f)
        except (json.JSONDecodeError, FileNotFoundError):
            return {"disclaimer_accepted": False}

    def save_config(self, config):
        os.makedirs(SAVES_DIR, exist_ok=True)
        with open(CONFIG_FILE, "w") as f:
            json.dump(config, f, indent=2)

    def check_disclaimer(self):
        config = self.load_config()
        if not config.get("disclaimer_accepted", False):
            self.show_disclaimer()

    def show_disclaimer(self):
        popup = ctk.CTkToplevel(self)
        popup.title("Important Notice")
        popup.geometry("500x250")
        popup.resizable(False, False)
        popup.transient(self)
        popup.grab_set()

        self.update_idletasks()
        x = self.winfo_x() + (self.winfo_width() // 2) - (500 // 2)
        y = self.winfo_y() + (self.winfo_height() // 2) - (250 // 2)
        popup.geometry(f"+{x}+{y}")

        msg = (
            f"This is version {VERSION}. Your old data from the last version might not be saved.\n"
            "Please back it up and place it in the correct folders.\n\n"
            "You agree to the End User License Agreement (EULA) by using, distrubting, downloading, playing this software."
            "By pressing this button you agree to everything mentioned above."
        )
        label = ctk.CTkLabel(popup, text=msg, font=("Roboto", 14), wraplength=460, justify="left")
        label.pack(pady=(30, 20), padx=20)

        def accept():
            config = self.load_config()
            config["disclaimer_accepted"] = True
            self.save_config(config)
            popup.destroy()

        btn = ctk.CTkButton(
            popup,
            text="I understand that any lost data is on me",
            command=accept,
            width=300,
            height=40,
            corner_radius=8,
        )
        btn.pack(pady=(0, 20))

    # ---------- UI Construction ----------
    def build_ui(self):
        for widget in self.winfo_children():
            widget.destroy()

        # Header
        title_label = ctk.CTkLabel(self, text="OffHub", font=("Roboto", 32, "bold"))
        title_label.pack(pady=(20, 0))
        tagline = ctk.CTkLabel(self, text="Play offline, with no struggle.",
                               font=("Roboto", 14), text_color="gray")
        tagline.pack(pady=(0, 10))

        # Categorise games
        discovered_set = set(self.games)
        recommended_games = [g for g in RECOMMENDED_GAMES if g in discovered_set]
        last_played_games = get_last_played_games(discovered_set)

        fun_primary = [g for g in FUN_GAMES if g in discovered_set]
        fun_games = fun_primary if fun_primary else [g for g in self.games if g not in recommended_games]

        tools_primary = [g for g in TOOLS_GAMES if g in discovered_set]
        if tools_primary:
            tools_games = tools_primary
        else:
            fun_set = set(fun_games)
            tools_games = [g for g in self.games if g not in recommended_games and g not in fun_set]

        used = set(recommended_games) | set(last_played_games) | set(fun_games) | set(tools_games)
        all_games = [g for g in self.games if g not in used]

        categories = [
            ("⭐ Recommended by NPX", recommended_games, "#B8860B"),
            ("🕒 Last Played", last_played_games, "#7DF9FF"),
            ("🚀 Fun Games", fun_games, "#FF8A8A"),
            ("⚙ Utilities", tools_games, "#747474"),
            ("☔ Other Games", all_games, "#D7E6F0"),
        ]

        # Scrollable area
        scroll_frame = ctk.CTkScrollableFrame(self, fg_color="transparent")
        scroll_frame.pack(fill="both", expand=True, padx=20, pady=10)

        if not self.games:
            ctk.CTkLabel(scroll_frame, text="No games were found in the OffHub folder.",
                         font=("Roboto", 14)).pack(pady=40)
        else:
            for header_text, game_list, accent_color in categories:
                if not game_list:
                    continue

                header = ctk.CTkLabel(scroll_frame, text=header_text,
                                      font=("Roboto", 16, "bold"))
                header.pack(anchor="w", pady=(10, 5))

                btn_frame = ctk.CTkFrame(scroll_frame, fg_color="transparent")
                btn_frame.pack(fill="x", pady=(0, 10))
                for i, game in enumerate(game_list):
                    row, col = divmod(i, 3)
                    btn = ctk.CTkButton(
                        btn_frame,
                        text=game,
                        command=lambda g=game: self.on_play(g),
                        width=220,
                        height=50,
                        corner_radius=10,
                        fg_color=accent_color if accent_color else None,
                        text_color="black" if accent_color else None,
                        hover_color="#FFC200" if accent_color else None,
                    )
                    btn.grid(row=row, column=col, padx=5, pady=5, sticky="ew")
                    btn_frame.grid_columnconfigure(col, weight=1)

        # Footer
        footer_frame = ctk.CTkFrame(self, fg_color="transparent")
        footer_frame.pack(fill="x", side="bottom", pady=(0, 10))

        size_label = ctk.CTkLabel(footer_frame, text="Total: Calculating...",
                                  font=("Roboto", 10), text_color="gray")
        size_label.pack(side="left", padx=20)

        def update_size_label():
            total_text = get_total_size()
            size_label.configure(text=f"Total: {total_text}")
        self.after(100, update_size_label)

        copyright_label = ctk.CTkLabel(footer_frame,
                                       text="© 2026 NewPythonX Studio. All rights reserved.",
                                       font=("Roboto", 10), text_color="gray")
        copyright_label.pack(side="right", padx=20)

    # ---------- Play Action ----------
    def on_play(self, game_name):
        update_last_played(game_name)

        self.withdraw()
        launch_game(game_name)
        self.deiconify()

        self.games = discover_games()
        self.build_ui()


if __name__ == "__main__":
    app = OffHubLauncher()
    app.mainloop()