# 08_canli_yaris — beklenen sonuç

Bu senaryo yalnızca **canlı mod** içindir. Canlı modda hangi talebin kabul edileceği
çalıştırmadan çalıştırmaya değişebildiği için sabit bir `beklenen.jsonl` yoktur.

Her LAB için bir araştırmacı iki slotu **paket** olarak, iki öğrenci aynı slotları **tek tek** ister;
hepsi aynı `islem_ms` (40 ms) ile aynı anda biter.

Beklenen:

- Her çalıştırmada günlük **tutarlıdır**: `python calistir.py baslangic.json talepler.jsonl --denetle gunluk.jsonl`
  çıkış kodu 0 verir; 24 talebin her biri günlükte tam bir kez bulunur.
- Her LAB için ya paket kazanır (1 kabul, 2 `SLOT_DOLU`) ya öğrenciler kazanır (2 kabul, paket `SLOT_DOLU`).
  Bu yüzden toplam kabul sayısı **8 ile 16** arasında olur ve art arda çalıştırmalarda değişir.
- Program her çalıştırmada sonlanır (kilitlenme yok).
