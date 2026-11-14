"""Rezervasyon kuralları (K7) ve doğrulama sırası (K8).

Defter, slot sahiplerini ve kullanıcıların elindeki slot sayısını tutar.
Simülasyon ve canlı mod AYNI defteri kullanır; böylece iki modda da
kurallar tek bir yerden gelir.

İş parçacığı notu (K9): sözlüklerin tüm anahtarları kurulumda bir kez
oluşturulur; sonradan yalnızca var olan anahtarın değeri değişir. Canlı
modda bir talep, dokunduğu kullanıcının ve slotların kilitlerini tuttuğu
için aynı anahtara iki iş parçacığı aynı anda yazmaz.
"""
from __future__ import annotations

from .model import Ayarlar, Talep

TAMAM = "TAMAM"
RED = "RED"


class Defter:
    def __init__(self, ayarlar: Ayarlar):
        self.ayarlar = ayarlar
        # (kaynak, slot) -> sahibi olan kullanıcı ya da None
        self.sahip = {(k, s): None for k, sayi in ayarlar.kaynaklar.items()
                      for s in range(1, sayi + 1)}
        # kullanıcı -> elindeki slot sayısı
        self.elde = {u: 0 for u in ayarlar.kullanicilar}

    # --- K8: doğrulama -------------------------------------------------------
    def denetle(self, t: Talep) -> str | None:
        """İlk başarısız adımın kodunu, her şey uygunsa None döndürür."""
        a = self.ayarlar
        if t.tur == "rezervasyon":
            if t.kullanici not in a.kullanicilar or not a.slot_gecerli(t.kaynak, t.slot):
                return "BULUNAMADI"
            if self.sahip[(t.kaynak, t.slot)] is not None:
                return "SLOT_DOLU"
            if self.elde[t.kullanici] + 1 > a.kota(t.kullanici):
                return "KOTA_DOLU"
            return None

        if t.tur == "paket":
            kalemler = list(t.kalemler)
            if len(kalemler) not in (2, 3) or len(set(kalemler)) != len(kalemler):
                return "GECERSIZ_PAKET"
            if t.kullanici not in a.kullanicilar or not all(a.slot_gecerli(k, s) for k, s in kalemler):
                return "BULUNAMADI"
            if any(self.sahip[ks] is not None for ks in kalemler):
                return "SLOT_DOLU"
            if self.elde[t.kullanici] + len(kalemler) > a.kota(t.kullanici):
                return "KOTA_DOLU"
            return None

        if t.tur == "iptal":
            if t.kullanici not in a.kullanicilar or not a.slot_gecerli(t.kaynak, t.slot):
                return "BULUNAMADI"
            if self.sahip[(t.kaynak, t.slot)] != t.kullanici:
                return "SAHIP_DEGIL"
            return None

        # K1: tanımsız tür denetlenmez; yine de programın çökmemesi için reddedilir.
        return "BULUNAMADI"

    # --- K7: uygulama --------------------------------------------------------
    def uygula(self, t: Talep) -> tuple:
        """Talebin etkisini uygular; (durum, kod) döndürür. kod TAMAM'da None'dır."""
        kod = self.denetle(t)
        if kod is not None:
            return RED, kod
        if t.tur == "iptal":
            self.sahip[(t.kaynak, t.slot)] = None
            self.elde[t.kullanici] -= 1          # iptal edilen slot kotadan düşer
        else:
            for ks in t.slotlar():               # paket: ya hepsi ya hiçbiri (denetim geçti)
                self.sahip[ks] = t.kullanici
            self.elde[t.kullanici] += len(t.slotlar())
        return TAMAM, None

    # --- canlı mod için kilit anahtarları -----------------------------------
    def kilit_anahtarlari(self, t: Talep) -> list:
        """Talebin okuyup yazabileceği verilerin kilit anahtarları, SABİT bir sırada.

        Kullanıcı anahtarları ('K', id), slot anahtarları ('S', kaynak, slot).
        Tüm iş parçacıkları kilitleri bu global sırayla aldığı için döngüsel
        bekleme oluşamaz; yani kilitlenme (deadlock) olmaz.
        Var olmayan kullanıcı/slot için kilit gerekmez: sonucu değişmeyen
        başlangıç verisine göre BULUNAMADI'dır.
        """
        anahtarlar = set()
        if t.kullanici in self.elde:
            anahtarlar.add(("K", t.kullanici))
        for k, s in t.slotlar():
            if (k, s) in self.sahip:
                anahtarlar.add(("S", k, s))
        return sorted(anahtarlar)

    def sahipler(self) -> dict:
        """Dolu slotlar: {"KAYNAK#slot": kullanıcı}."""
        return {f"{k}#{s}": u for (k, s), u in self.sahip.items() if u is not None}
