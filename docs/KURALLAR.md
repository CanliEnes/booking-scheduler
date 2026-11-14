# Kurallar (K1–K9)

Koddaki yorumlarda geçen kural numaraları bu belgedeki maddelerdir.

## Senaryo

Dönem başındaki kayıt haftasında oda, laboratuvar ve GPU sunucusu **slotları** için çok sayıda
rezervasyon talebi aynı anda gelir. Sunucu talepleri sınırlı sayıda **işçiyle** işler; her talebin
işlenmesi belirli bir süre alır ve talebin etkisi **işlenmesi bittiği anda** uygulanır. Bu yüzden
zamanlama politikası, aynı slotu kimin alacağını da değiştirir.

Başlangıç dosyası (`baslangic.json`) politika ve parametreleri, rolleri (öncelik, kota), kaynakları
(slot sayısı) ve kullanıcıları tanımlar. Talep dosyası (`talepler.jsonl`) her satırda bir talep içerir:
`varis_ms`, `islem_ms`, `tur` (`rezervasyon`, `paket`, `iptal`), `kullanici` ve istenen slot(lar).

| Parametre | Anlamı |
|---|---|
| `politika` | `FCFS`, `SJF`, `ONCELIK` veya `RR` |
| `isci_sayisi` | işçi sayısı (≥ 1) |
| `kuantum_ms` | RR'de bir talebin tek seferde en fazla çalışma süresi (≥ 1) |
| `baglam_ms` | işçinin başka bir talebe geçerken harcadığı süre (≥ 0) |
| `yaslanma_ms` | ÖNCELİK'te önceliği 1 artıran bekleme süresi (≥ 1) |

## K1. Zaman ve numara
Zaman 0'dan başlayan tam sayı milisaniyedir. Talep numarası, talep dosyasındaki satır sırasıdır (1'den başlar).
Talep dosyasının varış zamanına göre sıralı olması gerekmez.

## K2. Bir olay anındaki adımlar
Olay anları, bir işçinin çalıştığı parçanın bittiği anlar ve taleplerin varış zamanlarıdır. Her olay anında sırayla:
1. Biten parçalar ele alınır; işi biten talepler sonuçlanır (K5). RR'de işi bitmeyenler ayrılır.
2. Bu anda gelen talepler, numara sırasıyla hazır kuyruğa eklenir.
3. 1. adımda ayrılan talepler, numara sırasıyla kuyruğun sonuna eklenir.
4. Boş işçiler, küçük numaralıdan başlayarak kuyruktan politikaya göre birer talep alır.

## K3. Politikalar
| Politika | Seçilen talep | Kesinti |
|---|---|---|
| FCFS | varışı en erken (eşitlikte küçük numara) | yok |
| SJF | işlem süresi en kısa (eşitlikte erken varış, sonra küçük numara) | yok |
| ONCELIK | etkin önceliği en yüksek (eşitlikte erken varış, sonra küçük numara) | yok |
| RR | kuyruğun başındaki | kuantum sonunda |

Etkin öncelik = rol önceliği + ⌊(t − varış) / `yaslanma_ms`⌋. Kullanıcısı tanımlı olmayan talebin rol önceliği 0'dır.
RR'de kalan iş kuantumdan kısaysa yalnızca kalan kadar çalışılır.

## K4. Bağlam değişimi
İşçi, en son çalıştırdığı talepten **farklı** bir talebe geçerken önce `baglam_ms` bekler; bu süre talebin
işinden düşülmez ve işçi meşgul sayılır. İşçinin ilk talebinde ve aynı talebi yeniden aldığında bağlam değişimi olmaz.

## K5. Sonuçlanma
Talebin etkisi işinin bittiği anda uygulanır. Aynı anda bitenler numara sırasıyla sonuçlanır.

## K6. Ölçüler
- `baslama_ms`: talebin ilk kez çalışmaya başladığı an (bağlam değişiminden sonra)
- `bitis_ms`: işin bittiği an
- `bekleme_ms` = `bitis_ms − varis_ms − islem_ms` (bağlam süreleri dahil)
- `isci`: son parçayı çalıştıran işçi
- Özet: `toplam_sure_ms`, `toplam_bekleme_ms`, `en_uzun_bekleme_ms`, `baglam_degisimi`, `tamam`, `red`

## K7. Rezervasyon kuralları
- **Rezervasyon:** slot boşsa ve kota yetiyorsa verilir.
- **Paket:** iki veya üç farklı slot; hepsi boşsa ve kota hepsine yetiyorsa hepsi verilir, değilse hiçbiri.
- **İptal:** slot kullanıcıya aitse boşaltılır; kotadan düşer.
- **Kota:** kullanıcının elindeki slot sayısı rolünün kotasını aşamaz.

## K8. Doğrulama sırası
İlk başarısız adımın kodu döner.

| Tür | Sıra |
|---|---|
| rezervasyon | `BULUNAMADI`, `SLOT_DOLU`, `KOTA_DOLU` |
| paket | `GECERSIZ_PAKET`, `BULUNAMADI`, `SLOT_DOLU`, `KOTA_DOLU` |
| iptal | `BULUNAMADI`, `SAHIP_DEGIL` |

`BULUNAMADI`: kullanıcı/kaynak yok ya da slot 1..slot_sayisi dışında · `GECERSIZ_PAKET`: kalem sayısı 2–3 değil
ya da aynı slot iki kez · `SLOT_DOLU`: istenen slotlardan biri dolu · `KOTA_DOLU`: kota aşılıyor ·
`SAHIP_DEGIL`: iptal edilen slot boş ya da başkasının.

## K9. Canlı mod
1. `isci_sayisi` kadar iş parçacığı talepleri numara sırasıyla ortak bir kuyruktan alır; varış zamanı dikkate alınmaz.
2. Her iş parçacığı `islem_ms` kadar gerçekten bekler; bu sırada kilit tutmaz. Sonra etkiyi K7–K8'e göre uygular.
3. Etki uygulanırken veriye aynı anda tek iş parçacığı erişir, ama **tek bir genel kilit yoktur**:
   farklı kullanıcı ve farklı slot isteyen iki talep birbirini beklemez.
4. Kilitlenme olmaz; program her dosya için sonlanır.
5. Her uygulanan talep işlem günlüğüne bir satır yazılır (`sira`, `no`, `isci`, `durum`, `kod`). Günlük `sira`
   sırasıyla tek iş parçacığında yeniden işlendiğinde her satır aynı sonucu verir; her talep günlükte tam bir kez bulunur.

Canlı modda hangi talebin kazanacağı çalıştırmadan çalıştırmaya değişebilir; doğruluk günlük tutarlılığıyla ölçülür.
