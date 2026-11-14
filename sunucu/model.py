"""Alan modeli: başlangıç dosyası (Ayarlar) ve talep dosyası (Talep) okuma.

Politika, parametreler, roller, kaynaklar ve kullanıcılar YALNIZCA başlangıç
dosyasından okunur; kodda sabit değer tutulmaz (docs/KURALLAR.md).
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field, replace

POLITIKALAR = ("FCFS", "SJF", "ONCELIK", "RR")


@dataclass(frozen=True)
class Rol:
    oncelik: int
    kota: int


@dataclass(frozen=True)
class Ayarlar:
    politika: str
    isci_sayisi: int
    kuantum_ms: int
    baglam_ms: int
    yaslanma_ms: int
    roller: dict          # rol adı -> Rol
    kaynaklar: dict       # kaynak id -> slot_sayisi
    kullanicilar: dict    # kullanıcı id -> rol adı
    ham: dict = field(default_factory=dict, compare=False, repr=False)

    # --- yardımcılar -------------------------------------------------------
    def rol_onceligi(self, kullanici: str) -> int:
        """K3: kullanıcısı tanımlı olmayan talebin rol önceliği 0'dır."""
        rol = self.roller.get(self.kullanicilar.get(kullanici))
        return rol.oncelik if rol else 0

    def kota(self, kullanici: str) -> int:
        rol = self.roller.get(self.kullanicilar.get(kullanici))
        return rol.kota if rol else 0

    def slot_gecerli(self, kaynak: str, slot) -> bool:
        """Kaynak var mı ve slot 1..slot_sayisi aralığında mı (K8 BULUNAMADI)."""
        sayi = self.kaynaklar.get(kaynak)
        return (sayi is not None and isinstance(slot, int)
                and not isinstance(slot, bool) and 1 <= slot <= sayi)

    def degistir(self, **parametreler) -> "Ayarlar":
        """Arayüzden gelen parametrelerle yeni bir Ayarlar döndürür (dosya değişmez)."""
        izinli = {"politika", "isci_sayisi", "kuantum_ms", "baglam_ms", "yaslanma_ms"}
        temiz = {k: v for k, v in parametreler.items() if k in izinli and v is not None}
        yeni = replace(self, **temiz)
        yeni.dogrula()
        return yeni

    def dogrula(self) -> None:
        """K1'deki parametre sınırları."""
        if self.politika not in POLITIKALAR:
            raise ValueError(f"politika {POLITIKALAR} değerlerinden biri olmalı: {self.politika!r}")
        for ad, alt in (("isci_sayisi", 1), ("kuantum_ms", 1), ("yaslanma_ms", 1), ("baglam_ms", 0)):
            deger = getattr(self, ad)
            if not isinstance(deger, int) or isinstance(deger, bool) or deger < alt:
                raise ValueError(f"{ad} {alt} veya daha büyük bir tam sayı olmalı: {deger!r}")


@dataclass(frozen=True)
class Talep:
    no: int               # talep dosyasındaki satır sırası, 1'den başlar (K1)
    varis_ms: int
    islem_ms: int
    tur: str              # rezervasyon | paket | iptal
    kullanici: str
    kaynak: str | None = None
    slot: int | None = None
    kalemler: tuple = ()  # paket: ((kaynak, slot), ...)

    def slotlar(self) -> list:
        """Talebin ilgilendiği (kaynak, slot) çiftleri."""
        if self.tur == "paket":
            return list(self.kalemler)
        return [(self.kaynak, self.slot)]

    def ozet(self) -> str:
        if self.tur == "paket":
            return " + ".join(f"{k}#{s}" for k, s in self.kalemler)
        return f"{self.kaynak}#{self.slot}"


# --- okuma ----------------------------------------------------------------

def ayarlar_olustur(veri: dict) -> Ayarlar:
    if not isinstance(veri, dict):
        raise ValueError("başlangıç dosyası bir JSON nesnesi ({...}) olmalı")
    roller = {ad: Rol(int(r["oncelik"]), int(r["kota"])) for ad, r in veri.get("roller", {}).items()}
    kaynaklar = {k["id"]: int(k["slot_sayisi"]) for k in veri.get("kaynaklar", [])}
    kullanicilar = {u["id"]: u.get("rol") for u in veri.get("kullanicilar", [])}
    ayarlar = Ayarlar(
        politika=veri["politika"],
        isci_sayisi=veri["isci_sayisi"],
        kuantum_ms=veri["kuantum_ms"],
        baglam_ms=veri["baglam_ms"],
        yaslanma_ms=veri["yaslanma_ms"],
        roller=roller, kaynaklar=kaynaklar, kullanicilar=kullanicilar, ham=veri,
    )
    ayarlar.dogrula()
    return ayarlar


def talep_olustur(no: int, veri: dict) -> Talep:
    if not isinstance(veri, dict):
        raise ValueError(f"talep {no}: her satır bir JSON nesnesi olmalı")
    kalemler = tuple((k.get("kaynak"), k.get("slot")) for k in veri.get("kalemler", []) or [])
    return Talep(
        no=no,
        varis_ms=int(veri["varis_ms"]),
        islem_ms=int(veri["islem_ms"]),
        tur=veri["tur"],
        kullanici=veri.get("kullanici"),
        kaynak=veri.get("kaynak"),
        slot=veri.get("slot"),
        kalemler=kalemler,
    )


def ayarlar_metinden(metin: str) -> Ayarlar:
    try:
        veri = json.loads(metin)
    except json.JSONDecodeError as e:
        raise ValueError(f"başlangıç dosyası geçersiz JSON ({e.msg}, satır {e.lineno})") from None
    try:
        return ayarlar_olustur(veri)
    except KeyError as e:
        raise ValueError(f"başlangıç dosyasında eksik alan {e}") from None


def talepler_metinden(metin: str) -> list:
    """JSON Lines: boş olmayan her satır bir taleptir; numara satır sırasıdır."""
    talepler = []
    for satir in metin.splitlines():
        satir = satir.strip()
        if satir:
            no = len(talepler) + 1
            try:
                veri = json.loads(satir)
            except json.JSONDecodeError as e:
                raise ValueError(f"talep {no}: geçersiz JSON ({e.msg})") from None
            try:
                talepler.append(talep_olustur(no, veri))
            except KeyError as e:
                raise ValueError(f"talep {no}: eksik alan {e}") from None
    return talepler


def dosya_oku(yol: str) -> str:
    with open(yol, encoding="utf-8-sig") as f:
        return f.read()
