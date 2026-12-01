"""Uzun, rastgele girdili testler:  python testler/rastgele_testler.py [--hizli]

1. Bağımsız referans: zamanı 1 ms adımlarla ilerleten, kuyruğu her seçimde
   baştan tarayan, ayrı yazılmış basit bir simülatörle sonuç karşılaştırması.
2. Değişmezler (invariant): parçalar çakışmıyor, iş miktarı tutuyor, RR parçası
   kuantumu aşmıyor, kesintisiz politikalarda tek parça, kuyruk doluyken boş işçi
   yok, sonuçlar bitiş sırasıyla yeniden uygulanınca aynı, aynı girdi aynı çıktı.
3. Canlı mod: rastgele senaryolarda günlük tutarlılığı ve kilitlenme olmaması.
4. Web API: hatalı/eksik girdide hata (4xx/5xx JSON), geçerli girdide komut satırıyla aynı sonuç.
5. Komut satırı: BOM, CRLF, boş satır, boş talep dosyası.
"""
from __future__ import annotations

import json
import os
import random
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, KOK)
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from sunucu.canli import canli_calistir, gunluk_denetle  # noqa: E402
from sunucu.kurallar import Defter  # noqa: E402
from sunucu.model import POLITIKALAR, ayarlar_olustur, talepler_metinden  # noqa: E402
from sunucu.simulasyon import simule_et  # noqa: E402

HIZLI = "--hizli" in sys.argv
hatalar: list = []


def kontrol(kosul: bool, mesaj: str) -> None:
    if not kosul:
        hatalar.append(mesaj)


# ------------------------------------------------------------------ rastgele senaryo
def rastgele_senaryo(rnd: random.Random, en_cok_talep=25):
    roller = {"OGRENCI": {"oncelik": 1, "kota": rnd.randint(1, 3)},
              "ARASTIRMACI": {"oncelik": 2, "kota": rnd.randint(2, 5)},
              "TEKNISYEN": {"oncelik": 3, "kota": rnd.randint(3, 7)}}
    kaynaklar = [{"id": f"K{i}", "slot_sayisi": rnd.randint(1, 4)} for i in range(rnd.randint(1, 3))]
    kullanicilar = [{"id": f"u{i}", "rol": rnd.choice(list(roller) + ["TANIMSIZ_ROL"] * (i == 0))}
                    for i in range(rnd.randint(1, 6))]
    baslangic = {"politika": rnd.choice(POLITIKALAR), "isci_sayisi": rnd.randint(1, 4),
                 "kuantum_ms": rnd.randint(1, 30), "baglam_ms": rnd.randint(0, 8),
                 "yaslanma_ms": rnd.randint(1, 60), "roller": roller, "kaynaklar": kaynaklar,
                 "kullanicilar": kullanicilar}
    adlar = [u["id"] for u in kullanicilar] + ["yok"]
    kaynak_adlari = [k["id"] for k in kaynaklar] + ["YOK"]
    satirlar = []
    for _ in range(rnd.randint(0, en_cok_talep)):
        tur = rnd.choice(["rezervasyon", "rezervasyon", "iptal", "paket"])
        s = {"varis_ms": rnd.choice([0, rnd.randint(0, 120)]), "islem_ms": rnd.randint(1, 45),
             "tur": tur, "kullanici": rnd.choice(adlar)}
        if tur == "paket":
            s["kalemler"] = [{"kaynak": rnd.choice(kaynak_adlari), "slot": rnd.randint(0, 4)}
                             for _ in range(rnd.choice([1, 2, 2, 3, 3, 4]))]
        else:
            s["kaynak"], s["slot"] = rnd.choice(kaynak_adlari), rnd.randint(0, 5)
        satirlar.append(json.dumps(s))
    return baslangic, "\n".join(satirlar)


# ------------------------------------------------------------------ bağımsız referans simülatör
def referans_simule(b: dict, talep_satirlari: list) -> list:
    """K2-K6 kurallarının (docs/KURALLAR.md), ana koddan bağımsız ve kasıtlı olarak basit
    yazılmış hâli: zaman 1 ms adımlarla ilerler, kuyruk her seçimde baştan taranır."""
    rol = {u["id"]: u["rol"] for u in b["kullanicilar"]}
    oncelik = lambda u: b["roller"].get(rol.get(u), {}).get("oncelik", 0)  # noqa: E731
    T = [dict(t, no=i + 1) for i, t in enumerate(talep_satirlari)]
    kalan = {t["no"]: t["islem_ms"] for t in T}
    isciler = [{"talep": None, "bit": None, "is": 0, "son": None} for _ in range(b["isci_sayisi"])]
    kuyruk, sonuc, baslama = [], {}, {}
    defter = Defter(ayarlar_olustur(b))
    from sunucu.model import talep_olustur
    nesne = {t["no"]: talep_olustur(t["no"], {k: v for k, v in t.items() if k != "no"}) for t in T}
    t = 0
    while len(sonuc) < len(T):
        biten = [w for w in isciler if w["talep"] is not None and w["bit"] == t]
        gelen = [x["no"] for x in T if x["varis_ms"] == t]
        if biten or gelen or (kuyruk and any(w["talep"] is None for w in isciler)):
            ayrilan, tamam = [], []
            for i, w in enumerate(isciler):
                if w in biten:
                    kalan[w["talep"]] -= w["is"]
                    (tamam if kalan[w["talep"]] == 0 else ayrilan).append((w["talep"], i + 1))
                    w["talep"] = None
            for no, i in sorted(tamam):
                durum, kod = defter.uygula(nesne[no])
                x = T[no - 1]
                sonuc[no] = {"no": no, "isci": i, "baslama_ms": baslama[no], "bitis_ms": t,
                             "bekleme_ms": t - x["varis_ms"] - x["islem_ms"], "durum": durum}
                if kod:
                    sonuc[no]["kod"] = kod
            kuyruk += sorted(gelen)
            kuyruk += sorted(no for no, _ in ayrilan)
            for w in isciler:
                if w["talep"] is not None or not kuyruk:
                    continue
                p = b["politika"]
                if p == "RR":
                    sec = kuyruk[0]
                else:
                    def anahtar(no):
                        x = T[no - 1]
                        if p == "FCFS":
                            return (x["varis_ms"], no)
                        if p == "SJF":
                            return (x["islem_ms"], x["varis_ms"], no)
                        etkin = oncelik(x["kullanici"]) + (t - x["varis_ms"]) // b["yaslanma_ms"]
                        return (-etkin, x["varis_ms"], no)
                    sec = min(kuyruk, key=anahtar)
                kuyruk.remove(sec)
                gecis = w["son"] is not None and w["son"] != sec
                bas = t + (b["baglam_ms"] if gecis else 0)
                w["is"] = min(b["kuantum_ms"], kalan[sec]) if p == "RR" else kalan[sec]
                w["talep"], w["bit"], w["son"] = sec, bas + w["is"], sec
                baslama.setdefault(sec, bas)
        t += 1
    return [sonuc[no] for no in sorted(sonuc)]


# ------------------------------------------------------------------ 1-2: simülasyon
def degismezler(b, ayarlar, talepler, r) -> list:
    h = []
    n = len(talepler)
    satirlar = r["sonuclar"]
    if [s["no"] for s in satirlar] != list(range(1, n + 1)):
        return ["sonuç numaraları eksik/fazla"]
    for s, t in zip(satirlar, talepler):
        if s["bekleme_ms"] < 0 or s["baslama_ms"] < t.varis_ms or s["bitis_ms"] - s["baslama_ms"] < t.islem_ms:
            h.append(f"talep {t.no}: zaman ölçüleri tutarsız {s}")
        if s["bekleme_ms"] != s["bitis_ms"] - t.varis_ms - t.islem_ms:
            h.append(f"talep {t.no}: bekleme formülü")
    parcalar = r["parcalar"]
    for w in range(1, ayarlar.isci_sayisi + 1):
        ps = sorted((p["bas"], p["bit"]) for p in parcalar if p["isci"] == w)
        for (a1, b1), (a2, b2) in zip(ps, ps[1:]):
            if a2 < b1:
                h.append(f"işçi {w}: çakışan parçalar {a1}-{b1} ve {a2}-{b2}")
    for t in talepler:
        calisma = [p for p in parcalar if p["no"] == t.no and p["tur"] == "calisma"]
        if sum(p["bit"] - p["bas"] for p in calisma) != t.islem_ms:
            h.append(f"talep {t.no}: parça toplamı işlem süresine eşit değil")
        if ayarlar.politika != "RR" and len(calisma) != 1:
            h.append(f"talep {t.no}: kesintisiz politikada {len(calisma)} parça")
        if ayarlar.politika == "RR" and any(p["bit"] - p["bas"] > ayarlar.kuantum_ms for p in calisma):
            h.append(f"talep {t.no}: kuantumdan uzun parça")
        if calisma and max(calisma, key=lambda p: p["bit"])["bit"] != satirlar[t.no - 1]["bitis_ms"]:
            h.append(f"talep {t.no}: son parça bitişi ≠ bitis_ms")
        if calisma and min(p["bas"] for p in calisma) != satirlar[t.no - 1]["baslama_ms"]:
            h.append(f"talep {t.no}: ilk parça ≠ baslama_ms")
    if ayarlar.baglam_ms > 0:
        if sum(1 for p in parcalar if p["tur"] == "baglam") != r["ozet"]["baglam_degisimi"]:
            h.append("bağlam parçası sayısı ≠ baglam_degisimi")
    for an in r["anlar"]:
        if an["kuyruk"] and any(x is None for x in an["isciler"]):
            h.append(f"t={an['t']}: kuyruk doluyken boş işçi var")
    defter = Defter(ayarlar)
    for s in sorted(satirlar, key=lambda s: (s["bitis_ms"], s["no"])):
        durum, kod = defter.uygula(talepler[s["no"] - 1])
        if durum != s["durum"] or kod != s.get("kod"):
            h.append(f"talep {s['no']}: bitiş sırasıyla yeniden uygulama farklı")
    oz = r["ozet"]
    if oz["tamam"] + oz["red"] != n or oz["toplam_bekleme_ms"] != sum(s["bekleme_ms"] for s in satirlar):
        h.append("özet tutarsız")
    return h


def simulasyon_testi(adet: int) -> None:
    rnd = random.Random(2026)
    t0 = time.perf_counter()
    for i in range(adet):
        b, metin = rastgele_senaryo(rnd, 80 if i % 4 == 0 else 25)   # her dördüncüsü kalabalık
        ayarlar, talepler = ayarlar_olustur(b), talepler_metinden(metin)
        r = simule_et(ayarlar, talepler, iz=True)
        ref = referans_simule(b, [json.loads(s) for s in metin.splitlines() if s.strip()])
        if r["sonuclar"] != ref:
            hatalar.append(f"senaryo {i}: referans simülatörden farklı ({b['politika']})")
            if len(hatalar) > 5:
                break
        for m in degismezler(b, ayarlar, talepler, r)[:3]:
            hatalar.append(f"senaryo {i}: {m}")
        if simule_et(ayarlar, talepler, iz=True) != r:
            hatalar.append(f"senaryo {i}: aynı girdi farklı çıktı")
    print(f"  {adet} rastgele senaryo: referans + değişmezler ({time.perf_counter() - t0:.1f} s)")


# ------------------------------------------------------------------ 3: canlı mod
def canli_testi(adet: int) -> None:
    rnd = random.Random(7)
    t0 = time.perf_counter()
    for i in range(adet):
        b, metin = rastgele_senaryo(rnd, 60)
        b["isci_sayisi"] = rnd.randint(1, 12)
        ayarlar = ayarlar_olustur(b)
        satirlar = [json.loads(s) for s in metin.splitlines() if s.strip()]
        for s in satirlar:
            s["islem_ms"] = rnd.randint(1, 4)          # canlı modda gerçek bekleme: kısa tut
        talepler = talepler_metinden("\n".join(json.dumps(s) for s in satirlar))
        kutu = {}
        th = threading.Thread(target=lambda: kutu.setdefault("g", canli_calistir(ayarlar, talepler)), daemon=True)
        th.start()
        th.join(20)
        if th.is_alive():
            hatalar.append(f"canlı senaryo {i}: 20 s içinde bitmedi (kilitlenme?)")
            break
        d = gunluk_denetle(ayarlar, talepler, kutu["g"])
        if not d["tutarli"]:
            hatalar.append(f"canlı senaryo {i}: {d['hatalar'][:2]}")
    print(f"  {adet} rastgele canlı çalıştırma: günlük tutarlılığı ({time.perf_counter() - t0:.1f} s)")


# ------------------------------------------------------------------ 4: web API
def bos_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def web_testi(adet: int) -> None:
    port = bos_port()
    proc = subprocess.Popen([sys.executable, os.path.join(KOK, "web", "sunucu_web.py"), "--port", str(port)],
                            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    taban = f"http://127.0.0.1:{port}"
    try:
        for _ in range(50):
            try:
                urllib.request.urlopen(taban + "/api/ornekler", timeout=1)
                break
            except OSError:
                time.sleep(0.1)

        def gonder(yol, govde, ham=False):
            veri = govde if ham else json.dumps(govde).encode()
            istek = urllib.request.Request(taban + yol, data=veri, headers={"Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(istek, timeout=30) as c:
                    return c.status, json.loads(c.read())
            except urllib.error.HTTPError as e:
                return e.code, json.loads(e.read() or b"{}")

        rnd = random.Random(11)
        for i in range(adet):
            b, metin = rastgele_senaryo(rnd)
            kod, cevap = gonder("/api/simule", {"baslangic": json.dumps(b), "talepler": metin})
            beklenen = simule_et(ayarlar_olustur(b), talepler_metinden(metin))
            kontrol(kod == 200 and cevap["sonuclar"] == beklenen["sonuclar"], f"web senaryo {i}: /api/simule farklı")
            kod, cevap = gonder("/api/karsilastir", {"baslangic": json.dumps(b), "talepler": metin})
            kontrol(kod == 200 and set(cevap["ozetler"]) == set(POLITIKALAR), f"web senaryo {i}: /api/karsilastir")

        gecerli = json.dumps(rastgele_senaryo(random.Random(1))[0])
        bozuklar = [
            ("bozuk JSON gövde", b"{bozuk", True),
            ("eksik alan", {"talepler": ""}, False),
            ("bozuk başlangıç", {"baslangic": "{", "talepler": ""}, False),
            ("bozuk talep satırı", {"baslangic": gecerli, "talepler": "{x"}, False),
            ("kuantum 0", {"baslangic": gecerli, "talepler": "", "parametreler": {"kuantum_ms": 0}}, False),
            ("negatif bağlam", {"baslangic": gecerli, "talepler": "", "parametreler": {"baglam_ms": -1}}, False),
            ("işçi sayısı metin", {"baslangic": gecerli, "talepler": "", "parametreler": {"isci_sayisi": "iki"}}, False),
            ("bilinmeyen politika", {"baslangic": gecerli, "talepler": "", "parametreler": {"politika": "LIFO"}}, False),
            ("başlangıç dizi", {"baslangic": "[1,2]", "talepler": ""}, False),
            ("talep varis yok", {"baslangic": gecerli, "talepler": '{"islem_ms":3,"tur":"iptal"}'}, False),
        ]
        for ad, govde, ham in bozuklar:
            for yol in ("/api/simule", "/api/karsilastir", "/api/canli/baslat"):
                kod, cevap = gonder(yol, govde, ham)
                kontrol(kod in (400, 500) and "hata" in cevap, f"web {yol} {ad}: hata JSON bekleniyordu, gelen {kod}")
        kod, _ = gonder("/api/simule", {"baslangic": gecerli, "talepler": ""})
        kontrol(kod == 200, "web: boş talep dosyası 200 dönmeli")
        try:
            urllib.request.urlopen(taban + "/../sunucu/model.py", timeout=2)
            hatalar.append("web: statik dosya dizin dışına çıkabiliyor")
        except urllib.error.HTTPError as e:
            kontrol(e.code == 404, "web: dizin dışı istek 404 olmalı")
        kontrol(proc.poll() is None, "web sunucusu hatalı girdiler sonrası çöktü")
    finally:
        proc.terminate()
        hata_cikti = proc.stderr.read().decode(errors="replace")
        kontrol("Traceback" not in hata_cikti, "web sunucusu konsola hata yazdı:\n" + hata_cikti[-800:])
    print(f"  web API: {adet} senaryo + {len(bozuklar) * 3} hatalı istek")


# ------------------------------------------------------------------ 5: komut satırı
def cli_testi() -> None:
    import tempfile
    d = tempfile.mkdtemp()
    b = os.path.join(KOK, "testler", "01_ornek_senaryo", "baslangic.json")
    t = os.path.join(KOK, "testler", "01_ornek_senaryo", "talepler.jsonl")
    beklenen = open(os.path.join(KOK, "testler", "01_ornek_senaryo", "beklenen.jsonl"), encoding="utf-8").read().split()

    def cli(*a):
        return subprocess.run([sys.executable, os.path.join(KOK, "calistir.py"), *a],
                              capture_output=True, text=True, encoding="utf-8")

    metin = open(t, encoding="utf-8").read()
    bom_crlf = os.path.join(d, "bom_crlf.jsonl")
    with open(bom_crlf, "w", encoding="utf-8-sig", newline="") as f:
        f.write("\r\n\r\n".join(metin.splitlines()) + "\r\n\r\n")
    r = cli(b, bom_crlf)
    kontrol(r.returncode == 0 and r.stdout.split() == beklenen, "CLI: BOM + CRLF + boş satırlı dosya farklı sonuç")
    bos = os.path.join(d, "bos.jsonl")
    open(bos, "w").close()
    r = cli(b, bos)
    kontrol(r.returncode == 0 and json.loads(r.stdout)["ozet"]["tamam"] == 0, "CLI: boş talep dosyası")
    r = cli(b, bos, "--canli")
    kontrol(r.returncode == 0 and r.stdout.strip() == "", "CLI: boş dosya canlı mod")
    kontrol("\r" not in cli(b, t).stdout, "CLI: çıktıda CRLF var")
    print("  komut satırı: BOM, CRLF, boş satır, boş dosya")


if __name__ == "__main__":
    t0 = time.perf_counter()
    print("Rastgele testler" + (" (hızlı)" if HIZLI else ""))
    simulasyon_testi(400 if HIZLI else 5000)
    canli_testi(40 if HIZLI else 400)
    web_testi(20 if HIZLI else 200)
    cli_testi()
    print(f"\n{'HATA YOK' if not hatalar else f'{len(hatalar)} HATA'} ({time.perf_counter() - t0:.0f} s)")
    for h in hatalar[:30]:
        print("  -", h)
    sys.exit(1 if hatalar else 0)
