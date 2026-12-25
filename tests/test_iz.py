"""python -m unittest  (repo kökünden)"""
import base64
import os
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [KOK, os.path.join(KOK, "ornek")]
import iz  # noqa: E402
from ekle import ekle, exif  # noqa: E402

JPEG = base64.b64decode("/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAoHBwgHBgoICAgLCgoLDhgQDg0NDh0VFhEYIx8lJCIfIiEmKzcvJik0KSEiMEExNDk7Pj4+JS5ESUM8SDc9Pjv/2wBDAQoLCw4NDhwQEBw7KCIoOzs7Ozs7Ozs7Ozs7Ozs7Ozs7Ozs7Ozs7Ozs7Ozs7Ozs7Ozs7Ozs7Ozs7Ozs7Ozs7Ozv/wgARCAAYACADASIAAhEBAxEB/8QAFwABAQEBAAAAAAAAAAAAAAAAAAUDBv/EABYBAQEBAAAAAAAAAAAAAAAAAAUEBv/aAAwDAQACEAMQAAABzEK/ILpMOkDHJoZz/wD/xAAUEAEAAAAAAAAAAAAAAAAAAAAw/9oACAEBAAEFAk//xAAWEQADAAAAAAAAAAAAAAAAAAAAEBP/2gAIAQMBAT8BKP8A/8QAFhEAAwAAAAAAAAAAAAAAAAAAABAT/9oACAECAQE/ASb/AP/EABQQAQAAAAAAAAAAAAAAAAAAADD/2gAIAQEABj8CT//EABQQAQAAAAAAAAAAAAAAAAAAADD/2gAIAQEAAT8hT//aAAwDAQACAAMAAAAQ+D+A/8QAFhEAAwAAAAAAAAAAAAAAAAAAABBx/9oACAEDAQE/ECH/AP/EABYRAAMAAAAAAAAAAAAAAAAAAAAQcf/aAAgBAgEBPxAt/wD/xAAUEAEAAAAAAAAAAAAAAAAAAAAw/9oACAEBAAE/EE//2Q==")


def parca(tur, g):
    return struct.pack(">I", len(g)) + tur + g + struct.pack(">I", zlib.crc32(tur + g))


class Jpeg(unittest.TestCase):
    def test_konum_cihaz_zaman(self):
        b, temiz = iz.incele(ekle(JPEG))
        self.assertAlmostEqual(b["konum"][0], 41.025636, places=5)
        self.assertAlmostEqual(b["konum"][1], 28.974167, places=5)
        self.assertEqual((b["cihaz"], b["çekim zamanı"], b["seri no"], b["yükseklik"]), ("Ornek Telefon X", "24.12.2026 19:42:08", "A1B2C3D4E5", "74 m"))
        self.assertEqual(temiz, JPEG)  # bayt bayt özgün görüntü

    def test_guney_bati(self):
        b, _ = iz.incele(ekle(JPEG, en=-33.8568, boy=-70.65))
        self.assertAlmostEqual(b["konum"][0], -33.8568, places=5)
        self.assertAlmostEqual(b["konum"][1], -70.65, places=5)

    def test_yon_korunur(self):
        _, temiz = iz.incele(ekle(JPEG, yon=6))
        self.assertEqual(iz.incele(temiz)[0], {"_yön": 6})

    def test_diger_kayitlar_ve_kuyruk(self):
        blok = lambda m, g: b"\xff" + bytes([m]) + struct.pack(">H", len(g) + 2) + g
        xmp = b'http://ns.adobe.com/xap/1.0/\0<x exif:GPSLatitude="41,1.5N" exif:GPSLongitude="28,58.4W" xmp:CreatorTool="Foto Uyg"/>'
        d = JPEG[:2] + blok(0xE1, xmp) + blok(0xED, b"Photoshop 3.0\0abc") + blok(0xFE, "sır".encode()) + blok(0xE5, b"x" * 40) + JPEG[2:] + b"ek video verisi " * 50
        b, temiz = iz.incele(d)
        self.assertEqual(b["konum"], (41.025, -28.973333))
        for k in ("IPTC / Photoshop kaydı", "yorum", "üretici verisi (APP5)", "dosya sonuna eklenmiş veri"):
            self.assertIn(k, b)
        self.assertEqual(temiz, JPEG)

    def test_bozuk_exif_cokmez(self):
        e = exif()
        for n in range(0, len(e), 7):
            iz.exif_coz(e[:n] + b"\xff" * 9 + e[n + 9:])
        g = b"Exif\0\0" + e[:40]
        iz.incele(JPEG[:2] + b"\xff\xe1" + struct.pack(">H", len(g) + 2) + g + JPEG[2:])


class Diger(unittest.TestCase):
    def test_png(self):
        govde = [parca(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)), parca(b"IDAT", zlib.compress(b"\0abc")), parca(b"IEND", b"")]
        imza = b"\x89PNG\r\n\x1a\n"
        d = imza + govde[0] + parca(b"tEXt", b"parameters\0a cat, steps 20") + parca(b"eXIf", exif()) + parca(b"tIME", struct.pack(">HBBBBB", 2026, 12, 24, 1, 2, 3)) + b"".join(govde[1:])
        b, temiz = iz.incele(d)
        self.assertEqual(b["yapay zekâ istemi"], "a cat, steps 20")
        self.assertIn("konum", b)
        self.assertEqual(b["değişiklik zamanı"], "24.12.2026 01:02:03")
        self.assertEqual(temiz, imza + b"".join(govde))

    def test_webp(self):
        c = lambda t, g: t + struct.pack("<I", len(g)) + g + (b"\0" if len(g) & 1 else b"")
        govde = b"WEBP" + c(b"VP8X", b"\x08" + b"\0" * 9) + c(b"VP8 ", b"veri!") + c(b"EXIF", exif())
        b, temiz = iz.incele(b"RIFF" + struct.pack("<I", len(govde)) + govde)
        self.assertIn("konum", b)
        self.assertNotIn(b"EXIF", temiz)
        self.assertEqual(temiz[20], 0)
        self.assertEqual(struct.unpack_from("<I", temiz, 4)[0], len(temiz) - 8)

    def test_heic_okunur(self):
        d = b"\0\0\0\x18ftypheic" + b"\0" * 60 + b"Exif\0\0" + exif() + b"\0" * 30
        b, temiz = iz.incele(d)
        self.assertIn("konum", b)
        self.assertIsNone(temiz)

    def test_komut(self):
        with tempfile.TemporaryDirectory() as t:
            y = os.path.join(t, "a.jpg")
            with open(y, "wb") as f:
                f.write(ekle(JPEG))
            r = subprocess.run([sys.executable, os.path.join(KOK, "iz.py"), t, "--sil"], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("41.0256", r.stdout)
            with open(os.path.join(t, "a_temiz.jpg"), "rb") as f:
                self.assertEqual(f.read(), JPEG)
            with open(y, "rb") as f:
                self.assertEqual(f.read(), ekle(JPEG))  # özgün dosya değişmez


if __name__ == "__main__":
    unittest.main()
