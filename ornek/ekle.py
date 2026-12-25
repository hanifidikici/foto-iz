"""Deneme için bir JPEG'e uydurma telefon bilgisi ekler (konum: Galata Kulesi).  python ornek/ekle.py girdi.jpg cikti.jpg"""
import struct
import sys


def _ifd(kayit, yer, son=0):
    """kayit: [(etiket, tip, sayı, bayt)] -> IFD gövdesi; veriler IFD'nin hemen arkasına yazılır."""
    n, veri, bas = len(kayit), b"", struct.pack("<H", len(kayit))
    for e, t, s, b in sorted(kayit):
        if len(b) <= 4:
            bas += struct.pack("<HHI", e, t, s) + b.ljust(4, b"\0")
        else:
            bas += struct.pack("<HHII", e, t, s, yer + 2 + n * 12 + 4 + len(veri))
            veri += b + (b"\0" if len(b) & 1 else b"")
    return bas + struct.pack("<I", son) + veri


def exif(en=41.025636, boy=28.974167, zaman="2026:12:24 19:42:08", marka="Ornek", model="Telefon X", seri="A1B2C3D4E5", yon=1):
    y = lambda s: (2, len(s) + 1, s.encode() + b"\0")
    def derece(v):
        d = int(v); m = int((v - d) * 60); s = round(((v - d) * 60 - m) * 60 * 1000)
        return struct.pack("<6I", d, 1, m, 1, s, 1000)
    gps = [(1, *y("N" if en >= 0 else "S")), (2, 5, 3, derece(abs(en))), (3, *y("E" if boy >= 0 else "W")), (4, 5, 3, derece(abs(boy))), (6, 5, 1, struct.pack("<II", 74, 1))]
    ek = [(36867, *y(zaman)), (42033, *y(seri))]
    ana = lambda a, b: [(271, *y(marka)), (272, *y(model)), (274, 3, 1, struct.pack("<H", yon)), (305, *y("17.4.1")), (34665, 4, 1, struct.pack("<I", a)), (34853, 4, 1, struct.pack("<I", b))]
    a = 8 + len(_ifd(ana(0, 0), 8))
    ekb = _ifd(ek, a)
    return b"II*\0" + struct.pack("<I", 8) + _ifd(ana(a, a + len(ekb)), 8) + ekb + _ifd(gps, a + len(ekb))


def ekle(jpeg, **k):
    g = b"Exif\0\0" + exif(**k)
    return jpeg[:2] + b"\xff\xe1" + struct.pack(">H", len(g) + 2) + g + jpeg[2:]


if __name__ == "__main__":
    with open(sys.argv[1], "rb") as f:
        d = f.read()
    with open(sys.argv[2], "wb") as f:
        f.write(ekle(d))
