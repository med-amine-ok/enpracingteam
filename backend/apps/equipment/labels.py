"""
The QR labels stuck on the equipment. A label opens <site>/e/<scan_id>, which leads a logged-in member to the item's
page. Only the random identifier is in it: the name and the place may change. The site is FRONTEND_URL.
"""

from functools import lru_cache
from ipaddress import ip_address
from urllib.parse import urlsplit

from django.conf import settings
from reportlab.graphics.barcode.qrencoder import QRCode, QRErrorCorrectLevel


def scan_link(equipment):
    return f"{settings.FRONTEND_URL}/e/{equipment.scan_id}"


def site_is_public():
    """False for this computer or the local network: a phone could not open the labels, or not for long."""
    host = urlsplit(settings.FRONTEND_URL).hostname or ""
    try:
        return ip_address(host).is_global
    except ValueError:
        return "." in host and not host.endswith((".local", ".localhost"))


@lru_cache(maxsize=512)
def qr_drawing(text):
    """The QR code as an SVG path, one unit per module, and its side. Still read with a quarter of it dirty (Q)."""
    code = QRCode(None, QRErrorCorrectLevel.Q)
    code.addData(text)
    code.make()
    path = []
    for y, row in enumerate(code.modules):
        x = 0
        while x < len(row):
            start = x
            while x < len(row) and row[x]:
                x += 1
            if x > start:
                path.append(f"M{start} {y}h{x - start}v1h-{x - start}z")
            x += 1
    return "".join(path), len(code.modules)
