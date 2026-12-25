"""Fotoğrafın içine gömülü konum, tarih ve cihaz bilgisini gösterir, isterseniz siler. Görüntüyü yeniden sıkıştırmaz.

  python iz.py foto.jpg                içinde ne var
  python iz.py foto.jpg --sil          foto_temiz.jpg yazar (özgün dosyaya dokunmaz)
  python iz.py klasor/ --sil           klasördeki bütün fotoğraflar

JPEG, PNG ve WebP temizlenir. HEIC yalnız okunur.
"""
from __future__ import annotations

import argparse
import os
import re
import struct
import sys
import zlib

UZANTI = (".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif")
TIP = {1: (1, "B"), 2: (1, "s"), 3: (2, "H"), 4: (4, "I"), 5: (8, "II"), 7: (1, "s"), 9: (4, "i"), 10: (8, "ii")}


# ---- EXIF okuma ----
def _ifd(d: bytes, yer: int, u: str) -> tuple[dict, int]:
    out = {}
    if yer + 2 > len(d):
        return out, 0
    n = struct.unpack_from(u + "H", d, yer)[0]
    for i in range(n):
        p = yer + 2 + i * 12
        if p + 12 > len(d):
            return out, 0
        etiket, tip, say = struct.unpack_from(u + "HHI", d, p)
        if tip not in TIP or say > 1 << 20:
            continue
        boy, f = TIP[tip]
        b = p + 8 if boy * say <= 4 else struct.unpack_from(u + "I", d, p + 8)[0]
        ham = d[b:b + boy * say]
        if len(ham) < boy * say:
            continue
        if f == "s":
            out[etiket] = ham
        elif len(f) == 2:
            v = struct.unpack(u + f * say, ham)
            out[etiket] = [v[j] / v[j + 1] if v[j + 1] else 0.0 for j in range(0, len(v), 2)]
        else:
            v = struct.unpack(u + f * say, ham)
            out[etiket] = v[0] if say == 1 else list(v)
    son = yer + 2 + n * 12
    return out, struct.unpack_from(u + "I", d, son)[0] if son + 4 <= len(d) else 0


def _yazi(b) -> str:
    if not isinstance(b, bytes):
        return ""
    if b[:8] in (b"ASCII\0\0\0", b"UNICODE\0", b"\0" * 8):  # UserComment ön eki
        b = b[8:]
    return re.sub(r"[\x00-\x1f]+", " ", b.split(b"\0")[0].decode("utf-8", "replace")).strip()


def exif_coz(d: bytes) -> dict:
    """TIFF gövdesinden okunur alanlar. Bozuk veride boş döner, çökmez."""
    if d[:4] not in (b"II*\0", b"MM\0*"):
        return {}
    u = "<" if d[:2] == b"II" else ">"
    b: dict = {}
    try:
        ana, sonraki = _ifd(d, struct.unpack_from(u + "I", d, 4)[0], u)
        ek = _ifd(d, ana[34665], u)[0] if isinstance(ana.get(34665), int) else {}
        gps = _ifd(d, ana[34853], u)[0] if isinstance(ana.get(34853), int) else {}
        kucuk = _ifd(d, sonraki, u)[0] if sonraki else {}
    except struct.error:
        return {}
    if isinstance(gps.get(2), list) and isinstance(gps.get(4), list) and len(gps[2]) == len(gps[4]) == 3:
        en, boy = (sum(x / 60 ** i for i, x in enumerate(gps[k])) for k in (2, 4))
        en *= -1 if gps.get(1, b"N")[:1] in b"Ss" else 1
        boy *= -1 if gps.get(3, b"E")[:1] in b"Ww" else 1
        if (en or boy) and abs(en) <= 90 and abs(boy) <= 180:
            b["konum"] = (round(en, 6), round(boy, 6))
            if isinstance(gps.get(6), list):
                b["yükseklik"] = f"{gps[6][0]:.0f} m"
            if isinstance(gps.get(17), list):
                b["bakış yönü"] = f"{gps[17][0]:.0f}°"
    cihaz = " ".join(dict.fromkeys(f"{_yazi(ana.get(271))} {_yazi(ana.get(272))}".split()))
    for ad, v in (("çekim zamanı", _yazi(ek.get(36867)) or _yazi(ana.get(306))), ("cihaz", cihaz), ("yazılım", _yazi(ana.get(305))), ("seri no", _yazi(ek.get(42033))), ("lens", _yazi(ek.get(42036))),
                  ("sahibi", _yazi(ek.get(42032)) or _yazi(ana.get(315))), ("telif", _yazi(ana.get(33432))), ("açıklama", _yazi(ana.get(270))), ("not", _yazi(ek.get(37510)))):
        if v:
            b[ad] = v
    if "çekim zamanı" in b:
        b["çekim zamanı"] = re.sub(r"^(\d{4}):(\d\d):(\d\d)", r"\3.\2.\1", b["çekim zamanı"])
    if 513 in kucuk:
        b["küçük önizleme"] = "var (kırpılmamış ilk hâli olabilir)"
    if isinstance(ana.get(274), int) and ana[274] != 1:
        b["_yön"] = ana[274]
    return b


def xmp_coz(x: bytes) -> dict:
    s, b = x.decode("utf-8", "replace"), {}
    g = {k: re.search(rf"exif:GPS{k}(?:=\"|>)([\d.]+),([\d.]+)([NSEW])", s) for k in ("Latitude", "Longitude")}
    if all(g.values()):
        en, boy = (float(m[1]) + float(m[2]) / 60 for m in g.values())
        b["konum"] = (round(-en if g["Latitude"][3] == "S" else en, 6), round(-boy if g["Longitude"][3] == "W" else boy, 6))
    m = re.search(r"xmp:CreatorTool(?:=\"|>)([^\"<]+)", s)
    if m:
        b["yazılım"] = m[1]
    return b


def yon_exif(yon: int) -> bytes:
    """Yalnız döndürme bilgisi taşıyan en küçük EXIF: silinirse fotoğraf yan yatar."""
    return b"Exif\0\0MM\0*" + struct.pack(">IHHHIHHI", 8, 1, 274, 3, 1, yon, 0, 0)


# ---- biçimler: her biri (bulgular, temiz bayt) döndürür ----
def _tarama_sonu(d: bytes, i: int) -> int:
    """SOS sonrası sıkıştırılmış veriyi atlar, sıradaki gerçek işaretin yerini verir."""
    while True:
        i = d.find(b"\xff", i)
        if i < 0 or i + 1 >= len(d):
            return len(d)
        if d[i + 1] == 0 or 0xD0 <= d[i + 1] <= 0xD7:
            i += 2
        elif d[i + 1] == 0xFF:
            i += 1
        else:
            return i


def jpeg(d: bytes) -> tuple[dict, bytes]:
    b, out, i = {}, [b"\xff\xd8"], 2
    while i + 4 <= len(d) and d[i] == 0xFF:
        m = d[i + 1]
        if m == 0xFF:
            i += 1
            continue
        if m == 0xD9:
            break
        n = struct.unpack_from(">H", d, i + 2)[0]
        g, blok = d[i + 4:i + 2 + n], d[i:i + 2 + n]
        i += 2 + n
        if m == 0xE1 and g[:6] == b"Exif\0\0":
            b.update({k: v for k, v in exif_coz(g[6:]).items() if k not in b})
        elif m == 0xE1 and b"ns.adobe.com/x" in g[:40]:
            b.update({k: v for k, v in xmp_coz(g).items() if k not in b})
            b.setdefault("XMP kaydı", f"{len(g) / 1024:.1f} KB")
        elif m == 0xED:
            b["IPTC / Photoshop kaydı"] = f"{len(g) / 1024:.1f} KB"
        elif m == 0xFE:
            b["yorum"] = _yazi(g)[:120] or "var"
        elif m == 0xE2 and g[:4] == b"MPF\0":
            pass  # ek görüntü dizini: ek görüntülerle birlikte gider
        elif m == 0xE0 or m == 0xEE or (m == 0xE2 and g[:11] == b"ICC_PROFILE") or not 0xE0 <= m <= 0xEF:
            out.append(blok)
            if m == 0xDA:
                s = _tarama_sonu(d, i)
                out.append(d[i:s])
                i = s
        else:
            b[f"üretici verisi (APP{m - 0xE0})"] = f"{len(g) / 1024:.1f} KB"
    if len(d) - i - 2 > 64:
        b["dosya sonuna eklenmiş veri"] = f"{(len(d) - i - 2) / 1024:.0f} KB (hareketli fotoğraf ya da ek görüntü)"
    if b.get("_yön"):
        e = yon_exif(b["_yön"])
        out.insert(1, b"\xff\xe1" + struct.pack(">H", len(e) + 2) + e)
    return b, b"".join(out) + b"\xff\xd9"


def png(d: bytes) -> tuple[dict, bytes]:
    b, out, i = {}, [d[:8]], 8
    while i + 12 <= len(d):
        n, tur = struct.unpack_from(">I4s", d, i)
        g, blok = d[i + 8:i + 8 + n], d[i:i + 12 + n]
        i += 12 + n
        if tur in (b"tEXt", b"zTXt", b"iTXt"):
            ad, _, geri = g.partition(b"\0")
            try:
                if tur == b"zTXt":
                    geri = zlib.decompress(geri[1:])
                elif tur == b"iTXt":
                    sik, geri = geri[0], geri[2:].split(b"\0", 2)[2]
                    geri = zlib.decompress(geri) if sik else geri
            except (zlib.error, IndexError):
                geri = b""
            ad = ad.decode("latin-1")
            if ad == "XML:com.adobe.xmp":
                b.update({k: v for k, v in xmp_coz(geri).items() if k not in b})
            b["yapay zekâ istemi" if ad in ("parameters", "prompt", "workflow") else f"metin: {ad}"] = re.sub(r"\s+", " ", geri.decode("utf-8", "replace"))[:120]
        elif tur == b"eXIf":
            b.update({k: v for k, v in exif_coz(g).items() if k not in b})
        elif tur == b"tIME" and n == 7:
            y, a, gun, s, dk, sn = struct.unpack(">HBBBBB", g)
            b["değişiklik zamanı"] = f"{gun:02d}.{a:02d}.{y} {s:02d}:{dk:02d}:{sn:02d}"
        else:
            out.append(blok)
        if tur == b"IEND":
            break
    return b, b"".join(out)


def webp(d: bytes) -> tuple[dict, bytes]:
    b, out, i = {}, [], 12
    while i + 8 <= len(d):
        tur, n = struct.unpack_from("<4sI", d, i)
        g = d[i + 8:i + 8 + n]
        i += 8 + n + (n & 1)
        if tur == b"EXIF":
            b.update({k: v for k, v in exif_coz(g[6:] if g[:6] == b"Exif\0\0" else g).items() if k not in b})
        elif tur == b"XMP ":
            b.update({k: v for k, v in xmp_coz(g).items() if k not in b})
            b.setdefault("XMP kaydı", f"{n / 1024:.1f} KB")
        else:
            if tur == b"VP8X":
                g = bytes([g[0] & ~0x0C]) + g[1:]  # EXIF ve XMP bayrakları
            out.append(struct.pack("<4sI", tur, len(g)) + g + (b"\0" if len(g) & 1 else b""))
    govde = b"WEBP" + b"".join(out)
    return b, b"RIFF" + struct.pack("<I", len(govde)) + govde


def heic(d: bytes) -> tuple[dict, None]:
    for m in re.finditer(rb"Exif\0\0(?=II\*\0|MM\0\*)", d):
        b = exif_coz(d[m.end():])
        if b:
            return b, None
    return {}, None


def incele(d: bytes) -> tuple[dict, bytes | None]:
    if d[:3] == b"\xff\xd8\xff":
        return jpeg(d)
    if d[:8] == b"\x89PNG\r\n\x1a\n":
        return png(d)
    if d[:4] == b"RIFF" and d[8:12] == b"WEBP":
        return webp(d)
    if d[4:8] == b"ftyp" and d[8:12] in (b"heic", b"heix", b"mif1", b"msf1", b"hevc"):
        return heic(d)
    raise ValueError("desteklenmeyen biçim")


def main(argv: list[str] | None = None) -> int:
    for akis in (sys.stdout, sys.stderr):
        akis.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Fotoğraftaki gizli bilgiyi gösterir ve siler.")
    ap.add_argument("girdi", nargs="+", help="fotoğraf ya da klasör")
    ap.add_argument("--sil", action="store_true", help="temiz kopya yaz: <ad>_temiz.<uzantı>")
    a = ap.parse_args(argv)
    yollar = []
    for g in a.girdi:
        yollar += sorted(os.path.join(g, f) for f in os.listdir(g) if f.lower().endswith(UZANTI) and "_temiz." not in f) if os.path.isdir(g) else [g]
    konumlu = hata = 0
    for y in yollar:
        try:
            with open(y, "rb") as f:
                d = f.read()
            b, temiz = incele(d)
        except (OSError, ValueError, struct.error) as e:
            print(f"{os.path.basename(y)}: okunamadı ({e})", file=sys.stderr)
            hata += 1
            continue
        gorunur = {k: v for k, v in b.items() if not k.startswith("_")}
        print(f"{os.path.basename(y)}: " + (f"{len(gorunur)} gizli bilgi" if gorunur else "gizli bilgi yok"))
        for k, v in gorunur.items():
            if k == "konum":
                konumlu += 1
                v = f"{v[0]}, {v[1]}   https://www.openstreetmap.org/?mlat={v[0]}&mlon={v[1]}#map=18/{v[0]}/{v[1]}"
            print(f"  {k:<16} {v}")
        if a.sil and temiz is None:
            print("  HEIC temizlenemiyor: telefonda JPEG olarak kaydedip tekrar deneyin")
        elif a.sil and gorunur:
            kok, uz = os.path.splitext(y)
            kalan = {k for k in incele(temiz)[0] if not k.startswith("_")}
            if kalan:
                print(f"  temizlenemedi, kalan: {', '.join(kalan)}", file=sys.stderr)
                hata += 1
                continue
            with open(f"{kok}_temiz{uz}", "wb") as f:
                f.write(temiz)
            print(f"  -> {os.path.basename(kok)}_temiz{uz} (görüntü verisi aynen korundu)")
    if len(yollar) > 1:
        print(f"\n{len(yollar)} fotoğraf, {konumlu} tanesinde konum var")
    return 1 if hata else 0


if __name__ == "__main__":
    sys.exit(main())
