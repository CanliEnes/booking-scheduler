"""Simülasyon modu: sanal zamanla çalışan olay döngüsü (K2–K6).

Zaman milisaniyedir ve gerçek saatten bağımsızdır. Döngü bir olay anından
bir sonrakine atlar. Olay anları: bir parçanın bittiği anlar ve taleplerin
varış zamanları. Aynı girdi her zaman aynı çıktıyı verir.
"""
from __future__ import annotations

import heapq
from collections import deque
from dataclasses import dataclass

from .kurallar import Defter, TAMAM
from .model import Ayarlar, Talep


@dataclass
class Isci:
    no: int
    talep: int | None = None   # şu an üzerinde çalıştığı talep (bağlam değişimi dahil)
    parca_ms: int = 0          # o parçada yapılacak iş miktarı
    bitis: int | None = None   # parçanın bittiği an (bir olay anı)
    son: int | None = None     # en son çalıştırdığı talep (K4)


def secim_anahtari(ayarlar: Ayarlar, talep: Talep, t: int):
    """K3: kuyruktan seçim sırası. Anahtarı EN KÜÇÜK olan talep seçilir.

    RR için kuyruk sırası kullanıldığından bu fonksiyon çağrılmaz.
    """
    p = ayarlar.politika
    if p == "FCFS":
        return (talep.varis_ms, talep.no)
    if p == "SJF":
        return (talep.islem_ms, talep.varis_ms, talep.no)
    if p == "ONCELIK":
        return (-etkin_oncelik(ayarlar, talep, t), talep.varis_ms, talep.no)
    raise ValueError(p)


def etkin_oncelik(ayarlar: Ayarlar, talep: Talep, t: int) -> int:
    """etkin öncelik = rol önceliği + ⌊(t − varış) / yaslanma_ms⌋ (K3)."""
    return ayarlar.rol_onceligi(talep.kullanici) + (t - talep.varis_ms) // ayarlar.yaslanma_ms


class HazirKuyruk:
    """Hazır kuyruk (K2). Seçim K3'e göre; büyük dosyalarda da hızlı olsun diye:

    * RR: kuyruk sırası (FIFO) -> deque.
    * FCFS / SJF: anahtar zamanla değişmez -> tek bir yığın (heap), O(log n).
    * ONCELIK: etkin öncelik zamanla artar, ama AYNI rol önceliğindeki
      talepler arasında en erken gelen her zaman en yüksek etkin önceliğe
      sahiptir (eşitlikte de varış/numara sırası onu seçer). Bu yüzden her
      rol önceliği için (varis, no) yığını tutulur; seçimde yalnızca
      grupların başları karşılaştırılır. Sonuç, tüm kuyruğu taramakla aynıdır.
    """

    def __init__(self, ayarlar: Ayarlar, talepler: dict):
        self.ayarlar, self.talepler, self.politika = ayarlar, talepler, ayarlar.politika
        self.fifo: deque = deque()
        self.yiginlar: dict = {}
        self.sayi = 0

    def __len__(self) -> int:
        return self.sayi

    def ekle(self, no: int) -> None:
        self.sayi += 1
        t = self.talepler[no]
        if self.politika == "RR":
            self.fifo.append(no)
        elif self.politika == "FCFS":
            heapq.heappush(self.yiginlar.setdefault(0, []), (t.varis_ms, no))
        elif self.politika == "SJF":
            heapq.heappush(self.yiginlar.setdefault(0, []), (t.islem_ms, t.varis_ms, no))
        else:
            grup = self.ayarlar.rol_onceligi(t.kullanici)
            heapq.heappush(self.yiginlar.setdefault(grup, []), (t.varis_ms, no))

    def al(self, t: int) -> int:
        """Politikaya göre sıradaki talebi kuyruktan çıkarır."""
        self.sayi -= 1
        if self.politika == "RR":
            return self.fifo.popleft()
        if self.politika != "ONCELIK":
            return heapq.heappop(self.yiginlar[0])[-1]
        en_iyi = None
        for grup, yigin in self.yiginlar.items():
            if yigin:
                varis, no = yigin[0]
                anahtar = secim_anahtari(self.ayarlar, self.talepler[no], t)
                if en_iyi is None or anahtar < en_iyi[0]:
                    en_iyi = (anahtar, grup)
        return heapq.heappop(self.yiginlar[en_iyi[1]])[1]

    def sirali(self, t: int) -> list:
        """Kuyruğun t anındaki seçilme sırası (yalnızca arayüzde gösterim için)."""
        if self.politika == "RR":
            return list(self.fifo)
        elemanlar = [x[-1] for yigin in self.yiginlar.values() for x in yigin]
        return sorted(elemanlar, key=lambda no: secim_anahtari(self.ayarlar, self.talepler[no], t))


def simule_et(ayarlar: Ayarlar, talep_listesi: list, iz: bool = False) -> dict:
    """Talepleri seçilen politikayla işler.

    Dönüş: {"sonuclar": [...], "ozet": {...}} ve iz=True ise arayüz için
    {"parcalar": [...], "anlar": [...]} (zaman çizelgesi ve zamanda gezinme).
    """
    talepler = {t.no: t for t in talep_listesi}
    n = len(talep_listesi)
    defter = Defter(ayarlar)
    rr = ayarlar.politika == "RR"

    varis_sirasi = sorted(talep_listesi, key=lambda t: (t.varis_ms, t.no))
    vi = 0                                       # sıradaki varış indeksi
    kalan = {t.no: t.islem_ms for t in talep_listesi}
    baslama: dict = {}
    sonuclar: dict = {}
    isciler = [Isci(no=i + 1) for i in range(ayarlar.isci_sayisi)]
    kuyruk = HazirKuyruk(ayarlar, talepler)      # hazır kuyruk (talep numaraları)
    baglam_sayisi = 0

    parcalar: list = []                          # iz: her parça ve bağlam değişimi
    son_parca: dict = {}                         # talep no -> son çalışma parçasının indeksi
    anlar: list = []                             # iz: her olay anındaki durum

    while len(sonuclar) < n:
        # Sonraki olay anı: en erken parça bitişi veya varış.
        adaylar = [w.bitis for w in isciler if w.talep is not None]
        if vi < n:
            adaylar.append(varis_sirasi[vi].varis_ms)
        t = min(adaylar)

        # 1) Bu anda biten parçalar. Biten talepler numara sırasıyla sonuçlanır (K5).
        bitenler, ayrilanlar = [], []
        for w in isciler:
            if w.talep is not None and w.bitis == t:
                kalan[w.talep] -= w.parca_ms
                if kalan[w.talep] == 0:
                    bitenler.append((w.talep, w.no))
                else:
                    ayrilanlar.append(w.talep)    # RR: kuyruğa dönmek üzere ayrılır
                w.talep, w.bitis = None, None
        for no, isci_no in sorted(bitenler):
            talep = talepler[no]
            durum, kod = defter.uygula(talep)
            satir = {"no": no, "isci": isci_no, "baslama_ms": baslama[no], "bitis_ms": t,
                     "bekleme_ms": t - talep.varis_ms - talep.islem_ms, "durum": durum}
            if kod:
                satir["kod"] = kod
            sonuclar[no] = satir
            if iz:
                parcalar[son_parca[no]]["durum"] = durum
                parcalar[son_parca[no]]["son"] = True

        # 2) Bu anda gelen talepler, numara sırasıyla kuyruğa.
        while vi < n and varis_sirasi[vi].varis_ms == t:
            kuyruk.ekle(varis_sirasi[vi].no)
            vi += 1

        # 3) Birinci adımda ayrılanlar, numara sırasıyla kuyruğun sonuna.
        for no in sorted(ayrilanlar):
            kuyruk.ekle(no)

        # 4) Boştaki işçiler, küçük numaradan başlayarak politikaya göre talep alır.
        for w in isciler:
            if w.talep is not None or not kuyruk:
                continue
            no = kuyruk.al(t)

            # K4: farklı bir talebe geçerken bağlam değişimi (ilk talepte yok).
            baglam = w.son is not None and w.son != no
            bas = t + (ayarlar.baglam_ms if baglam else 0)
            if baglam:
                baglam_sayisi += 1
                if iz and ayarlar.baglam_ms > 0:
                    parcalar.append({"isci": w.no, "no": no, "tur": "baglam", "bas": t, "bit": bas})

            is_miktari = min(ayarlar.kuantum_ms, kalan[no]) if rr else kalan[no]
            w.talep, w.parca_ms, w.bitis, w.son = no, is_miktari, bas + is_miktari, no
            baslama.setdefault(no, bas)
            if iz:
                son_parca[no] = len(parcalar)
                parcalar.append({"isci": w.no, "no": no, "tur": "calisma", "bas": bas,
                                 "bit": bas + is_miktari,
                                 "kuantum": kalan[no] > is_miktari})

        if iz:
            sirali = kuyruk.sirali(t)
            anlar.append({
                "t": t,
                "kuyruk": sirali,
                "oncelikler": ({no: etkin_oncelik(ayarlar, talepler[no], t) for no in sirali}
                               if ayarlar.politika == "ONCELIK" else None),
                "isciler": [w.talep for w in isciler],
                "sahipler": defter.sahipler(),
                "sonuclanan": [no for no, _ in sorted(bitenler)],
            })

    satirlar = [sonuclar[no] for no in sorted(sonuclar)]
    beklemeler = [s["bekleme_ms"] for s in satirlar]
    ozet = {
        "toplam_sure_ms": max((s["bitis_ms"] for s in satirlar), default=0),
        "toplam_bekleme_ms": sum(beklemeler),
        "en_uzun_bekleme_ms": max(beklemeler, default=0),
        "baglam_degisimi": baglam_sayisi,
        "tamam": sum(1 for s in satirlar if s["durum"] == TAMAM),
        "red": sum(1 for s in satirlar if s["durum"] != TAMAM),
    }
    cikti = {"sonuclar": satirlar, "ozet": ozet}
    if iz:
        cikti["parcalar"] = parcalar
        cikti["anlar"] = anlar
    return cikti
