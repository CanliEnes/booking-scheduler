"""07_buyuk_senaryo klasörünü sabit tohumla (seed) üretir: 200 talep, 4 işçi.

Amaç: zaman çizelgesinin çok talepte okunabilirliği, canlı modda yarışın
görülmesi ve başarım ölçümü. Beklenen sonuç dosyası elle değil, doğrulanmış
simülatörle üretilmiştir (gerileme / regresyon testi olarak kullanılır).
"""
import json
import os
import random
import sys

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, KOK)
from sunucu.model import ayarlar_olustur, talepler_metinden  # noqa: E402
from sunucu.simulasyon import simule_et  # noqa: E402

rnd = random.Random(2026)
D = os.path.join(KOK, "testler", "07_buyuk_senaryo")
os.makedirs(D, exist_ok=True)
baslangic = {
    "politika": "RR", "isci_sayisi": 4, "kuantum_ms": 20, "baglam_ms": 5, "yaslanma_ms": 50,
    "roller": {"OGRENCI": {"oncelik": 1, "kota": 2}, "ARASTIRMACI": {"oncelik": 2, "kota": 4},
               "TEKNISYEN": {"oncelik": 3, "kota": 6}},
    "kaynaklar": [{"id": "ODA-1", "slot_sayisi": 16}, {"id": "ODA-2", "slot_sayisi": 16},
                  {"id": "LAB-1", "slot_sayisi": 12}, {"id": "LAB-2", "slot_sayisi": 12},
                  {"id": "GPU-1", "slot_sayisi": 8}],
    "kullanicilar": ([{"id": f"o{i}", "rol": "OGRENCI"} for i in range(1, 41)]
                     + [{"id": f"a{i}", "rol": "ARASTIRMACI"} for i in range(1, 13)]
                     + [{"id": f"t{i}", "rol": "TEKNISYEN"} for i in range(1, 7)]),
}
kaynaklar = [(k["id"], k["slot_sayisi"]) for k in baslangic["kaynaklar"]]
kullanicilar = [u["id"] for u in baslangic["kullanicilar"]]
satirlar = []
onceki_rez = []   # iptaller çoğunlukla daha önce istenmiş bir slotu hedefler
while len(satirlar) < 200:
    varis = rnd.randrange(0, 1500)
    islem = rnd.choice([5, 10, 10, 15, 20, 30, 40, 60, 80])
    u = rnd.choice(kullanicilar)
    r = rnd.random()
    if r < 0.65:
        k, n = rnd.choice(kaynaklar)
        satir = {"varis_ms": varis, "islem_ms": islem, "tur": "rezervasyon", "kullanici": u, "kaynak": k, "slot": rnd.randint(1, n)}
        onceki_rez.append(satir)
    elif r < 0.85:
        secim = rnd.sample([(k, s) for k, n in kaynaklar for s in range(1, n + 1)], rnd.choice([2, 2, 3]))
        satir = {"varis_ms": varis, "islem_ms": islem, "tur": "paket", "kullanici": u,
                 "kalemler": [{"kaynak": k, "slot": s} for k, s in secim]}
    elif onceki_rez:
        hedef = rnd.choice(onceki_rez)
        satir = {"varis_ms": max(varis, hedef["varis_ms"] + 200), "islem_ms": islem, "tur": "iptal",
                 "kullanici": hedef["kullanici"], "kaynak": hedef["kaynak"], "slot": hedef["slot"]}
    else:
        continue
    satirlar.append(json.dumps(satir, separators=(",", ":")))

with open(os.path.join(D, "baslangic.json"), "w", encoding="utf-8", newline="\n") as f:
    json.dump(baslangic, f, ensure_ascii=False, indent=1)
with open(os.path.join(D, "talepler.jsonl"), "w", encoding="utf-8", newline="\n") as f:
    f.write("\n".join(satirlar) + "\n")
sonuc = simule_et(ayarlar_olustur(baslangic), talepler_metinden("\n".join(satirlar)))
with open(os.path.join(D, "beklenen.jsonl"), "w", encoding="utf-8", newline="\n") as f:
    for s in sonuc["sonuclar"]:
        f.write(json.dumps(s, separators=(",", ":")) + "\n")
    f.write(json.dumps({"ozet": sonuc["ozet"]}, separators=(",", ":")) + "\n")
print("07_buyuk_senaryo:", sonuc["ozet"])
