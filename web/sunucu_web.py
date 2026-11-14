"""Web arayüzünün sunucu tarafı (yalnızca Python standart kütüphanesi).

Tüm zamanlama ve rezervasyon kuralları sunucu/ paketindedir. Tarayıcıdaki
kod yalnızca dosya içeriğini ve parametreleri gönderir, dönen sonucu çizer.

  python web/sunucu_web.py [--port 8765]   ->  http://localhost:8765
"""
from __future__ import annotations

import json
import os
import sys
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, KOK)

from sunucu.canli import canli_calistir, gunluk_denetle  # noqa: E402
from sunucu.model import POLITIKALAR, ayarlar_metinden, dosya_oku, talepler_metinden  # noqa: E402
from sunucu.simulasyon import simule_et  # noqa: E402

STATIK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
ICERIK_TURLERI = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
                  ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml"}


# --- yardımcılar -------------------------------------------------------------

def girdileri_oku(govde: dict):
    """İstek gövdesinden Ayarlar (+ ekrandaki parametreler) ve talepleri kurar."""
    ayarlar = ayarlar_metinden(govde["baslangic"])
    ayarlar = ayarlar.degistir(**(govde.get("parametreler") or {}))
    talepler = talepler_metinden(govde["talepler"])
    return ayarlar, talepler


def ayarlar_ozeti(ayarlar) -> dict:
    return {
        "politika": ayarlar.politika, "isci_sayisi": ayarlar.isci_sayisi,
        "kuantum_ms": ayarlar.kuantum_ms, "baglam_ms": ayarlar.baglam_ms,
        "yaslanma_ms": ayarlar.yaslanma_ms,
        "kaynaklar": [{"id": k, "slot_sayisi": n} for k, n in ayarlar.kaynaklar.items()],
        "kullanicilar": [{"id": u, "rol": r} for u, r in ayarlar.kullanicilar.items()],
    }


def talep_ozetleri(talepler) -> list:
    return [{"no": t.no, "varis_ms": t.varis_ms, "islem_ms": t.islem_ms, "tur": t.tur,
             "kullanici": t.kullanici, "istek": t.ozet()} for t in talepler]


def ornek_senaryolar() -> list:
    """testler/ altındaki senaryo klasörleri (arayüzdeki hazır seçimler)."""
    liste = []
    ust_yol = os.path.join(KOK, "testler")
    for d in sorted(os.path.join(ust_yol, d) for d in os.listdir(ust_yol)):
        b, t = os.path.join(d, "baslangic.json"), os.path.join(d, "talepler.jsonl")
        if os.path.isfile(b) and os.path.isfile(t):
            ad = os.path.basename(d) + (" (örnek)" if os.path.basename(d).startswith("01") else "")
            liste.append({"ad": ad, "baslangic": dosya_oku(b), "talepler": dosya_oku(t),
                          "baslangic_adi": os.path.relpath(b, KOK).replace("\\", "/"),
                          "talepler_adi": os.path.relpath(t, KOK).replace("\\", "/")})
    return liste


# --- canlı mod çalıştırmaları ---------------------------------------------------

class CanliCalistirma:
    def __init__(self, ayarlar, talepler):
        self.id = uuid.uuid4().hex[:8]
        self.ayarlar, self.talepler = ayarlar, talepler
        self.islenen = 0
        self.baslangic = time.perf_counter()
        self.bitis = None
        self.gunluk = None
        self.denetim = None
        self.hata = None
        threading.Thread(target=self._calis, daemon=True).start()

    def _ilerleme(self, sayi):
        self.islenen = sayi

    def _calis(self):
        try:
            self.gunluk = canli_calistir(self.ayarlar, self.talepler, ilerleme=self._ilerleme)
            self.denetim = gunluk_denetle(self.ayarlar, self.talepler, self.gunluk)
        except Exception as e:  # arayüze gösterilir
            self.hata = str(e)
        self.bitis = time.perf_counter()

    def durum(self) -> dict:
        bitti = self.bitis is not None
        gecen = (self.bitis if bitti else time.perf_counter()) - self.baslangic
        cevap = {"id": self.id, "islenen": self.islenen, "toplam": len(self.talepler),
                 "gecen_ms": round(gecen * 1000), "bitti": bitti, "isci_sayisi": self.ayarlar.isci_sayisi,
                 "hata": self.hata}
        if bitti and self.gunluk is not None:
            cevap["denetim"] = self.denetim
            cevap["gunluk"] = self.gunluk
        return cevap


CALISTIRMALAR: dict = {}


# --- HTTP ----------------------------------------------------------------------

class Isleyici(BaseHTTPRequestHandler):
    def log_message(self, *args):  # konsolu sessiz tut
        pass

    def _json(self, veri, kod=200):
        govde = json.dumps(veri, ensure_ascii=False).encode("utf-8")
        self.send_response(kod)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(govde)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(govde)

    def _statik(self, yol):
        if yol == "/":
            yol = "/index.html"
        dosya = os.path.normpath(os.path.join(STATIK, yol.lstrip("/")))
        if not dosya.startswith(STATIK) or not os.path.isfile(dosya):
            self.send_error(404)
            return
        with open(dosya, "rb") as f:
            govde = f.read()
        self.send_response(200)
        self.send_header("Content-Type", ICERIK_TURLERI.get(os.path.splitext(dosya)[1], "application/octet-stream"))
        self.send_header("Content-Length", str(len(govde)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(govde)

    def do_GET(self):
        url = urlparse(self.path)
        if url.path == "/api/ornekler":
            return self._json(ornek_senaryolar())
        if url.path == "/api/canli/durum":
            c = CALISTIRMALAR.get(parse_qs(url.query).get("id", [""])[0])
            return self._json(c.durum() if c else {"hata": "çalıştırma bulunamadı"}, 200 if c else 404)
        return self._statik(url.path)

    def do_POST(self):
        try:
            uzunluk = int(self.headers.get("Content-Length", 0))
            govde = json.loads(self.rfile.read(uzunluk) or b"{}")
            if not isinstance(govde, dict):
                raise ValueError("istek gövdesi bir JSON nesnesi olmalı")
            yol = urlparse(self.path).path

            if yol == "/api/simule":
                ayarlar, talepler = girdileri_oku(govde)
                sonuc = simule_et(ayarlar, talepler, iz=True)
                return self._json({"ayarlar": ayarlar_ozeti(ayarlar), "talepler": talep_ozetleri(talepler), **sonuc})

            if yol == "/api/karsilastir":
                ayarlar, talepler = girdileri_oku(govde)
                ozetler, kodlar = {}, {}
                for p in POLITIKALAR:
                    r = simule_et(ayarlar.degistir(politika=p), talepler)
                    ozetler[p] = r["ozet"]
                    kodlar[p] = {s["no"]: s.get("kod", s["durum"]) for s in r["sonuclar"]}
                satirlar = []
                for t in talep_ozetleri(talepler):
                    sonuclar = {p: kodlar[p][t["no"]] for p in POLITIKALAR}
                    satirlar.append({**t, "sonuclar": sonuclar, "degisti": len(set(sonuclar.values())) > 1})
                return self._json({"politikalar": list(POLITIKALAR), "ozetler": ozetler, "talepler": satirlar,
                                   "ayarlar": ayarlar_ozeti(ayarlar)})

            if yol == "/api/canli/baslat":
                ayarlar, talepler = girdileri_oku(govde)
                c = CanliCalistirma(ayarlar, talepler)
                CALISTIRMALAR[c.id] = c
                return self._json(c.durum())

            return self._json({"hata": "bilinmeyen adres"}, 404)
        except (ValueError, KeyError, TypeError, AttributeError) as e:
            mesaj = f"Eksik alan: {e}" if isinstance(e, KeyError) else str(e)
            return self._json({"hata": mesaj}, 400)
        except Exception as e:  # beklenmeyen hata: sunucu çökmesin, arayüz mesajı göstersin
            return self._json({"hata": f"Sunucu hatası: {e}"}, 500)


def main():
    port = 8765
    if "--port" in sys.argv:
        port = int(sys.argv[sys.argv.index("--port") + 1])
    sunucu = ThreadingHTTPServer(("127.0.0.1", port), Isleyici)
    print(f"Arayüz hazır: http://localhost:{port}  (durdurmak için Ctrl+C)")
    try:
        sunucu.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
