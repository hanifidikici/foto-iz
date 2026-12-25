# foto-iz

Fotoğrafın içine gömülü konumu, çekim zamanını ve cihaz bilgisini gösteren, isterseniz silen tek dosyalık bir Python aracı. Ek paket istemez, internete bağlanmaz.

```
foto.jpg: 6 gizli bilgi
  konum            41.025636, 28.974167   https://www.openstreetmap.org/?mlat=41.025636&mlon=28.974167
  yükseklik        74 m
  çekim zamanı     24.12.2026 19:42:08
  cihaz            Ornek Telefon X
  yazılım          17.4.1
  seri no          A1B2C3D4E5
```

## Kullanım

Python 3.10 ya da üstü yeterli.

```bash
git clone <bu reponun adresi>
cd foto-iz
python iz.py ornek/foto.jpg      # hazır örnek (bilgiler uydurma)
python iz.py foto.jpg            # içinde ne var
python iz.py foto.jpg --sil      # foto_temiz.jpg yazar
python iz.py klasor/ --sil       # klasördeki bütün fotoğraflar
```

Özgün dosyaya dokunmaz. Görüntüyü yeniden sıkıştırmadığı için kalite kaybı olmaz: temiz kopyadaki görüntü verisi özgünle bayt bayt aynıdır. Fotoğraf yan yatmasın diye yalnız döndürme bilgisini bırakır.

## Hangi bilgi, hangi dosya

| Biçim | Okur | Siler |
|---|---|---|
| JPEG | EXIF, XMP, IPTC, yorum, üretici kaydı, dosya sonuna eklenmiş video | evet |
| PNG | EXIF, metin kayıtları (yapay zekâ istemi dahil), değişiklik zamanı | evet |
| WebP | EXIF, XMP | evet |
| HEIC | EXIF | hayır, önce JPEG olarak kaydedin |

## Bilmekte fayda var

- Konum yalnız kamera uygulamasının konum izni açıksa yazılır.
- Mesajlaşma ve sosyal medya uygulamaları normal gönderilen fotoğrafta bu bilgiyi çoğunlukla siler. Belge olarak, e-postayla ya da bulut bağlantısıyla gönderilen özgün dosyada bilgi durur.
- Fotoğrafın içinde görünen tabela, plaka ya da manzara da yer belli edebilir. Araç buna bakmaz.
- Video dosyalarını işlemez.

`ornek/foto.jpg` bilgisayarda çizilmiş bir sokak görüntüsüdür, içindeki telefon bilgisi uydurma, konumu Galata Kulesi. Kendi dosyanızla denemek isterseniz `python ornek/ekle.py girdi.jpg cikti.jpg` aynı bilgiyi başka bir JPEG'e ekler.

## Testler

```bash
python -m unittest
```

MIT lisansı.
