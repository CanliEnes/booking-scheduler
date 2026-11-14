/* Kayıt Haftası Rezervasyon Sunucusu — arayüz.
 *
 * Bu dosyada ZAMANLAMA veya REZERVASYON KURALI YOKTUR. Tarayıcı yalnızca
 * dosya içeriğini ve ekrandaki parametreleri sunucuya gönderir, sunucunun
 * döndürdüğü sonuçları (parçalar, olay anlarındaki durum, sonuç satırları)
 * çizer. Tüm hesaplar sunucu/ paketindeki Python kodunda yapılır.
 */
"use strict";

const $ = (s) => document.querySelector(s);
const POLITIKA_ACIKLAMA = {
  FCFS: "Varışı en erken olan talep seçilir. Başlayan talep bitene kadar aynı işçide çalışır.",
  SJF: "İşlem süresi en kısa olan talep seçilir. Kesintisiz çalışır.",
  ONCELIK: "Etkin önceliği en yüksek olan seçilir; bekledikçe öncelik yaşlanmayla artar. Kesintisiz.",
  RR: "Kuyruğun başındaki talep en fazla kuantum kadar çalışır, bitmezse kuyruğun sonuna döner.",
};
const PARAMETRELER = [
  { ad: "isci_sayisi", etiket: "İşçi sayısı", alt: 1, adim: 1 },
  { ad: "kuantum_ms", etiket: "Kuantum", birim: "ms", alt: 1, adim: 5, yalniz: "RR" },
  { ad: "baglam_ms", etiket: "Bağlam değişimi", birim: "ms", alt: 0, adim: 1 },
  { ad: "yaslanma_ms", etiket: "Yaşlanma", birim: "ms", alt: 1, adim: 10, yalniz: "ONCELIK" },
];

const durum = {
  senaryolar: [],
  baslangic: "", talepler: "",
  baslangicAdi: "", taleplerAdi: "",
  dosyaParam: null,      // başlangıç dosyasındaki değerler (sunucudan)
  param: null,           // ekrandaki değerler
  sonuc: null,           // /api/simule cevabı
  t: 0,
  secili: null,          // seçili talep no
  siralama: { alan: "no", yon: 1 },
  yakinlik: 1,
  sekme: "sim",
  karsilastirma: null,
  canliGecmis: [],
  istekNo: 0,
};

// ------------------------------------------------------------------ sunucu
async function api(yol, govde) {
  const cevap = await fetch(yol, govde === undefined ? {} : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(govde),
  });
  const veri = await cevap.json();
  if (!cevap.ok) throw new Error(veri.hata || cevap.statusText);
  return veri;
}

function girdi(paramlarla = true) {
  return { baslangic: durum.baslangic, talepler: durum.talepler, parametreler: paramlarla ? durum.param : null };
}

function mesaj(metin) {
  const m = $("#mesaj");
  m.hidden = !metin;
  m.textContent = metin || "";
}

async function simuleEt({ dosyadan = false } = {}) {
  const no = ++durum.istekNo;
  $("#ozet").classList.add("yukleniyor");
  try {
    const sonuc = await api("/api/simule", girdi(!dosyadan));
    if (no !== durum.istekNo) return;           // daha yeni bir istek var
    mesaj("");
    if (dosyadan) {
      const a = sonuc.ayarlar;
      durum.dosyaParam = { politika: a.politika, isci_sayisi: a.isci_sayisi, kuantum_ms: a.kuantum_ms,
                           baglam_ms: a.baglam_ms, yaslanma_ms: a.yaslanma_ms };
      durum.param = { ...durum.dosyaParam };
      durum.yakinlik = 1;
      durum.secili = null;
    }
    durum.sonuc = sonuc;
    durum.t = Math.min(durum.t, sonuc.ozet.toplam_sure_ms);
    durum.karsilastirma = null;
    cizParametreler();
    cizHepsi();
    if (durum.sekme === "kar") karsilastir();
  } catch (e) {
    if (no === durum.istekNo) mesaj(e.message);
  } finally {
    if (no === durum.istekNo) $("#ozet").classList.remove("yukleniyor");
  }
}

let zamanlayici = null;
function parametreDegisti() {
  cizParametreler();
  clearTimeout(zamanlayici);
  zamanlayici = setTimeout(() => simuleEt(), 120);   // değer değişince kendiliğinden çalıştır
}

// ------------------------------------------------------------------ girdi
async function senaryolariYukle() {
  durum.senaryolar = await api("/api/ornekler");
  const sec = $("#senaryo");
  sec.innerHTML = durum.senaryolar.map((s, i) => `<option value="${i}">${kacis(s.ad)}</option>`).join("");
  senaryoSec(0);
}

function senaryoSec(i) {
  const s = durum.senaryolar[i];
  if (!s) return;
  durum.baslangic = s.baslangic; durum.talepler = s.talepler;
  durum.baslangicAdi = s.baslangic_adi; durum.taleplerAdi = s.talepler_adi;
  durum.t = 0; durum.canliGecmis = [];
  dosyaAdlariniGoster();
  simuleEt({ dosyadan: true });
  canliSifirla();
}

function dosyaAdlariniGoster() {
  $("#adBaslangic").textContent = durum.baslangicAdi || "—";
  $("#adTalepler").textContent = durum.taleplerAdi || "—";
  $("#adBaslangic").title = durum.baslangicAdi;
  $("#adTalepler").title = durum.taleplerAdi;
}

function dosyaBagla(inputSecici, tur) {
  const input = $(inputSecici);
  const etiket = input.closest(".dosya");
  const oku = async (dosya) => {
    if (!dosya) return;
    const metin = await dosya.text();
    if (tur === "baslangic") { durum.baslangic = metin; durum.baslangicAdi = dosya.name; }
    else { durum.talepler = metin; durum.taleplerAdi = dosya.name; }
    $("#senaryo").selectedIndex = -1;
    durum.t = 0; durum.canliGecmis = [];
    dosyaAdlariniGoster();
    canliSifirla();
    simuleEt({ dosyadan: tur === "baslangic" || !durum.dosyaParam });
  };
  input.addEventListener("change", () => { oku(input.files[0]); input.value = ""; });
  etiket.addEventListener("dragover", (e) => { e.preventDefault(); etiket.classList.add("surukle"); });
  etiket.addEventListener("dragleave", () => etiket.classList.remove("surukle"));
  etiket.addEventListener("drop", (e) => { e.preventDefault(); etiket.classList.remove("surukle"); oku(e.dataTransfer.files[0]); });
}

// ------------------------------------------------------------------ parametreler
function cizParametreler() {
  const p = durum.param;
  if (!p) return;
  document.querySelectorAll("#politika button").forEach((b) => b.setAttribute("aria-checked", b.dataset.p === p.politika));
  $("#politikaAciklama").textContent = POLITIKA_ACIKLAMA[p.politika];
  const kap = $("#adimlar");
  if (!kap.children.length) {
    kap.innerHTML = PARAMETRELER.map((t) => `
      <div class="adim" data-ad="${t.ad}">
        <div class="adim-ad">${t.etiket}${t.birim ? ` <span class="ince">(${t.birim})</span>` : ""}<small></small></div>
        <div class="sayac">
          <button data-yon="-1" aria-label="${t.etiket} azalt">−</button>
          <input type="number" min="${t.alt}" step="${t.adim}" aria-label="${t.etiket}">
          <button data-yon="1" aria-label="${t.etiket} artır">+</button>
        </div>
      </div>`).join("");
    kap.querySelectorAll(".adim").forEach((satir) => {
      const tanim = PARAMETRELER.find((t) => t.ad === satir.dataset.ad);
      const input = satir.querySelector("input");
      satir.querySelectorAll("button").forEach((b) => b.addEventListener("click", () => {
        durum.param[tanim.ad] = Math.max(tanim.alt, durum.param[tanim.ad] + Number(b.dataset.yon) * tanim.adim);
        parametreDegisti();
      }));
      input.addEventListener("change", () => {
        const deger = Math.round(Number(input.value));
        durum.param[tanim.ad] = Number.isFinite(deger) ? Math.max(tanim.alt, deger) : durum.param[tanim.ad];
        parametreDegisti();
      });
    });
  }
  kap.querySelectorAll(".adim").forEach((satir) => {
    const tanim = PARAMETRELER.find((t) => t.ad === satir.dataset.ad);
    satir.querySelector("input").value = p[tanim.ad];
    const pasif = tanim.yalniz && tanim.yalniz !== p.politika;
    satir.classList.toggle("pasif", !!pasif);
    satir.querySelector("small").textContent = pasif ? `yalnızca ${tanim.yalniz === "RR" ? "RR" : "ÖNCELİK"} politikasında` : "";
    satir.classList.toggle("degisti", durum.dosyaParam && p[tanim.ad] !== durum.dosyaParam[tanim.ad]);
  });
  const farkli = durum.dosyaParam && Object.keys(durum.dosyaParam).some((k) => durum.dosyaParam[k] !== p[k]);
  $("#dosyayaDon").hidden = !farkli;
}

// ------------------------------------------------------------------ çizim
function cizHepsi() {
  cizUstBilgi();
  cizOzet();
  cizGantt();
  cizZaman();
  cizTablo();
}

function cizUstBilgi() {
  const s = durum.sonuc;
  if (!s) return;
  const a = s.ayarlar;
  $("#ustBilgi").innerHTML = [
    `<span class="cip"><b>${s.talepler.length}</b> talep</span>`,
    `<span class="cip"><b>${a.kaynaklar.length}</b> kaynak · <b>${a.kaynaklar.reduce((t, k) => t + k.slot_sayisi, 0)}</b> slot</span>`,
    `<span class="cip"><b>${a.kullanicilar.length}</b> kullanıcı</span>`,
  ].join("");
}

function olcuHtml(o) {
  return [
    ["Toplam süre", `${o.toplam_sure_ms} ms`], ["Toplam bekleme", `${o.toplam_bekleme_ms} ms`],
    ["En uzun bekleme", `${o.en_uzun_bekleme_ms} ms`], ["Bağlam değişimi", o.baglam_degisimi],
    ["Kabul (TAMAM)", o.tamam, "tamam"], ["Red", o.red, "red"],
  ].map(([e, d, c]) => `<div class="olcu ${c || ""}"><span>${e}</span><b>${d}</b></div>`).join("");
}

function cizOzet() {
  if (!durum.sonuc) return;
  $("#ozet").innerHTML = olcuHtml(durum.sonuc.ozet);
  $("#ozetPolitika").textContent = "· " + durum.sonuc.ayarlar.politika;
}

// --- gantt ---
const SATIR = 42, KUTU = 28, UST = 26;
// Ölçek (piksel/ms) yalnızca çizelge çizilirken hesaplanır ve saklanır. Zaman imleci
// her hareket ettiğinde genişliği yeniden ölçmek, büyük SVG'nin baştan yerleşimini
// zorladığı için 2000 talepte belirgin takılmaya yol açıyordu.
let sakliOlcek = 1;
function olcekHesapla() {
  const kap = $("#ganttKaydir");
  const toplam = Math.max(1, durum.sonuc.ozet.toplam_sure_ms);
  sakliOlcek = (Math.max(100, kap.clientWidth - 24) / toplam) * durum.yakinlik;
  return sakliOlcek;
}
function olcek() { return sakliOlcek; }

function guzelAdim(pikselPerMs) {
  const hedef = 70 / pikselPerMs;
  const us = Math.pow(10, Math.floor(Math.log10(hedef)));
  for (const k of [1, 2, 5, 10]) if (k * us >= hedef) return Math.max(1, k * us);
  return us * 10;
}

function cizGantt() {
  const s = durum.sonuc;
  if (!s) return;
  const n = s.ayarlar.isci_sayisi;
  $("#ganttEtiket").innerHTML = Array.from({ length: n }, (_, i) => `<div>İşçi ${i + 1}</div>`).join("");
  const k = olcekHesapla();
  const toplam = Math.max(1, s.ozet.toplam_sure_ms);
  const gen = Math.ceil(toplam * k) + 24;
  const yuk = UST + n * SATIR + 4;
  const svg = $("#gantt");
  svg.setAttribute("width", gen);
  svg.setAttribute("height", yuk);
  const x = (ms) => 8 + ms * k;
  const parcalar = [];
  parcalar.push(`<defs><pattern id="tarama" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
    <rect width="6" height="6" fill="#f1f3f5"/><line x1="0" y1="0" x2="0" y2="6" stroke="#adb5bd" stroke-width="2.4"/></pattern></defs>`);
  for (let i = 0; i < n; i++) parcalar.push(`<rect class="satir-zemin${i % 2 ? " tek" : ""}" x="0" y="${UST + i * SATIR}" width="${gen}" height="${SATIR}"/>`);

  // eksen + olay anı izleri
  const adim = guzelAdim(k);
  const eksen = [`<g class="eksen">`];
  for (let ms = 0; ms <= toplam; ms += adim) {
    eksen.push(`<line x1="${x(ms)}" y1="${UST - 6}" x2="${x(ms)}" y2="${yuk}" stroke-dasharray="${ms ? "2 3" : ""}"/>`,
               `<text x="${x(ms) + 3}" y="${UST - 12}">${ms}</text>`);
  }
  eksen.push("</g>");
  parcalar.push(eksen.join(""));
  const izler = s.anlar.map((a) => `<line class="olay-izi" x1="${x(a.t)}" x2="${x(a.t)}" y1="${UST - 4}" y2="${UST}"/>`);
  parcalar.push(`<g>${izler.join("")}</g>`);

  for (const p of s.parcalar) {
    const sinif = p.tur === "baglam" ? "baglam" : p.son ? (p.durum === "TAMAM" ? "tamam" : "red") : "ara";
    const x0 = x(p.bas), w = Math.max(1.5, (p.bit - p.bas) * k);
    const y = UST + (p.isci - 1) * SATIR + (SATIR - KUTU) / 2;
    const bilgi = p.tur === "baglam" ? `Bağlam değişimi → T${p.no}` :
      `Talep ${p.no} · ${p.son ? (p.durum === "TAMAM" ? "son parça, TAMAM" : "son parça, RED") : "kuantum doldu, kuyruğa döner"}`;
    let ic = `<rect x="${x0}" y="${y}" width="${w}" height="${KUTU}"/>`;
    if (p.tur !== "baglam" && w >= 14) ic += `<text x="${x0 + w / 2}" y="${y + KUTU / 2}">${p.no}</text>`;
    if (sinif === "red" && w >= 22) {
      const cx = x0 + w - 5, cy = y + 5;
      ic += `<path class="carpi" d="M${cx - 2.5} ${cy - 2.5}L${cx + 2.5} ${cy + 2.5}M${cx + 2.5} ${cy - 2.5}L${cx - 2.5} ${cy + 2.5}"/>`;
    }
    parcalar.push(`<g class="parca ${sinif}${durum.secili === p.no ? " secili" : ""}" data-no="${p.no}">
      <title>${bilgi}\n${p.bas}–${p.bit} ms</title>${ic}</g>`);
  }
  parcalar.push(`<g class="imlec" id="imlec"><line y1="${UST - 18}" y2="${yuk}"/><rect y="${UST - 26}" width="0" height="14" rx="3"/><text y="${UST - 19}"></text></g>`);
  svg.innerHTML = parcalar.join("");
  svg.classList.toggle("secim-var", durum.secili !== null);
  imleciTasi();
}

function imleciTasi() {
  const s = durum.sonuc;
  if (!s) return;
  const imlec = $("#imlec");
  if (!imlec) return;
  const xx = 8 + durum.t * olcek();
  const etiket = `${durum.t}`;
  const gen = etiket.length * 6.5 + 10;
  imlec.querySelector("line").setAttribute("x1", xx);
  imlec.querySelector("line").setAttribute("x2", xx);
  const r = imlec.querySelector("rect");
  r.setAttribute("x", xx - gen / 2); r.setAttribute("width", gen);
  const t = imlec.querySelector("text");
  t.setAttribute("x", xx); t.textContent = etiket;
}

// --- zamanda gezinme ---
function anIndeksi(t) {   // t'ye eşit ya da küçük son olay anı (ikili arama)
  const anlar = durum.sonuc.anlar;
  let lo = 0, hi = anlar.length - 1, sonuc = -1;
  while (lo <= hi) {
    const m = (lo + hi) >> 1;
    if (anlar[m].t <= t) { sonuc = m; lo = m + 1; } else hi = m - 1;
  }
  return sonuc;
}

function zamanaGit(t) {
  if (!durum.sonuc) return;
  durum.t = Math.max(0, Math.min(Math.round(t), durum.sonuc.ozet.toplam_sure_ms));
  cizZaman();
}

function cizZaman() {
  const s = durum.sonuc;
  if (!s) return;
  const t = durum.t;
  const aralik = $("#zaman");
  aralik.max = s.ozet.toplam_sure_ms;
  aralik.value = t;
  $("#zamanDeger").textContent = t;
  $("#anBaslik").textContent = `t = ${t} ms anında`;
  imleciTasi();

  const i = anIndeksi(t);
  const an = i >= 0 ? s.anlar[i] : { t: 0, kuyruk: [], isciler: [], sahipler: {}, sonuclanan: [], oncelikler: null };
  const onceki = i > 0 ? s.anlar[i - 1].sahipler : {};
  const talepler = s.talepler;

  // hazır kuyruk
  $("#kuyrukNot").textContent = s.ayarlar.politika === "RR" ? "(kuyruk sırası)" : "(seçilme sırası)";
  $("#kuyruk").innerHTML = an.kuyruk.length ? an.kuyruk.map((no, j) => {
    const ek = an.oncelikler ? `<small>öncelik ${an.oncelikler[no]}</small>` : "";
    const tal = talepler[no - 1];
    return `<span class="tk${j === 0 ? " ilk" : ""}" data-no="${no}" title="${tal.kullanici} · ${tal.tur} · ${kacis(tal.istek)} · işlem ${tal.islem_ms} ms">T${no}${ek}</span>`;
  }).join("") : `<span class="bos">boş</span>`;

  // işçiler: t anını kapsayan parça
  const satirlar = [];
  for (let w = 1; w <= s.ayarlar.isci_sayisi; w++) {
    const p = s.parcalar.find((pp) => pp.isci === w && pp.bas <= t && t < pp.bit);
    if (!p) satirlar.push(`<div class="isci-satir"><b>İşçi ${w}</b><div class="isci-durum"><span class="bos">boşta</span><span></span></div></div>`);
    else if (p.tur === "baglam") satirlar.push(`<div class="isci-satir"><b>İşçi ${w}</b><div class="isci-durum baglam"><span>bağlam değişimi → <b>T${p.no}</b></span><span>${p.bas}–${p.bit}</span></div></div>`);
    else satirlar.push(`<div class="isci-satir"><b>İşçi ${w}</b><div class="isci-durum calisiyor"><span><b>T${p.no}</b> çalışıyor · ${kacis(talepler[p.no - 1].istek)}</span><span>${p.bas}–${p.bit}</span></div></div>`);
  }
  $("#isciler").innerHTML = satirlar.join("");

  // slotlar
  $("#slotlar").innerHTML = s.ayarlar.kaynaklar.map((k) => {
    const hucreler = [];
    for (let sl = 1; sl <= k.slot_sayisi; sl++) {
      const anahtar = `${k.id}#${sl}`;
      const sahip = an.sahipler[anahtar];
      const yeni = an.t === t && sahip !== onceki[anahtar];
      hucreler.push(sahip
        ? `<span class="slot dolu${yeni ? " yeni" : ""}" style="background:${renk(sahip)}" title="${anahtar}: ${sahip}"><sup>${sl}</sup>${kacis(sahip)}</span>`
        : `<span class="slot${yeni ? " yeni" : ""}" title="${anahtar}: boş">${sl}</span>`);
    }
    return `<div class="kaynak-satir"><b>${kacis(k.id)}</b><div class="slot-dizi">${hucreler.join("")}</div></div>`;
  }).join("");

  // bu anda sonuçlananlar
  const sonuclar = durum.sonuc.sonuclar;
  $("#sonuclanan").innerHTML = an.t === t && an.sonuclanan.length
    ? "Bu anda sonuçlanan: " + an.sonuclanan.map((no) => {
        const r = sonuclar[no - 1];
        return `<b>T${no}</b> ${rozet(r)}`;
      }).join(" · ")
    : "";
}

function olayaAtla(yon) {
  const anlar = durum.sonuc?.anlar;
  if (!anlar?.length) return;
  const t = durum.t;
  const hedef = yon > 0 ? anlar.find((a) => a.t > t) : [...anlar].reverse().find((a) => a.t < t);
  if (hedef) zamanaGit(hedef.t);
  else zamanaGit(yon > 0 ? durum.sonuc.ozet.toplam_sure_ms : 0);
}

// --- talep tablosu ---
const SUTUNLAR = [
  ["no", "No", "sayi"], ["tur", "Tür"], ["kullanici", "Kullanıcı"], ["istek", "İstek", "sabit"],
  ["varis_ms", "Varış", "sayi"], ["islem_ms", "İşlem", "sayi"], ["baslama_ms", "Başlama", "sayi"],
  ["bitis_ms", "Bitiş", "sayi"], ["bekleme_ms", "Bekleme", "sayi"], ["isci", "İşçi", "sayi"], ["sonuc", "Sonuç"],
];

const TUR_KISA = { rezervasyon: "rez.", paket: "paket", iptal: "iptal" };
function rozet(r) {
  return r.durum === "TAMAM" ? `<span class="rozet tamam">TAMAM</span>` : `<span class="rozet red">${r.kod}</span>`;
}

function tabloSatirlari() {
  const s = durum.sonuc;
  return s.talepler.map((t, i) => ({ ...t, ...s.sonuclar[i], sonuc: s.sonuclar[i].kod || "TAMAM" }));
}

function cizTablo() {
  if (!durum.sonuc) return;
  const { alan, yon } = durum.siralama;
  const satirlar = tabloSatirlari().sort((a, b) => {
    const x = a[alan], y = b[alan];
    const fark = typeof x === "number" ? x - y : String(x).localeCompare(String(y), "tr");
    return (fark || a.no - b.no) * yon;
  });
  const bas = SUTUNLAR.map(([a, e, c]) =>
    `<th class="siralanir ${c === "sayi" ? "sayi" : ""}" data-alan="${a}">${e}${alan === a ? `<span class="ok">${yon > 0 ? "▲" : "▼"}</span>` : ""}</th>`).join("");
  const govde = satirlar.map((r) => `<tr data-no="${r.no}" class="${durum.secili === r.no ? "secili" : ""}">
      <td class="sayi">${r.no}</td><td class="tur">${TUR_KISA[r.tur] || r.tur}</td><td>${kacis(r.kullanici ?? "")}</td>
      <td class="sabit">${kacis(r.istek)}</td><td class="sayi">${r.varis_ms}</td><td class="sayi">${r.islem_ms}</td>
      <td class="sayi">${r.baslama_ms}</td><td class="sayi">${r.bitis_ms}</td><td class="sayi">${r.bekleme_ms}</td>
      <td class="sayi">${r.isci}</td><td>${rozet(r)}</td></tr>`).join("");
  $("#talepTablosu").innerHTML = `<thead><tr>${bas}</tr></thead><tbody>${govde}</tbody>`;
}

function talepSec(no, zamanaGec = false) {
  durum.secili = durum.secili === no && !zamanaGec ? null : no;
  if (durum.secili !== null && zamanaGec) {
    const r = durum.sonuc.sonuclar[no - 1];
    zamanaGit(r.bitis_ms);
    ganttaKaydir(r.baslama_ms, r.bitis_ms);
  }
  cizGantt();
  cizTablo();
  const satir = document.querySelector(`#talepTablosu tr[data-no="${no}"]`);
  if (satir && durum.secili !== null) satir.scrollIntoView({ block: "nearest" });
}

function ganttaKaydir(a, b) {
  const kap = $("#ganttKaydir");
  const k = olcek();
  const x0 = 8 + a * k, x1 = 8 + b * k;
  if (x0 < kap.scrollLeft || x1 > kap.scrollLeft + kap.clientWidth) kap.scrollLeft = Math.max(0, x0 - 60);
}

// ------------------------------------------------------------------ karşılaştırma
async function karsilastir() {
  if (!durum.baslangic) return;
  $("#karNot").textContent = "hesaplanıyor…";
  try {
    durum.karsilastirma = await api("/api/karsilastir", girdi());
    cizKarsilastirma();
  } catch (e) {
    $("#karNot").textContent = "";
    mesaj(e.message);
  }
}

function cizKarsilastirma() {
  const k = durum.karsilastirma;
  if (!k) return;
  const aktif = durum.param.politika;
  const a = k.ayarlar;
  $("#karNot").textContent = `${a.isci_sayisi} işçi · kuantum ${a.kuantum_ms} ms · bağlam ${a.baglam_ms} ms · yaşlanma ${a.yaslanma_ms} ms`;
  const olculer = [
    ["toplam_sure_ms", "Toplam süre (ms)", -1], ["toplam_bekleme_ms", "Toplam bekleme (ms)", -1],
    ["en_uzun_bekleme_ms", "En uzun bekleme (ms)", -1], ["baglam_degisimi", "Bağlam değişimi", -1],
    ["tamam", "Kabul (TAMAM)", 1], ["red", "Red", -1],
  ];
  const bas = `<tr><th>Ölçü</th>${k.politikalar.map((p) => `<th class="p ${p === aktif ? "aktif-p" : ""}">${p === "ONCELIK" ? "ÖNCELİK" : p}</th>`).join("")}</tr>`;
  const govde = olculer.map(([alan, etiket, iyi]) => {
    const degerler = k.politikalar.map((p) => k.ozetler[p][alan]);
    const enIyi = iyi > 0 ? Math.max(...degerler) : Math.min(...degerler);
    const enBuyuk = Math.max(1, ...degerler);
    const hepsiAyni = degerler.every((d) => d === degerler[0]);
    return `<tr><td>${etiket}</td>${k.politikalar.map((p, i) => `
      <td class="deger ${!hepsiAyni && degerler[i] === enIyi ? "en-iyi" : ""} ${p === aktif ? "aktif-p" : ""}">
        ${degerler[i]}<span class="cubuk"><i style="width:${(degerler[i] / enBuyuk) * 100}%"></i></span></td>`).join("")}</tr>`;
  }).join("");
  $("#karOlcu").innerHTML = `<table><thead>${bas}</thead><tbody>${govde}</tbody></table>`;

  const degisenler = k.talepler.filter((t) => t.degisti);
  $("#degisenSayi").textContent = `${degisenler.length} / ${k.talepler.length} talebin sonucu politikaya göre değişiyor`;
  const yalniz = $("#yalnizDegisen").checked;
  const liste = yalniz ? degisenler : k.talepler;
  const tbas = `<tr><th class="sayi">No</th><th>Kullanıcı</th><th>Tür</th><th>İstek</th>${k.politikalar.map((p) =>
    `<th class="${p === aktif ? "aktif-p" : ""}">${p === "ONCELIK" ? "ÖNCELİK" : p}</th>`).join("")}<th></th></tr>`;
  const tgovde = liste.map((t) => `<tr class="${t.degisti ? "degisti" : ""}" data-no="${t.no}">
      <td class="sayi">${t.no}</td><td>${kacis(t.kullanici ?? "")}</td><td class="tur">${t.tur}</td><td class="sabit">${kacis(t.istek)}</td>
      ${k.politikalar.map((p) => `<td class="${p === aktif ? "aktif-p" : ""}">${rozet({ durum: t.sonuclar[p] === "TAMAM" ? "TAMAM" : "RED", kod: t.sonuclar[p] })}</td>`).join("")}
      <td class="ince">${t.degisti ? "değişiyor" : ""}</td></tr>`).join("")
    || `<tr><td colspan="9" class="ince" style="padding:14px">Bu dosyada sonucu politikaya göre değişen talep yok.</td></tr>`;
  $("#karTablo").innerHTML = `<thead>${tbas}</thead><tbody>${tgovde}</tbody>`;
}

// ------------------------------------------------------------------ canlı mod
let canliZamanlayici = null;
function canliSifirla() {
  clearTimeout(canliZamanlayici);
  $("#canliBaslat").disabled = false;
  $("#canliIslenen").textContent = "0 / 0";
  $("#canliSure").textContent = "0 ms";
  $("#canliKabul").textContent = "—";
  $("#canliCubuk").style.width = "0";
  $("#canliCubuk").parentElement.classList.remove("bitti");
  $("#canliDenetim").hidden = true;
  $("#gunlukTablo").innerHTML = "";
  cizGecmis();
}

async function canliBaslat() {
  const dugme = $("#canliBaslat");
  dugme.disabled = true;
  dugme.textContent = "Çalışıyor…";
  $("#canliDenetim").hidden = true;
  $("#canliCubuk").parentElement.classList.remove("bitti");
  try {
    let d = await api("/api/canli/baslat", girdi());
    const sorgula = async () => {
      d = await api(`/api/canli/durum?id=${d.id}`);
      cizCanli(d);
      if (!d.bitti) canliZamanlayici = setTimeout(sorgula, 80);
      else {
        dugme.disabled = false;
        dugme.textContent = "Yeniden çalıştır";
        if (d.denetim) {
          durum.canliGecmis.push({ isci: d.isci_sayisi, tamam: d.denetim.tamam, red: d.denetim.red,
                                   sure: d.gecen_ms, tutarli: d.denetim.tutarli });
          cizGecmis();
        }
      }
    };
    cizCanli(d);
    canliZamanlayici = setTimeout(sorgula, 60);
  } catch (e) {
    dugme.disabled = false;
    dugme.textContent = "Canlı modu başlat";
    mesaj(e.message);
  }
}

function cizCanli(d) {
  $("#canliIslenen").textContent = `${d.islenen} / ${d.toplam}`;
  $("#canliSure").textContent = `${d.gecen_ms} ms`;
  $("#canliCubuk").style.width = `${d.toplam ? (d.islenen / d.toplam) * 100 : 0}%`;
  if (d.hata) mesaj(d.hata);
  if (!d.bitti || !d.denetim) return;
  $("#canliCubuk").parentElement.classList.add("bitti");
  const den = d.denetim;
  $("#canliKabul").innerHTML = `<span style="color:var(--tamam)">${den.tamam}</span> / <span style="color:var(--red)">${den.red}</span>`;
  const kutu = $("#canliDenetim");
  kutu.hidden = false;
  kutu.className = "denetim " + (den.tutarli ? "iyi" : "kotu");
  kutu.innerHTML = den.tutarli
    ? `<b>✓ Günlük tutarlı.</b><span>${den.satir} satır sira sırasıyla tek iş parçacığında yeniden işlendi; her satırın durumu ve kodu aynı çıktı. Her talep günlükte tam bir kez var.</span>`
    : `<b>✗ Günlük tutarsız.</b><div><ul>${den.hatalar.map((h) => `<li>${kacis(h)}</li>`).join("")}</ul></div>`;
  $("#gunlukTablo").innerHTML = `<thead><tr><th class="sayi">sira</th><th class="sayi">no</th><th class="sayi">işçi</th><th>durum</th></tr></thead><tbody>${
    d.gunluk.map((s) => `<tr><td class="sayi">${s.sira}</td><td class="sayi">${s.no}</td><td class="sayi">${s.isci}</td><td>${rozet(s)}</td></tr>`).join("")}</tbody>`;
}

function cizGecmis() {
  const g = durum.canliGecmis;
  const kabuller = new Set(g.map((x) => x.tamam));
  $("#gecmisNot").textContent = g.length > 1
    ? (kabuller.size > 1 ? `kabul sayısı çalıştırmadan çalıştırmaya değişti: ${[...kabuller].join(", ")}` : "kabul sayısı şimdiye kadar aynı; tekrar deneyin")
    : "aynı dosyayı art arda çalıştırın";
  $("#canliNot").textContent = durum.param ? `${durum.param.isci_sayisi} iş parçacığı · varış zamanları dikkate alınmaz · her talep islem_ms kadar gerçekten bekler` : "";
  const ilk = g[0]?.tamam;
  $("#gecmisTablo").innerHTML = `<thead><tr><th class="sayi">#</th><th class="sayi">İşçi</th><th class="sayi">Kabul</th><th class="sayi">Red</th><th class="sayi">Süre</th><th>Günlük</th></tr></thead><tbody>${
    g.map((x, i) => `<tr class="${x.tamam !== ilk ? "farkli" : ""}"><td class="sayi">${i + 1}</td><td class="sayi">${x.isci}</td><td class="sayi">${x.tamam}</td><td class="sayi">${x.red}</td><td class="sayi">${x.sure} ms</td><td>${x.tutarli ? '<span class="rozet tamam">tutarlı</span>' : '<span class="rozet red">tutarsız</span>'}</td></tr>`).reverse().join("")
  }</tbody>`;
}

// ------------------------------------------------------------------ yardımcılar
function kacis(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}
function renk(metin) {
  let h = 0;
  for (const c of String(metin)) h = (h * 31 + c.charCodeAt(0)) >>> 0;
  return `hsl(${(h * 47) % 360} 55% 46%)`;
}

// ------------------------------------------------------------------ olaylar
function baglaOlaylar() {
  $("#senaryo").addEventListener("change", (e) => senaryoSec(Number(e.target.value)));
  dosyaBagla("#dosyaBaslangic", "baslangic");
  dosyaBagla("#dosyaTalepler", "talepler");
  document.querySelectorAll("#politika button").forEach((b) => b.addEventListener("click", () => {
    durum.param.politika = b.dataset.p;
    parametreDegisti();
    cizGecmis();
  }));
  $("#dosyayaDon").addEventListener("click", () => { durum.param = { ...durum.dosyaParam }; parametreDegisti(); });

  document.querySelectorAll(".sekmeler button").forEach((b) => b.addEventListener("click", () => {
    durum.sekme = b.dataset.s;
    document.querySelectorAll(".sekmeler button").forEach((x) => x.classList.toggle("aktif", x === b));
    document.querySelectorAll(".sekme").forEach((x) => x.classList.toggle("aktif", x.id === `s-${b.dataset.s}`));
    if (durum.sekme === "kar") durum.karsilastirma ? cizKarsilastirma() : karsilastir();
    if (durum.sekme === "sim") { cizGantt(); }
    if (durum.sekme === "canli") cizGecmis();
  }));
  $("#yalnizDegisen").addEventListener("change", cizKarsilastirma);

  // gantt: tıklama zaman seçer, parçaya tıklama talebi seçer
  const kap = $("#ganttKaydir");
  let surukleniyor = false;
  const zamanFare = (e) => {
    const kutu = $("#gantt").getBoundingClientRect();
    zamanaGit((e.clientX - kutu.left - 8) / olcek());
  };
  kap.addEventListener("mousedown", (e) => {
    const parca = e.target.closest(".parca");
    if (parca) { talepSec(Number(parca.dataset.no)); }
    surukleniyor = true;
    zamanFare(e);
  });
  window.addEventListener("mousemove", (e) => { if (surukleniyor) zamanFare(e); });
  window.addEventListener("mouseup", () => { surukleniyor = false; });
  $("#zaman").addEventListener("input", (e) => zamanaGit(Number(e.target.value)));
  $("#oncekiOlay").addEventListener("click", () => olayaAtla(-1));
  $("#sonrakiOlay").addEventListener("click", () => olayaAtla(1));
  const yakinlik = (c) => { durum.yakinlik = Math.max(1, Math.min(64, durum.yakinlik * c)); cizGantt(); ganttaKaydir(durum.t, durum.t); };
  $("#yakinlas").addEventListener("click", () => yakinlik(2));
  $("#uzaklas").addEventListener("click", () => yakinlik(0.5));
  $("#sigdir").addEventListener("click", () => { durum.yakinlik = 1; cizGantt(); });
  kap.addEventListener("wheel", (e) => {
    if (!e.ctrlKey) return;
    e.preventDefault();
    yakinlik(e.deltaY < 0 ? 1.25 : 0.8);
  }, { passive: false });

  $("#talepTablosu").addEventListener("click", (e) => {
    const th = e.target.closest("th.siralanir");
    if (th) {
      const alan = th.dataset.alan;
      durum.siralama = { alan, yon: durum.siralama.alan === alan ? -durum.siralama.yon : 1 };
      return cizTablo();
    }
    const tr = e.target.closest("tr[data-no]");
    if (tr) talepSec(Number(tr.dataset.no), true);
  });
  $("#kuyruk").addEventListener("click", (e) => {
    const tk = e.target.closest(".tk");
    if (tk) talepSec(Number(tk.dataset.no));
  });
  $("#karTablo").addEventListener("click", (e) => {
    const tr = e.target.closest("tr[data-no]");
    if (!tr) return;
    document.querySelector('.sekmeler button[data-s="sim"]').click();
    talepSec(Number(tr.dataset.no), true);
  });
  $("#canliBaslat").addEventListener("click", canliBaslat);

  document.addEventListener("keydown", (e) => {
    const hedef = e.target instanceof Element ? e.target : document.body;
    if (hedef.matches("input[type=number], select") || durum.sekme !== "sim") return;
    if (e.key === "ArrowRight") { e.preventDefault(); olayaAtla(1); }
    else if (e.key === "ArrowLeft") { e.preventDefault(); olayaAtla(-1); }
    else if (e.key === "+" || e.key === "=") yakinlik(2);
    else if (e.key === "-") yakinlik(0.5);
    else if (e.key === "0") { durum.yakinlik = 1; cizGantt(); }
    else if (e.key === "Escape" && durum.secili !== null) { durum.secili = null; cizGantt(); cizTablo(); }
  });
  let yeniden = null;
  window.addEventListener("resize", () => { clearTimeout(yeniden); yeniden = setTimeout(cizGantt, 100); });
}

baglaOlaylar();
senaryolariYukle().catch((e) => mesaj("Sunucuya ulaşılamadı: " + e.message));
