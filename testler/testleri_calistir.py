"""Tüm testleri çalıştırır:  python testler/testleri_calistir.py

1. Simülasyon: her senaryo klasöründe calistir.py komut satırından (gizli
   testlerdeki gibi) çalıştırılır; her satır beklenen satırla ALAN ALAN
   karşılaştırılır. Fazladan alan hata değildir, eksik/farklı alan hatadır.
2. Canlı mod: her senaryo art arda çalıştırılır ve günlük K9.5'e göre
   denetlenir (sira sırasıyla yeniden işleme aynı sonucu vermeli).
3. Kilit testleri: kilitlenme olmaması, beklemenin kilitsiz yapılması,
   farklı kullanıcı/slot taleplerinin birbirini beklememesi.
4. Parametre bağımsızlığı: başlangıç dosyası değişince kod değişmeden
   davranış değişmeli.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEST_DIZINI = os.path.join(KOK, "testler")
sys.path.insert(0, KOK)

from sunucu.canli import canli_calistir, gunluk_denetle, gunluk_metinden  # noqa: E402
from sunucu.kurallar import Defter  # noqa: E402
from sunucu.model import ayarlar_metinden, dosya_oku, talepler_metinden, ayarlar_olustur  # noqa: E402
from sunucu.simulasyon import simule_et  # noqa: E402

basarili = 0
basarisiz = 0


def sonuc(ad: str, gecti: bool, ayrinti: str = "") -> None:
    global basarili, basarisiz
    if gecti:
        basarili += 1
        print(f"  GECTI  {ad}")
    else:
        basarisiz += 1
        print(f"  KALDI  {ad}  {ayrinti}")


def senaryolar() -> list:
    return sorted(d for d in os.listdir(TEST_DIZINI)
                  if os.path.isfile(os.path.join(TEST_DIZINI, d, "talepler.jsonl")))


def satirlari_karsilastir(uretilen: list, beklenen: list) -> list:
    hatalar = []
    if len(uretilen) != len(beklenen):
        hatalar.append(f"satır sayısı {len(uretilen)} (beklenen {len(beklenen)})")
    for i, (u, b) in enumerate(zip(uretilen, beklenen), 1):
        for alan, deger in b.items():
            if alan not in u:
                hatalar.append(f"satır {i}: '{alan}' eksik")
            elif u[alan] != deger or type(u[alan]) is not type(deger):
                hatalar.append(f"satır {i}: {alan}={u[alan]!r} (beklenen {deger!r})")
    return hatalar


def cli(*argumanlar) -> str:
    sonuc_ = subprocess.run([sys.executable, os.path.join(KOK, "calistir.py"), *argumanlar],
                            capture_output=True, text=True, encoding="utf-8", timeout=120)
    if sonuc_.returncode not in (0, 1):
        raise RuntimeError(sonuc_.stderr)
    return sonuc_.stdout


def simulasyon_testleri() -> None:
    print("1) Simülasyon modu (komut satırı, alan alan karşılaştırma)")
    for ad in senaryolar():
        d = os.path.join(TEST_DIZINI, ad)
        beklenen_yol = os.path.join(d, "beklenen.jsonl")
        if not os.path.exists(beklenen_yol):
            continue
        cikti = cli(os.path.join(d, "baslangic.json"), os.path.join(d, "talepler.jsonl"))
        uretilen = [json.loads(s) for s in cikti.splitlines() if s.strip()]
        beklenen = [json.loads(s) for s in dosya_oku(beklenen_yol).splitlines() if s.strip()]
        hatalar = satirlari_karsilastir(uretilen, beklenen)
        sonuc(f"{ad} ({len(beklenen) - 1} talep)", not hatalar, "; ".join(hatalar[:5]))


def politika_tablosu_testi() -> None:
    """Örnek senaryo: aynı talepler dört politikada (docs/KURALLAR.md, örnek tablo)."""
    print("2) Örnek senaryo dört politikada (kural belgesindeki tablo)")
    d = os.path.join(TEST_DIZINI, "01_ornek_senaryo")
    ayarlar = ayarlar_metinden(dosya_oku(os.path.join(d, "baslangic.json")))
    talepler = talepler_metinden(dosya_oku(os.path.join(d, "talepler.jsonl")))
    tablo = {  # talep no -> politika -> sonuç
        1: {"FCFS": "SLOT_DOLU", "SJF": "SLOT_DOLU", "ONCELIK": "SLOT_DOLU", "RR": "TAMAM"},
        3: {"FCFS": "TAMAM", "SJF": "SLOT_DOLU", "ONCELIK": "TAMAM", "RR": "SLOT_DOLU"},
        4: {"FCFS": "SLOT_DOLU", "SJF": "TAMAM", "ONCELIK": "SLOT_DOLU", "RR": "TAMAM"},
        5: {"FCFS": "TAMAM", "SJF": "KOTA_DOLU", "ONCELIK": "TAMAM", "RR": "KOTA_DOLU"},
    }
    toplam_bekleme = {"FCFS": 195, "SJF": 140, "ONCELIK": 210, "RR": 225}
    ayni = {2: "TAMAM", 6: "KOTA_DOLU", 7: "TAMAM", 8: "TAMAM"}
    for politika, beklenen_bekleme in toplam_bekleme.items():
        r = simule_et(ayarlar.degistir(politika=politika), talepler)
        kodlar = {s["no"]: s.get("kod", s["durum"]) for s in r["sonuclar"]}
        hatalar = [f"talep {no}: {kodlar[no]}" for no, satir in tablo.items() if kodlar[no] != satir[politika]]
        hatalar += [f"talep {no}: {kodlar[no]}" for no, k in ayni.items() if kodlar[no] != k]
        if r["ozet"]["toplam_bekleme_ms"] != beklenen_bekleme:
            hatalar.append(f"toplam bekleme {r['ozet']['toplam_bekleme_ms']}")
        sonuc(f"{politika}: toplam bekleme {beklenen_bekleme} ms ve sonuç kodları", not hatalar, "; ".join(hatalar))


def canli_testleri() -> None:
    print("3) Canlı mod (günlük tutarlılığı, K9.5)")
    for ad in senaryolar():
        d = os.path.join(TEST_DIZINI, ad)
        bas, tal = os.path.join(d, "baslangic.json"), os.path.join(d, "talepler.jsonl")
        tamamlar, hatalar = set(), []
        tekrar = 3 if ad.startswith("07") else 5
        for _ in range(tekrar):
            gunluk_metni = cli(bas, tal, "--canli")
            ayarlar = ayarlar_metinden(dosya_oku(bas))
            rapor = gunluk_denetle(ayarlar, talepler_metinden(dosya_oku(tal)), gunluk_metinden(gunluk_metni))
            tamamlar.add(rapor["tamam"])
            hatalar += rapor["hatalar"]
        sonuc(f"{ad}: {tekrar} çalıştırma, kabul sayıları {sorted(tamamlar)}", not hatalar, "; ".join(hatalar[:3]))

    # Bozuk günlük yakalanmalı (denetleyicinin kendisinin testi).
    d = os.path.join(TEST_DIZINI, "01_ornek_senaryo")
    ayarlar = ayarlar_metinden(dosya_oku(os.path.join(d, "baslangic.json")))
    talepler = talepler_metinden(dosya_oku(os.path.join(d, "talepler.jsonl")))
    gunluk = canli_calistir(ayarlar, talepler)
    bozuk = [dict(s) for s in gunluk]
    bozuk[0]["durum"] = "RED" if bozuk[0]["durum"] == "TAMAM" else "TAMAM"
    eksik = gunluk[:-1]
    sonuc("denetleyici bozuk durum ve eksik satırı yakalıyor",
          not gunluk_denetle(ayarlar, talepler, bozuk)["tutarli"]
          and not gunluk_denetle(ayarlar, talepler, eksik)["tutarli"])


def kilit_testleri() -> None:
    print("4) Kilit tasarımı")
    roller = {"OGRENCI": {"oncelik": 1, "kota": 50}}
    kullanicilar = [{"id": f"u{i}", "rol": "OGRENCI"} for i in range(6)]
    kaynaklar = [{"id": "A", "slot_sayisi": 3}, {"id": "B", "slot_sayisi": 3}]
    ayarlar = ayarlar_olustur({"politika": "FCFS", "isci_sayisi": 8, "kuantum_ms": 10, "baglam_ms": 0,
                               "yaslanma_ms": 50, "roller": roller, "kaynaklar": kaynaklar,
                               "kullanicilar": kullanicilar})

    # (a) Kilitlenme: paketler kalemleri TERS sırada ister (A1,B1) ve (B1,A1)...
    satirlar = []
    for i in range(300):
        ks = [{"kaynak": "A", "slot": 1 + i % 3}, {"kaynak": "B", "slot": 1 + (i // 3) % 3}]
        if i % 2:
            ks.reverse()
        tur = ("paket", "iptal")[i % 5 == 4]
        satir = {"varis_ms": 0, "islem_ms": 1, "tur": tur, "kullanici": f"u{i % 6}"}
        if tur == "paket":
            satir["kalemler"] = ks
        else:
            satir.update(ks[0])
        satirlar.append(json.dumps(satir))
    talepler = talepler_metinden("\n".join(satirlar))
    bitti = threading.Event()
    sonuc_kutusu = {}

    def calis():
        sonuc_kutusu["g"] = canli_calistir(ayarlar, talepler)
        bitti.set()
    threading.Thread(target=calis, daemon=True).start()
    zamaninda = bitti.wait(timeout=30)
    tutarli = zamaninda and gunluk_denetle(ayarlar, talepler, sonuc_kutusu["g"])["tutarli"]
    sonuc("ters sırada kalem isteyen 300 talep: kilitlenme yok, günlük tutarlı", tutarli)

    # (b) islem_ms beklemesi kilitsiz: aynı slotu isteyen 8 talep x 200 ms, 8 işçi.
    ayni = talepler_metinden("\n".join(json.dumps({"varis_ms": 0, "islem_ms": 200, "tur": "rezervasyon",
                                                   "kullanici": f"u{i % 6}", "kaynak": "A", "slot": 1})
                                       for i in range(8)))
    t0 = time.perf_counter()
    canli_calistir(ayarlar, ayni)
    sure = time.perf_counter() - t0
    sonuc(f"aynı slota 8x200 ms talep paralel bekledi ({sure * 1000:.0f} ms < 1000 ms)", sure < 1.0)

    # (c) Farklı kullanıcı + farklı slot -> ortak kilit anahtarı yok (birbirini beklemez).
    defter = Defter(ayarlar)
    t1, t2 = talepler_metinden(
        '{"varis_ms":0,"islem_ms":1,"tur":"rezervasyon","kullanici":"u1","kaynak":"A","slot":1}\n'
        '{"varis_ms":0,"islem_ms":1,"tur":"paket","kullanici":"u2","kalemler":[{"kaynak":"A","slot":2},{"kaynak":"B","slot":1}]}')
    ortak = set(defter.kilit_anahtarlari(t1)) & set(defter.kilit_anahtarlari(t2))
    sonuc("farklı kullanıcı/slot talepleri ortak kilit kullanmıyor", not ortak)
    anahtarlar = defter.kilit_anahtarlari(t2)
    sonuc("kilit anahtarları global sırada (K < S, kaynak, slot)", anahtarlar == sorted(anahtarlar))


def parametre_testi() -> None:
    print("5) Parametre bağımsızlığı (kod değişmeden yeni değer)")
    d = os.path.join(TEST_DIZINI, "01_ornek_senaryo")
    veri = json.loads(dosya_oku(os.path.join(d, "baslangic.json")))
    talepler = talepler_metinden(dosya_oku(os.path.join(d, "talepler.jsonl")))
    taban = simule_et(ayarlar_olustur(veri), talepler)["ozet"]
    veri2 = dict(veri, kuantum_ms=50, baglam_ms=0)
    yeni = simule_et(ayarlar_olustur(veri2), talepler)["ozet"]
    sonuc(f"kuantum 20->50, bağlam 5->0: toplam süre {taban['toplam_sure_ms']} -> {yeni['toplam_sure_ms']}",
          yeni != taban)
    veri3 = json.loads(json.dumps(veri))
    veri3["roller"]["OGRENCI"]["kota"] = 3
    r = {s["no"]: s for s in simule_et(ayarlar_olustur(veri3), talepler)["sonuclar"]}
    sonuc("öğrenci kotası 2->3: talep 5 artık TAMAM", r[5]["durum"] == "TAMAM")


if __name__ == "__main__":
    t0 = time.perf_counter()
    simulasyon_testleri()
    politika_tablosu_testi()
    canli_testleri()
    kilit_testleri()
    parametre_testi()
    print(f"\nSonuç: {basarili} geçti, {basarisiz} kaldı ({time.perf_counter() - t0:.1f} s)")
    sys.exit(1 if basarisiz else 0)
