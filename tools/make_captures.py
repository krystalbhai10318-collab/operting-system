"""Render real program output to PNG 'terminal captures' for the report (outputs/screenshots/)."""
import subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "outputs" / "screenshots"
OUT.mkdir(parents=True, exist_ok=True)
FONT = next((p for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
                         "/usr/share/fonts/dejavu/DejaVuSansMono.ttf") if Path(p).exists()), None)


def render(name, title, text, maxlines=42):
    lines = text.rstrip("\n").splitlines()[:maxlines]
    font = ImageFont.truetype(FONT, 15) if FONT else ImageFont.load_default()
    w = max(640, max((len(l) for l in lines), default=0) * 9 + 40)
    h = 44 + 21 * len(lines) + 20
    img = Image.new("RGB", (w, h), (24, 26, 31))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, w, 30], fill=(52, 56, 66))
    for i, c in enumerate(((255, 95, 86), (255, 189, 46), (39, 201, 63))):
        d.ellipse([12 + i * 20, 9, 24 + i * 20, 21], fill=c)
    d.text((80, 7), title, fill=(220, 220, 220), font=font)
    for i, l in enumerate(lines):
        d.text((14, 42 + i * 21), l, fill=(205, 230, 205), font=font)
    img.save(OUT / name)


def run(args, stdin=""):
    r = subprocess.run([sys.executable, "main.py", *args], input=stdin, capture_output=True, text=True, cwd=ROOT)
    return r.stdout + r.stderr


def sh(cmd):
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True, cwd=ROOT)
    return r.stdout + r.stderr


caps = [
    ("01_menu.png", "python main.py - main menu", run([], "9\n")),
    ("02_cpu_compare.png", "Menu 1 - CPU scheduling, dataset B (convoy)", run([], "1\na\nB\n\n9\n")),
    ("03_paging_lru.png", "Menu 2 - page replacement, 3 frames", run([], "2\n7 0 1 2 0 3 0 4 2 3 0 3 2 1 2 0 1 7 0 1\n3\n9\n")),
    ("04_partitions.png", "Menu 3 - first / best / worst fit", run([], "3\n100 500 200 300 600\n212 417 112 426\n9\n")),
    ("05_banker.png", "Menu 4 - Banker's safe sequence and unsafe request", run([], "4\n9\n")),
    ("06_disk.png", "Menu 5 - disk scheduling (head 53)", run([], "5\n\n98 183 37 122 14 124 65 67\n9\n")),
    ("07_invalid_input.png", "Error handling - bad input re-prompts", run([], "1\nb\n1\n0 0 1\nabc\n0 5 1\n\n9\n")),
    ("08_bash_sysinfo.png", "Menu 6 - Bash: live host statistics", run([], "6\n9\n")),
    ("09_log_summary.png", "Menu 7 - Bash: activity-log summary", run([], "7\n9\n")),
    ("10_unit_tests.png", "python -m unittest discover -s tests", sh(f"{sys.executable} -m unittest discover -s tests 2>&1 | tail -6")),
    ("11_auto_run.png", "python main.py --auto", run(["--auto"])),
]
for n, t, txt in caps:
    # keep the interesting part of long outputs
    if n in ("01_menu.png",):
        txt = txt.split("Select 1-9:")[0]
    render(n, t, txt)
print("wrote", len(caps), "captures")
