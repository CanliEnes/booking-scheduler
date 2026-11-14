<div align="center">

# Kayıt Haftası Rezervasyon Sunucusu

**Booking Scheduler: process scheduling, concurrency and locks**

Aynı anda gelen rezervasyon taleplerini sınırlı sayıda işçiyle işleyen; FCFS, SJF, yaşlanmalı ÖNCELİK ve
Round Robin politikalarını simüle eden, gerçek iş parçacıklarıyla kilitlenmesiz çalışan bir sunucu ve web arayüzü.

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![Bağımlılık](https://img.shields.io/badge/ba%C4%9F%C4%B1ml%C4%B1l%C4%B1k-yok%20(standart%20k%C3%BCt%C3%BCphane)-blue)
![Testler](https://img.shields.io/badge/testler-26%20%2B%205000%20rastgele-success)
![Lisans](https://img.shields.io/badge/lisans-MIT-lightgrey)

[Türkçe](#türkçe) · [English](#english)

<img src="docs/gorseller/sekil3_simulasyon.png" alt="Simülasyon ekranı: işçi zaman çizelgesi, seçilen andaki durum ve talep tablosu" width="900">

</div>

---

## Türkçe

### Proje hakkında

Dönem başındaki kayıt haftasında oda, laboratuvar ve GPU sunucusu slotları için çok sayıda talep aynı anda gelir.
Sunucu talepleri sınırlı sayıda işçiyle işler ve bir talebin etkisi **işlenmesi bittiği anda** uygulanır. Bu yüzden
zamanlama politikası yalnızca bekleme sürelerini değil, **aynı slotu kimin alacağını** da değiştirir: sonradan gelen
ama kısa süren bir talep, önce gelen uzun bir talepten önce bitip slotu alabilir.

Sunucu iki modda çalışır:

1. **Simülasyon modu** — zaman sanal milisaniyedir, gerçek saatten bağımsızdır. Olay güdümlü döngü dört politikayı
   bağlam değişimi süresiyle birlikte uygular. Aynı girdi her zaman aynı çıktıyı verir.
2. **Canlı mod** — talepler gerçek iş parçacıklarıyla işlenir. Her kullanıcının ve her slotun ayrı kilidi vardır,
   kilitler global bir sırayla alınır (kilitlenme olmaz) ve işlem günlüğü her zaman yeniden oynatılabilir.

Tüm kurallar `sunucu/` paketindedir; web arayüzü yalnızca dosyaları ve parametreleri gönderip sonucu çizer.
Kuralların tam listesi: [docs/KURALLAR.md](docs/KURALLAR.md).

### Özellikler

- **Dört politika:** FCFS, SJF, yaşlanmalı ÖNCELİK, Round Robin (kuantum) + bağlam değişimi
- **Rezervasyon kuralları:** rol kotası, 2–3 kalemli “ya hep ya hiç” paket, iptal, sabit doğrulama sırası
- **Canlı mod:** kullanıcı/slot başına kilit, global kilit sırası, tutarlılığı denetlenen işlem günlüğü
- **Hızlı:** hazır kuyruk yığın (heap) ile tutulur; 20.000 talep her politikada < 0,5 s
- **Bağımlılıksız:** yalnızca Python standart kütüphanesi; web arayüzü çatısız HTML/CSS/JS + SVG
- **Kapsamlı test:** elle hesaplanmış senaryolar + bağımsız bir referans simülatörle 5000 rastgele karşılaştırma

### Ekran görüntüleri

| Politika karşılaştırması | Canlı mod |
|---|---|
| <img src="docs/gorseller/sekil4_karsilastirma.png" width="440"> | <img src="docs/gorseller/sekil5_canli.png" width="440"> |

<img src="docs/gorseller/sekil6_buyuk.png" alt="200 taleplik senaryoda zaman çizelgesi" width="900">

### Kurulum ve çalıştırma

Python 3.11 veya üzeri yeterlidir; paket kurulumu gerekmez.

```bash
git clone https://github.com/CanliEnes/booking-scheduler.git
cd booking-scheduler
```

**Web arayüzü** (sunucuyu başlatır ve tarayıcıyı açar, adres: http://localhost:8765):

```bash
./arayuz.sh          # Linux / macOS
arayuz.bat           # Windows
```

**Komut satırı:**

```bash
./calistir.sh baslangic.json talepler.jsonl > sonuclar.jsonl          # simülasyon
./calistir.sh baslangic.json talepler.jsonl --canli > gunluk.jsonl    # canlı mod
python calistir.py baslangic.json talepler.jsonl --denetle gunluk.jsonl   # günlük tutarlı mı?
```

Örnek dosyalar `ornek/` klasöründedir.

### Arayüz

| Sekme | İçerik |
|---|---|
| Simülasyon | İşçi zaman çizelgesi (bağlam değişimi taralı, reddedilen talebin son parçası kırmızı kesikli), zamanda gezinme (←/→ ile olay anları), seçilen andaki hazır kuyruk / işçiler / slot sahipleri, sıralanabilir talep tablosu |
| Politika karşılaştırması | Aynı dosya dört politikayla tek seferde; ölçüler yan yana, sonucu politikaya göre değişen talepler işaretli |
| Canlı mod | İşlenen talep sayısı ve süre canlı güncellenir; bitişte günlük denetlenir, çalıştırma geçmişinde kabul sayısının değiştiği görülür |

Parametreler (politika, işçi sayısı, kuantum, bağlam, yaşlanma) +/− düğmeleriyle değiştirilir ve sonuç anında yenilenir.

### Mimari

<img src="docs/gorseller/sekil1_mimari.png" alt="Mimari" width="640">

| Yol | İçerik |
|---|---|
| `sunucu/model.py` | Başlangıç ve talep dosyası okuma, parametre doğrulama |
| `sunucu/kurallar.py` | `Defter`: rezervasyon / paket / iptal, doğrulama sırası, kilit anahtarları |
| `sunucu/simulasyon.py` | Olay döngüsü, politikalar ve `HazirKuyruk`, ölçüler |
| `sunucu/canli.py` | Canlı mod iş parçacıkları ve kilitler, günlük denetimi |
| `web/sunucu_web.py` | Standart kütüphaneyle web sunucusu ve JSON API |
| `web/static/` | Arayüz (iş kuralı içermez) |
| `testler/` | Senaryolar, test betikleri |

### Canlı modda kilit tasarımı

- Her **kullanıcının** (elindeki slot sayısı) ve her **slotun** (sahibi) ayrı kilidi vardır; genel kilit yoktur.
- `islem_ms` beklemesi kilit tutmadan yapılır.
- Kilitler herkes için aynı **global sırayla** alınır: önce `('K', kullanıcı)`, sonra `('S', kaynak, slot)`.
  Döngüsel bekleme oluşamadığı için kilitlenme olmaz.
- Sıra numarası, talebin kilitleri tutulurken verilir; bu yüzden günlük `sira` sırasıyla tek iş parçacığında
  yeniden işlendiğinde aynı sonuçlar çıkar.

### Testler

```bash
python testler/testleri_calistir.py    # senaryolar, dört politika tablosu, canlı mod, kilit testleri
python testler/rastgele_testler.py     # 5000 rastgele senaryo + canlı mod + web API + komut satırı
```

| Senaryo | Talep | Ne sınanıyor |
|---|---|---|
| `01_ornek_senaryo` | 8 | Örnek senaryo (RR) ve dört politikadaki sonuçlar |
| `02_sjf_sirasiz_dosya` | 6 | SJF eşitlikleri, varışa göre sıralı olmayan dosya |
| `03_fcfs_sirasiz_dosya` | 6 | Aynı dosya FCFS ile |
| `04_oncelik_yaslanma` | 5 | Yaşlanmada eşitlik, tanımsız kullanıcı |
| `05_rr_kenar_durumlar` | 6 | Aynı talebi yeniden alma, aynı anda biten talepler |
| `06_dogrulama_kodlari` | 29 | Tüm hata kodları ve denetim sırası |
| `07_buyuk_senaryo` | 200 | Okunabilirlik ve başarım (gerileme testi) |
| `08_canli_yaris` | 24 | Canlı modda yarış; kabul sayısı çalıştırmaya göre değişir |

`rastgele_testler.py`, sonuçları zamanı 1 ms adımlarla ilerleten ve kuyruğu her seferinde baştan tarayan, ayrı
yazılmış basit bir **referans simülatörle** karşılaştırır; ayrıca parçaların çakışmaması, iş miktarının tutması gibi
değişmezleri denetler.

### Belirsiz noktalarda verilen kararlar

- Kullanıcı zaten elinde tuttuğu slotu yeniden isterse slot boş olmadığı için `SLOT_DOLU`.
- `baglam_ms = 0` olsa da farklı bir talebe geçiş bağlam değişimi olarak sayılır.
- Rolü tanımlı olmayan kullanıcının önceliği ve kotası 0'dır.

### Lisans

MIT — ayrıntılar için [LICENSE](LICENSE).

---

## English

### About

During registration week, many booking requests for rooms, labs and GPU servers arrive at the same time. The server
processes them with a limited number of workers, and a request takes effect **only when its processing finishes** —
so the scheduling policy decides not only waiting times but **who gets the slot**.

Two modes:

1. **Simulation** — virtual milliseconds, an event-driven loop implementing FCFS, SJF, priority with aging and Round
   Robin, including context-switch time. Fully deterministic.
2. **Live** — real threads with one lock per user and per slot (no global lock), acquired in a fixed global order
   (deadlock-free); the transaction log can always be replayed to the same results.

All rules live in `sunucu/`; the web UI only sends input and draws results. Full rule list (Turkish):
[docs/KURALLAR.md](docs/KURALLAR.md).

### Run

Python 3.11+, no dependencies.

```bash
./arayuz.sh                     # web UI at http://localhost:8765  (Windows: arayuz.bat)
./calistir.sh baslangic.json talepler.jsonl > sonuclar.jsonl          # simulation
./calistir.sh baslangic.json talepler.jsonl --canli > gunluk.jsonl    # live mode
```

### Highlights

- Ready queue backed by heaps — for priority with aging, one heap per role priority (the earliest arrival in a
  group always has the highest effective priority), so 20,000 requests take < 0.5 s in every policy.
- Live mode: per-user and per-slot locks, global lock ordering, log sequence numbers assigned while holding the
  locks (serializable log).
- Tests: hand-computed scenarios plus 5,000 random scenarios checked against an independent tick-by-tick reference
  simulator, randomized live-mode runs, web API fuzzing.
- Web UI: worker timeline (Gantt), time travel through event instants, sortable request table, four-policy
  comparison, live-mode runner with log consistency check.

### License

MIT — see [LICENSE](LICENSE).
