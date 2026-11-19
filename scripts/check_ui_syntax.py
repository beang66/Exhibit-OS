"""Check inline UI scripts with Node.js, without running the browser app."""

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UI_FILES = ("general_studio.html", "studio.html")
PATTERN = re.compile(r"<script(?:\s[^>]*)?>(.*?)</script\s*>", re.I | re.S)


def main():
    for filename in UI_FILES:
        scripts = PATTERN.findall((ROOT / filename).read_text(encoding="utf-8"))
        if not scripts:
            raise SystemExit(f"{filename}: no inline scripts found")
        for index, script in enumerate(scripts, 1):
            result = subprocess.run(["node", "--check"], input=script, text=True, encoding="utf-8", capture_output=True)
            if result.returncode:
                raise SystemExit(f"{filename}: script #{index} syntax error\n{result.stderr}")
        print(f"{filename}: {len(scripts)} inline script(s) syntax OK")


if __name__ == "__main__":
    main()
