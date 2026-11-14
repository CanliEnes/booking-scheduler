"""Canlı mod: gerçek iş parçacıkları ve ince taneli kilitler (K9).

Kilit tasarımı
--------------
* Her kullanıcının ve her slotun KENDİ kilidi vardır; tüm veriyi koruyan
  tek bir genel kilit yoktur. Farklı kullanıcılara ve farklı slotlara
  yönelik iki talep birbirini beklemez (K9.3).
* Bir talep, etkisini uygulamadan önce dokunacağı kullanıcı ve slot
  kilitlerini Defter.kilit_anahtarlari() ile belirlenen GLOBAL SIRADA alır.
  Herkes aynı sırayla kilitlediği için döngüsel bekleme olamaz; bu da
  kilitlenmeyi (deadlock) imkânsız kılar (K9.4).
* islem_ms kadarlık gerçek bekleme (time.sleep) hiçbir kilit tutulmadan
  yapılır (K9.2).
* Sıra numarası (sira) talebin kilitleri TUTULURKEN verilir. Aynı veriye
  dokunan iki talep kilitler yüzünden zaten art arda uygulandığından,
  günlükteki sıraları da gerçek uygulama sıralarıyla aynıdır. Bu yüzden
  günlük sira sırasıyla tek iş parçacığında yeniden işlendiğinde aynı
  sonuçlar çıkar (K9.5).
* Kilit sırası: kuyruk_kilidi ve sira_kilidi her zaman EN İÇTE ve kısa
  süreli tutulur; içlerinde başka kilit istenmez.
"""
from __future__ import annotations

import json
import threading
import time

from .kurallar import Defter, TAMAM
from .model import Ayarlar


def canli_calistir(ayarlar: Ayarlar, talep_listesi: list, yaz=None, ilerleme=None) -> list:
    """Talepleri isci_sayisi kadar iş parçacığıyla işler; günlük satırlarını döndürür.

    yaz(satir_dict): her uygulanan talep için (sira sırasıyla) çağrılır.
    ilerleme(islenen_sayi): arayüzün sayaç güncellemesi için.
    """
    defter = Defter(ayarlar)
    kullanici_kilitleri = {u: threading.Lock() for u in defter.elde}
    slot_kilitleri = {ks: threading.Lock() for ks in defter.sahip}

    def kilit(anahtar):
        if anahtar[0] == "K":
            return kullanici_kilitleri[anahtar[1]]
        return slot_kilitleri[(anahtar[1], anahtar[2])]

    kuyruk = list(talep_listesi)           # talep numarası sırasıyla ortak kuyruk (K9.1)
    kuyruk_kilidi = threading.Lock()
    siradaki = [0]
    sira_kilidi = threading.Lock()
    sira = [0]
    gunluk: list = []

    def isci(isci_no: int):
        while True:
            with kuyruk_kilidi:                     # kuyruktan bir sonraki talebi al
                if siradaki[0] >= len(kuyruk):
                    return
                talep = kuyruk[siradaki[0]]
                siradaki[0] += 1

            time.sleep(talep.islem_ms / 1000)       # gerçek işlem süresi: KİLİT YOK

            kilitler = [kilit(a) for a in defter.kilit_anahtarlari(talep)]
            for k in kilitler:                      # global sırayla kilitle
                k.acquire()
            try:
                durum, kod = defter.uygula(talep)   # K7 + K8
                with sira_kilidi:
                    sira[0] += 1
                    satir = {"sira": sira[0], "no": talep.no, "isci": isci_no, "durum": durum}
                    if kod:
                        satir["kod"] = kod
                    gunluk.append(satir)
                    if yaz:
                        yaz(satir)
                    if ilerleme:
                        ilerleme(sira[0])
            finally:
                for k in reversed(kilitler):
                    k.release()

    is_parcaciklari = [threading.Thread(target=isci, args=(i + 1,), daemon=True)
                       for i in range(ayarlar.isci_sayisi)]
    for th in is_parcaciklari:
        th.start()
    for th in is_parcaciklari:
        th.join()
    return gunluk


def gunluk_denetle(ayarlar: Ayarlar, talep_listesi: list, gunluk: list) -> dict:
    """K9.5: günlüğü sira sırasıyla tek iş parçacığında yeniden işler ve karşılaştırır."""
    hatalar = []
    talepler = {t.no: t for t in talep_listesi}

    siralar = [s.get("sira") for s in gunluk]
    if sorted(siralar) != list(range(1, len(gunluk) + 1)):
        hatalar.append("sira alanı 1'den başlayıp boşluksuz artmıyor")
    numaralar = [s.get("no") for s in gunluk]
    eksik = sorted(set(talepler) - set(numaralar))
    fazla = sorted({no for no in numaralar if numaralar.count(no) > 1} | (set(numaralar) - set(talepler)))
    if eksik:
        hatalar.append(f"günlükte olmayan talepler: {eksik[:10]}")
    if fazla:
        hatalar.append(f"birden fazla geçen ya da tanımsız talepler: {fazla[:10]}")

    defter = Defter(ayarlar)
    uyusmayan = 0
    for satir in sorted(gunluk, key=lambda s: s.get("sira", 0)):
        talep = talepler.get(satir.get("no"))
        if talep is None:
            continue
        durum, kod = defter.uygula(talep)
        if durum != satir.get("durum") or kod != satir.get("kod"):
            uyusmayan += 1
            if uyusmayan <= 10:
                hatalar.append(f"sira {satir.get('sira')} (talep {talep.no}): günlükte "
                               f"{satir.get('durum')}/{satir.get('kod')}, yeniden işlemede {durum}/{kod}")
    return {
        "tutarli": not hatalar,
        "hatalar": hatalar,
        "uyusmayan": uyusmayan,
        "satir": len(gunluk),
        "tamam": sum(1 for s in gunluk if s.get("durum") == TAMAM),
        "red": sum(1 for s in gunluk if s.get("durum") != TAMAM),
    }


def gunluk_metinden(metin: str) -> list:
    return [json.loads(s) for s in metin.splitlines() if s.strip()]
