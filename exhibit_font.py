"""Self-contained Korean typography for exported documents and drawings."""
from base64 import b64encode
from functools import lru_cache
from pathlib import Path

FONT_DIR = Path(__file__).resolve().parent / "assets" / "fonts" / "pretendard"
FONT_FILE = FONT_DIR / "PretendardVariable.woff2"


@lru_cache(maxsize=1)
def portable_font_css():
    license_text = (FONT_DIR / "LICENSE").read_text(encoding="utf-8")
    encoded = b64encode(FONT_FILE.read_bytes()).decode("ascii")
    return (f"/* {license_text} */\n"
            "@font-face{font-family:ExhibitPretendard;font-weight:100 900;"
            f"src:url(data:font/woff2;base64,{encoded}) format('woff2')}}")
