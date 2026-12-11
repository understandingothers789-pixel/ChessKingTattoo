"""Windows desktop entry point for the ChessKingTattoo Python application."""
from pathlib import Path
import subprocess
import sys
from tkinter import messagebox

from settings import VERSION

ROOT = Path(__file__).resolve().parent
TITLE = f"ChessKingTattoo {VERSION}"
LOCAL = ROOT / ".venv" / "Scripts" / "python.exe"
LEGACY = Path("Chess_Potter_Live_Filter_4_6_Standalone/.venv/Scripts/python.exe")


def choose_python():
    if LOCAL.is_file():
        return LOCAL
    for folder in dict.fromkeys((ROOT.parent, Path.home() / "Downloads")):
        previous = folder / LEGACY
        if previous.is_file() and messagebox.askyesno(
            TITLE, f"Use your existing Chess Potter Python installation?\n\n{previous}"
        ):
            return previous
    return Path(sys.executable)


def main():
    python = choose_python()
    check = subprocess.run([str(python), "-c", "import cv2, numpy, mediapipe, tkinter"],
                           cwd=ROOT, capture_output=True, text=True)
    if check.returncode:
        if not messagebox.askyesno(
            TITLE, "The required libraries are unavailable. Set up a local Python "
                   "environment and download dependencies from requirements.txt?"
        ):
            return 1
        if not LOCAL.is_file():
            subprocess.run([sys.executable, "-m", "venv", str(LOCAL.parents[1])],
                           cwd=ROOT, check=True)
        python = LOCAL
        subprocess.run([str(python), "-m", "pip", "install", "-r", "requirements.txt"],
                       cwd=ROOT, check=True)
    subprocess.run([str(python), "app.py", *sys.argv[1:]], cwd=ROOT, check=True)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, subprocess.CalledProcessError) as error:
        messagebox.showerror(TITLE, f"Startup failed. Check the console for details.\n\n{error}")
        sys.exit(1)
