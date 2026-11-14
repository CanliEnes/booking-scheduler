"""Komut satırı girişi (otomatik testler bu yolla çalışır).

  python calistir.py baslangic.json talepler.jsonl            > sonuclar.jsonl
  python calistir.py baslangic.json talepler.jsonl --canli    > gunluk.jsonl
  python calistir.py baslangic.json talepler.jsonl --denetle gunluk.jsonl
"""
import json
import sys

from sunucu.canli import canli_calistir, gunluk_denetle, gunluk_metinden
from sunucu.model import ayarlar_metinden, dosya_oku, talepler_metinden
from sunucu.simulasyon import simule_et


def jsonla(veri) -> str:
    return json.dumps(veri, ensure_ascii=False, separators=(",", ":"))


def main(argv) -> int:
    if len(argv) < 2:
        print(__doc__, file=sys.stderr)
        return 2
    sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    ayarlar = ayarlar_metinden(dosya_oku(argv[0]))
    talepler = talepler_metinden(dosya_oku(argv[1]))
    secenekler = argv[2:]

    if "--denetle" in secenekler:
        yol = secenekler[secenekler.index("--denetle") + 1]
        rapor = gunluk_denetle(ayarlar, talepler, gunluk_metinden(dosya_oku(yol)))
        print(jsonla(rapor))
        return 0 if rapor["tutarli"] else 1

    if "--canli" in secenekler:
        def yaz(satir):
            sys.stdout.write(jsonla(satir) + "\n")
            sys.stdout.flush()
        canli_calistir(ayarlar, talepler, yaz=yaz)
        return 0

    sonuc = simule_et(ayarlar, talepler)
    cikti = [jsonla(s) for s in sonuc["sonuclar"]]
    cikti.append(jsonla({"ozet": sonuc["ozet"]}))
    sys.stdout.write("\n".join(cikti) + "\n")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (ValueError, OSError) as e:
        print(f"Hata: {e}", file=sys.stderr)
        sys.exit(2)
