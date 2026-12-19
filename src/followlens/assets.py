"""Recursos do relatório, todos locais e incorporados na versão portátil."""

from base64 import b64encode
from pathlib import Path

_WEB = Path(__file__).with_name("web")
TEMPLATE = (_WEB / "report.html").read_text(encoding="utf-8")
STYLES = (_WEB / "style.css").read_text(encoding="utf-8")
JAVASCRIPT = (_WEB / "report.js").read_text(encoding="utf-8")
FONT_LICENSE = (_WEB / "Inter-OFL.txt").read_text(encoding="utf-8")
FONT_NORMAL = b64encode((_WEB / "Inter-Regular.woff").read_bytes()).decode("ascii")
FONT_BOLD = b64encode((_WEB / "Inter-Bold.woff").read_bytes()).decode("ascii")
