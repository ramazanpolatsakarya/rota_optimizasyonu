// Makale (Ön Çalışma-2.docx) üretici; Politeknik Dergisi yazım kurallarına göre. Metindeki sayılar data.json'dan (makale/veri.py) gelir.
// Kullanım (proje kökünden, önce bir kez: cd makale && npm install):
//   node makale/belge.js [şekil klasörü] [çıktı.docx] [data.json]
// Varsayılanlar: makale/cikti/sekiller, makale/cikti/Ön Çalışma-2.docx, makale/data.json
// Sarı vurgulu [..] alanlar yazarların dolduracağı yer tutuculardır.
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, AlignmentType, Table, TableRow, TableCell, WidthType, BorderStyle,
  ImageRun, TabStopType, Footer, PageNumber, HeadingLevel, VerticalAlign,
  Math: OMath, MathRun, MathFraction, MathSubScript, MathSuperScript, MathSum,
} = require("docx");

const FIG = process.argv[2] || path.join(__dirname, "cikti", "sekiller");
const OUT = process.argv[3] || path.join(__dirname, "cikti", "Ön Çalışma-2.docx");
const DATA = process.argv[4] || path.join(__dirname, "data.json");
fs.mkdirSync(path.dirname(OUT), { recursive: true });
const data = JSON.parse(fs.readFileSync(DATA, "utf8"));
const FONT = "Times New Roman";
const TEXT_W = 9070; // A4, 2,5 cm kenar boşlukları (twip)
// Politeknik Dergisi: metin Times New Roman 12 pt. Öz, altyazılar, çizelgeler ve kaynakça da 12 pt;
// yalnızca Özet Sayfası kendi şablonundaki gibi 10 pt italiktir.
const SZ = 24, TAB_SZ = 20; // yarım punto; çizelge içi 10 pt (derginin kuralında belirtilmemiş)
const FIG_W = 604; // tam genişlik şekil (piksel, 96 dpi) = 16 cm metin genişliği
const tr = (v, nd = 2) => Number(v).toFixed(nd).replace(".", ",");
const KAYNAKCA = require("./kaynakca"); // kaynaklar.json: Politeknik Dergisi kaynak biçimi
const ATIF = KAYNAKCA.numberer(KAYNAKCA.load()); // metindeki yazar–yıl atıfları → [n], ilk geçiş sırasıyla

// ---------------------------------------------------------------- satır içi biçim: <i> <b> <sub> <sup> <ph> <hl>
// <ph>: köşeli parantezli, sarı vurgulu yer tutucu; <hl>: yazarların onaylayacağı sarı vurgulu taslak metin
function runs(text, base = {}) {
  const out = [];
  const re = /<(i|b|sub|sup|ph|hl)>(.*?)<\/\1>/g;
  let last = 0, m;
  while ((m = re.exec(text))) {
    if (m.index > last) out.push(new TextRun({ text: text.slice(last, m.index), ...base }));
    const t = m[2];
    if (m[1] === "i") out.push(new TextRun({ text: t, italics: true, ...base }));
    else if (m[1] === "b") out.push(new TextRun({ text: t, bold: true, ...base }));
    else if (m[1] === "sub") out.push(new TextRun({ text: t, subScript: true, ...base }));
    else if (m[1] === "sup") out.push(new TextRun({ text: t, superScript: true, ...base }));
    else if (m[1] === "hl") out.push(new TextRun({ text: t, highlight: "yellow", ...base }));
    else out.push(new TextRun({ text: `[${t}]`, highlight: "yellow", ...base }));
    last = m.index + m[0].length;
  }
  if (last < text.length) out.push(new TextRun({ text: text.slice(last), ...base }));
  return out;
}

const P = (text, o = {}) => new Paragraph({
  children: runs(ATIF.convert(text), o.run || {}), alignment: o.align || AlignmentType.JUSTIFIED,
  spacing: { after: o.after ?? 120, before: o.before ?? 0, line: 276 },
  indent: o.indent, keepNext: o.keepNext,
});
const H1 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_1, children: [new TextRun(t)] });
const H2 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun(t)] });
const H3 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_3, children: [new TextRun(t)] });

// ---------------------------------------------------------------- denklemler
const mr = (t) => new MathRun(t);
const sub = (b, s) => new MathSubScript({ children: [mr(b)], subScript: [mr(s)] });
const sup = (b, s) => new MathSuperScript({ children: [mr(b)], superScript: [mr(s)] });
const frac = (n, d) => new MathFraction({ numerator: n, denominator: d });
let eqNo = 0;
function EQ(children) {
  eqNo += 1;
  return new Paragraph({
    tabStops: [{ type: TabStopType.CENTER, position: Math.round(TEXT_W / 2) }, { type: TabStopType.RIGHT, position: TEXT_W }],
    spacing: { before: 80, after: 120 },
    children: [new TextRun("\t"), new OMath({ children }), new TextRun(`\t(${eqNo})`)],
  });
}

// ---------------------------------------------------------------- tablolar ve şekiller
let tabNo = 0, figNo = 0;
const thin = { style: BorderStyle.SINGLE, size: 4, color: "000000" };
const thick = { style: BorderStyle.SINGLE, size: 8, color: "000000" };
const none = { style: BorderStyle.NONE, size: 0, color: "FFFFFF" };

function TABLE(caption, headers, rows, widths, aligns, note) {
  tabNo += 1;
  const keep = rows.length <= 15; // kısa çizelgeler bölünmez; uzunlar sayfa arasında bölünebilir (başlık satırı yinelenir)
  const cell = (text, i, header, lastRow) => new TableCell({
    width: { size: widths[i], type: WidthType.DXA },
    verticalAlign: VerticalAlign.CENTER,
    margins: { top: 30, bottom: 30, left: 70, right: 70 },
    borders: { top: none, left: none, right: none, bottom: header ? thin : (lastRow ? thick : none) },
    children: [new Paragraph({
      children: runs(String(text), { size: TAB_SZ, bold: header }),
      alignment: header ? (aligns[i] === "l" ? AlignmentType.LEFT : AlignmentType.CENTER)
        : ({ l: AlignmentType.LEFT, c: AlignmentType.CENTER, r: AlignmentType.RIGHT }[aligns[i]]),
      spacing: { after: 0, line: 240 },
      keepNext: keep && !lastRow,
    })],
  });
  const body = rows.map((r, k) => new TableRow({ cantSplit: true, children: r.map((t, i) => cell(t, i, false, k === rows.length - 1)) }));
  const out = [
    new Paragraph({ children: runs(`<b>Çizelge ${tabNo}.</b> ${caption}`, { size: SZ }), keepNext: true,
      spacing: { before: 120, after: 60 } }),
    new Table({
      width: { size: TEXT_W, type: WidthType.DXA }, columnWidths: widths,
      borders: { top: thick, bottom: none, left: none, right: none, insideHorizontal: none, insideVertical: none },
      rows: [new TableRow({ tableHeader: true, cantSplit: true, children: headers.map((t, i) => cell(t, i, true, false)) }), ...body],
    }),
  ];
  out.push(new Paragraph({ children: note ? runs(note, { size: TAB_SZ }) : [], spacing: { before: 40, after: 160 } }));
  return out;
}

function FIGURE(file, caption, widthPx) {
  figNo += 1;
  const buf = fs.readFileSync(path.join(FIG, file));
  const w = buf.readUInt32BE(16), h = buf.readUInt32BE(20); // PNG IHDR
  return [
    new Paragraph({ alignment: AlignmentType.CENTER, keepNext: true, spacing: { before: 120, after: 60 },
      children: [new ImageRun({ type: "png", data: buf, transformation: { width: widthPx, height: Math.round(widthPx * h / w) } })] }),
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 180 }, children: runs(`<b>Şekil ${figNo}.</b> ${caption}`, { size: SZ }) }),
  ];
}

// ---------------------------------------------------------------- veriler
const S = Object.fromEntries(data.summary.map((r) => [r["Yöntem"], r]));
const GA = S["Genetik Algoritma"], SA = S["Benzetilmiş Tavlama"], HK = S["Held-Karp (kesin)"];
const G0S = S["GA (2-opt'suz)"], MSS = S["Çok başlangıçlı 2-opt"]; // karşılaştırma yöntemleri
const G0ES = S["GA (2-opt'suz, eşit bütçe)"], G0E1S = S["GA (2-opt'suz, eşit bütçe, p_m = 1)"];
const EVAL = (r) => r["Ort. değerlendirme"]; // koşu başına ortalama aday çözüm
const G0PCT = EVAL(G0S) / EVAL(GA) * 100, MSPCT = EVAL(MSS) / EVAL(GA) * 100;
if (G0PCT < 0.5 || G0PCT > 2) throw new Error(`2-opt'suz GA'nın bütçesi GA'nınkinin %${G0PCT.toFixed(2)}'si; "yaklaşık yüzde biri" ifadesi geçersiz.`);
if (MSPCT > 10) throw new Error(`Çok başlangıçlı 2-opt'un bütçesi GA'nınkinin %${MSPCT.toFixed(1)}'i; "küçük bir bölümü" ifadesi geçersiz.`);
const OPT = HK["En iyi (km)"];
const legs = data.hk_legs;
const optTime = legs[legs.length - 1]["Kümülatif süre (dk)"];
const [MA, MR, MT] = data.models; // kuş uçuşu, karayolu mesafe, karayolu süre optimumları
const hm = (min) => `${Math.floor(min / 60)} h ${Math.round(min % 60)} min`;
const legTo = (code) => legs.find((r) => r["Kod"] === code);
const LL = data.longest_leg, AS = data.asym, RT = data.ratio;
const airPct = tr(data.air_route_extra_pct, 1);
const FG = data.found.ga, FS = data.found.sa; // optimuma ulaşma ve en iyi çözümün bulunduğu adım
// Bölüm 3.2, 4 ve 5'teki anlatım bu sonuçlara göre yazıldı; sonuçlar değişirse metin yeniden yazılmalı.
for (const [k, f] of [["GA", FG], ["BT", FS], ["GA (kuş uçuşu)", data.air_exp.ga], ["BT (kuş uçuşu)", data.air_exp.sa]]) {
  if (f.hits !== f.runs) throw new Error(`${k} her koşuda optimuma ulaşmadı (${f.hits}/${f.runs}); Bölüm 3.2, 4 ve 5 yeniden yazılmalı.`);
}
if (FG.opt_routes !== 2 || FS.opt_routes !== 2) throw new Error("Eşit uzunluktaki iki optimum rota varsayımı (Bölüm 3.1, 3.2) artık geçerli değil.");
const K17 = data.k17.varyantlar, K17B = data.k17.temel; // Göksu Deltası temsil noktası duyarlılığı (k17_duyarlilik.py)
for (const [k, v] of Object.entries(K17)) {
  if (!v.mesafe_opt.sira_ayni || !v.sure_opt.sira_ayni) throw new Error(`K17 duyarlılığında (${k}) ziyaret sırası değişti; Bölüm 2.1 ve 4 yeniden yazılmalı.`);
}
const K17HIZ = [Math.min(...Object.values(K17).map((v) => v.k17_etap_hizi_kmsa)), Math.max(...Object.values(K17).map((v) => v.k17_etap_hizi_kmsa))];
const OG = data.osrm_guncellik; // saklanan matrislerin bugünkü OSRM verisiyle karşılaştırması (osrm_guncellik.py)
if (Math.abs(OG.mesafe_opt.once - OPT) > 0.005) throw new Error("osrm_guncellik.json saklanan matristen farklı bir optimuma göre üretilmiş; betiği yeniden çalıştırın.");
if (!OG.mesafe_opt.sira_ayni) throw new Error("Güncel OSRM verisiyle mesafe optimumunun sırası değişti; Bölüm 2.2 yeniden yazılmalı.");
if (Math.abs(OG.sure_opt.saklanan_sira_simdi - OG.sure_opt.simdi) > 0.05) throw new Error("Güncel OSRM verisiyle süre optimumu değişti; Bölüm 2.2 yeniden yazılmalı.");
if (!OG.degisen.length || OG.degisen.some((e) => !(e.km_simdi <= e.km_once && e.min_simdi <= e.min_once))) throw new Error("Güncel OSRM verisinde uzayan etap var ya da hiç değişiklik yok; Bölüm 2.2'deki “kısalmıştır” ifadesi geçersiz.");
const OGETAP = OG.degisen.map((e) => e.etap.replace("-", " → ")).join(" ve ");
const trTarih = (iso) => { const [y, m, d] = iso.split("-").map(Number); return `${d} ${["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"][m - 1]} ${y}`; };
const PS = data.pairs, K1S = data.k1_sens; // tüm (s, t) çiftleri; K1 dönüş kısıtı duyarlılığı
const NN = data.nn; // en yakın komşu rotası (Bölüm 3.1): batıdaki üç alanı sona bıraktığı anlatımı bu sıraya göre yazıldı
if (NN.order.slice(-4).join() !== "K11,K3,K13,K2") throw new Error(`En yakın komşu rotasının sonu değişti (${NN.order.join("–")}); Bölüm 3.1 yeniden yazılmalı.`);
if (PS.same_order !== 0) throw new Error("Bazı (s, t) çiftlerinde kuş uçuşu ve karayolu optimumu aynı; Öz, 3.3, 4 ve 5 yeniden yazılmalı.");
if (!K1S.same_as_opt) throw new Error("K1 duyarlılığında optimum ziyaret sırası değişti; Bölüm 2.2 yeniden yazılmalı.");
if (data.air_route_extra_pct < PS.gap_pct.q1 || data.air_route_extra_pct > PS.gap_pct.q3)
  throw new Error("Alahan–Tarsus farkı dağılımın orta kesiminde değil; Bölüm 3.3 yeniden yazılmalı.");
const sciPos = (x) => { const e = Math.floor(Math.log10(x)); return `${tr(x / 10 ** e)} × 10<sup>${e}</sup>`; };
const sci1 = (x) => { const e = Math.floor(Math.log10(x)); return `${tr(x / 10 ** e, 1)} × 10<sup>${e}</sup>`; };
// Karşılaştırma yöntemleri: 2-opt'suz GA (aynı nesil sayısı ve eşit bütçe) ve çok başlangıçlı 2-opt
// (metin bu sonuçlara göre yazıldı)
const G0 = data.found.ga0, MS = data.found.ms, G0E = data.found.ga0eq, G0E1 = data.found.ga0eq1, EB = data.eq_budget;
const AX = data.air_exp;
for (const [k, f, want] of [["2-opt'suz GA", G0, 0], ["2-opt'suz GA (kuş uçuşu)", AX.ga0, 0],
                            ["Çok başlangıçlı 2-opt", MS, MS.runs], ["Çok başlangıçlı 2-opt (kuş uçuşu)", AX.ms, AX.ms.runs],
                            ["2-opt'suz GA, eşit bütçe, p_m = 1", G0E1, G0E1.runs],
                            ["2-opt'suz GA, eşit bütçe, p_m = 1 (kuş uçuşu)", AX.ga0eq1, AX.ga0eq1.runs]]) {
  if (f.hits !== want) throw new Error(`${k}: optimuma ulaşma ${f.hits}/${f.runs}; Öz, 3.2, 4 ve 5 yeniden yazılmalı.`);
}
const tsd = (x) => Math.round(x).toLocaleString("tr-TR"); // binlik ayırıcılı tamsayı (535.830)
const tsd1 = (x) => Number(x).toLocaleString("tr-TR", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
const SITES = [
  ["K1", "Alahan Manastırı", "Bizans dönemi manastır kompleksi"],
  ["K2", "Saint Paul Anıt Müzesi ve Kuyusu", "Dinî yapı, hac yeri"],
  ["K3", "Mamure Kalesi", "Orta Çağ kalesi"],
  ["K4", "Aya Tekla (Meryemlik)", "Erken Hristiyanlık hac merkezi"],
  ["K5", "Ashab-ı Kehf Mağarası", "Dinî ziyaret yeri"],
  ["K6", "Kanlıdivane (Kanytelleis)", "Antik kent"],
  ["K7", "Cennet ve Cehennem Obrukları", "Karstik obruk (doğal miras)"],
  ["K8", "Korykos – Kızkalesi Ören Yeri", "Antik kent ve kaleler"],
  ["K9", "Adamkayalar", "Roma dönemi kaya kabartmaları"],
  ["K10", "Elaiussa Sebaste (Ayaş)", "Antik kent"],
  ["K11", "Kelenderis (Aydıncık)", "Antik kent"],
  ["K12", "Uzuncaburç (Diokaisareia)", "Antik kent"],
  ["K13", "Anemurium (Anamuryum)", "Antik kent"],
  ["K14", "Narlıkuyu", "Kıyı yerleşimi, mozaik müzesi"],
  ["K15", "Soloi Pompeiopolis", "Antik kent"],
  ["K16", "Gülek – Karboğazı", "Tarihî geçit ve yayla alanı"],
  ["K17", "Göksu Deltası", "Sulak alan (doğal miras)"],
];
const loc = Object.fromEntries(data.locations.map((r) => [r.Name, r]));
const nameOf = Object.fromEntries(SITES.map((s) => [s[0], s[1]]));

// ---------------------------------------------------------------- içerik
const C = [];
const add = (...xs) => xs.flat().forEach((x) => C.push(x));

// ---------------------------------------------------------------- Özet Sayfası (Politeknik Dergisi şablonu; en fazla 1 sayfa)
const TITLE_TR = "Kültürel Miras Gezilerinde Gerçek Yol Ağıyla Rota Optimizasyonu: Mersin Örneğinde Kesin Çözüm ve Kuş Uçuşu Uzaklıkla Karşılaştırma";
const TITLE_EN = "Route Optimization for Cultural Heritage Tours on a Real Road Network: Exact Solution and Comparison with Straight-Line Distances in Mersin, Türkiye";
const OSR = { size: 20, italics: true }; // 10 punto, italik
const osHead = (t) => new Paragraph({ children: [new TextRun({ text: t, bold: true, size: 20 })], spacing: { before: 60, after: 10 }, keepNext: true });
const osPara = (t, after = 20) => new Paragraph({ children: runs(t, OSR), alignment: AlignmentType.JUSTIFIED, spacing: { after, line: 240 } });
const osPair = (t, e) => osPara(`${t}/ ${e}`);
add(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 40 }, children: [new TextRun({ text: TITLE_TR, bold: true, size: 24 })] }));
add(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 60 }, children: [new TextRun({ text: TITLE_EN, bold: true, size: 22 })] }));
add(osHead("Önemli noktalar (Highlights)"));
[["Mersin'deki 17 miras alanı için gerçek yol ağından asimetrik mesafe ve süre matrisleri oluşturulmuştur.",
  "Asymmetric road distance and duration matrices were built for 17 heritage sites in Mersin."],
 ["Optimum rota Held-Karp ile 0,2 saniyenin altında kesin olarak bulunmuştur.",
  "The optimal tour was found exactly with Held-Karp in under 0.2 s."],
 [`Tüm ${PS.pairs} başlangıç–bitiş çiftinde kuş uçuşu optimumu karayolunda ortalama %${tr(PS.gap_pct.mean, 1)} daha uzundur.`,
  `Over all ${PS.pairs} start–end pairs, the straight-line optimum is on average ${PS.gap_pct.mean.toFixed(1)}% longer on roads.`],
 ["En verimli yöntem çok başlangıçlı 2-opt olmuştur.", "Multi-start 2-opt was the most efficient method."],
].forEach(([t, e]) => add(osPara(`❖ ${t}/ ${e}`, 10)));
add(osHead("Grafik Özet (Graphical Abstract)"));
add(osPair("Bu çalışmada 17 kültürel miras alanını kapsayan en kısa gezi rotası gerçek yol ağı verisiyle kesin olarak belirlenmiş ve kuş uçuşu uzaklıkla planlanan rotalarla karşılaştırılmıştır.",
  "The shortest tour of 17 cultural heritage sites was determined exactly with real road-network data and compared with tours planned with straight-line distances."));
{
  const buf = fs.readFileSync(path.join(FIG, "Sekil_4_optimum_rota.png"));
  const w = buf.readUInt32BE(16), h = buf.readUInt32BE(20), wp = 180;
  add(new Paragraph({ alignment: AlignmentType.CENTER, keepNext: true, spacing: { before: 40, after: 20 },
    children: [new ImageRun({ type: "png", data: buf, transformation: { width: wp, height: Math.round(wp * h / w) } })] }));
}
add(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 30 },
  children: runs("Şekil. Karayolu mesafesine göre optimum rota /Figure. Road-distance optimal tour", OSR) }));
add(osHead("Amaç (Aim)"));
add(osPair("Kültürel miras gezileri için gerçek yol ağında en kısa rotanın kesin olarak belirlenmesi ve kuş uçuşu uzaklıkla planlamanın kaybının ölçülmesi amaçlanmıştır.",
  "The aim is to find the shortest heritage tour on the real road network exactly and to measure the loss of planning with straight-line distances."));
add(osHead("Tasarım ve Yöntem (Design & Methodology)"));
add(osPair("OSRM'den alınan asimetrik karayolu matrisleriyle açık yol gezgin satıcı problemi Held-Karp ile kesin olarak çözülmüş; GA, BT, 2-opt'suz GA ve çok başlangıçlı 2-opt 30'ar koşuyla değerlendirilmiştir.",
  "The open-path traveling salesman problem was solved exactly with Held-Karp on asymmetric OSRM road matrices; GA, SA, GA without 2-opt and multi-start 2-opt were evaluated over 30 runs each."));
add(osHead("Özgünlük (Originality)"));
add(osPair("Bir kültürel miras gezisi için gerçek yol ağı verisi, kesin çözüm ve tüm başlangıç–bitiş çiftlerinin analizi birlikte ele alınmış; yerel aramanın GA'daki rolü eşit bütçeyle sınanmıştır.",
  "Real road-network data, exact solution and an all-pairs analysis are combined for a heritage tour, and the role of local search in the GA is tested at equal budget."));
add(osHead("Bulgular (Findings)"));
add(osPair(`Optimum rota ${tr(OPT)} km uzunluğundadır (${tr(optTime, 1)} min); kuş uçuşu optimumu karayolunda %${airPct} daha uzundur. GA ve BT her koşuda optimuma ulaşmış; 2-opt'suz GA aynı nesil sayısında hiç, eşit bütçe ve yeterli mutasyonla her koşuda ulaşmıştır.`,
  `The optimal tour is ${OPT.toFixed(2)} km long with ${optTime.toFixed(1)} min of driving; the straight-line optimum is ${data.air_route_extra_pct.toFixed(1)}% longer on roads. GA and SA always reached the optimum; the GA without 2-opt never did in the same number of generations, but always did with an equal budget and sufficient mutation.`));
add(osHead("Sonuç (Conclusion)"));
add(osPair("Rota planlamasında gerçek yol ağı verisi kullanılmalıdır; bu ölçekte kesin çözüm pratiktir; metasezgiseller eşit bütçeyle ve basit bir yerel aramayla da karşılaştırılmalıdır.",
  "Real road-network data should be used in route planning; exact solution is practical at this scale, and metaheuristics should be compared at equal budgets and with simple local search."));
add(osHead("Etik Standartların Beyanı (Declaration of Ethical Standards)"));
add(osPair("Bu makalenin yazar(lar)ı çalışmalarında kullandıkları materyal ve yöntemlerin etik kurul izni ve/veya yasal-özel bir izin gerektirmediğini beyan ederler.",
  "The author(s) of this article declare that the materials and methods used in this study do not require ethical committee permission and/or legal-special permission."));

// ---------------------------------------------------------------- başlık, yazar ve öz (en fazla 200 kelime)
const ABS_TR = `Kültürel miras alanlarını kısıtlı sürede gezmek isteyen ziyaretçiler için en kısa ziyaret sırası, başlangıç ve bitiş noktası sabit, açık yol türünde bir gezgin satıcı problemi (GSP) olarak modellenebilir. Bu çalışmada Mersin'deki 17 kültürel ve doğal miras alanı arasındaki uzaklıklar, kuş uçuşu yerine OpenStreetMap verisiyle çalışan OSRM yönlendirme motorundan alınan asimetrik karayolu mesafe ve süre matrisleriyle modellenmiştir. En kısa rota Held-Karp algoritmasıyla kesin olarak bulunmuş; genetik algoritma (GA) ve benzetilmiş tavlama (BT) bu optimuma göre 30'ar bağımsız koşuyla değerlendirilmiştir. Alahan Manastırı'ndan Tarsus'a uzanan optimum rota ${tr(OPT)} km uzunluğundadır (yaklaşık ${tr(optTime / 60, 1)} saat sürüş); Held-Karp bu rotayı 0,2 saniyenin altında bulmuştur. Kuş uçuşu optimumu karayolunda karayolu optimumundan %${airPct} daha uzundur; ${PS.pairs} başlangıç–bitiş çiftinin hiçbirinde iki optimum aynı değildir ve kuş uçuşu optimumu karayolunda ortalama %${tr(PS.gap_pct.mean, 1)} daha uzundur. GA ve BT her koşuda optimuma ulaşmıştır. 2-opt yerel araması kapatılan GA aynı nesil sayısında optimuma hiç ulaşamamış, eşit değerlendirme bütçesi ve yeterli mutasyonla ise her koşuda ulaşmıştır; rastgele başlangıçlara yalnızca 2-opt uygulayan basit bir yöntem bu bütçenin küçük bir bölümüyle her koşuda optimumu bulmuştur. Sonuçlar, rota planlamasında gerçek yol ağı verisinin kullanılması gerektiğini, bu ölçekte kesin çözümün pratik olduğunu ve metasezgisellerin eşit bütçeyle ve basit yerel aramayla karşılaştırılması gerektiğini göstermektedir.`;
const ABS_EN = `For visitors with limited time, the shortest visiting order of cultural heritage sites can be modeled as an open-path traveling salesman problem (TSP) with fixed endpoints. For 17 heritage sites in Mersin, Türkiye, travel costs come from asymmetric road distance and duration matrices of the OSRM routing engine instead of straight-line distances. The shortest tour is found exactly with the Held-Karp algorithm, and a genetic algorithm (GA) and simulated annealing (SA) are evaluated against it over 30 runs each. The optimal tour from Alahan Monastery to Tarsus is ${OPT.toFixed(2)} km long (about ${(optTime / 60).toFixed(1)} hours of driving), found in under 0.2 s. The straight-line optimum is ${data.air_route_extra_pct.toFixed(1)}% longer on roads than the road optimum; over all ${PS.pairs} start–end pairs the two never coincide, the difference averaging ${PS.gap_pct.mean.toFixed(1)}%. GA and SA reached the optimum in every run. Without 2-opt the GA never did so in the same number of generations, but always did given an equal evaluation budget and sufficient mutation; a simple multi-start 2-opt always did with a small fraction of that budget. Route planning should use real road data; exact solution is practical at this scale, and metaheuristics should be compared at equal budgets and against simple local search.`;
for (const [k, t] of [["Öz", ABS_TR], ["Abstract", ABS_EN]]) {
  const n = t.replace(/<[^>]+>/g, "").split(/\s+/).filter(Boolean).length;
  if (n > 200) throw new Error(`${k} ${n} kelime; Politeknik Dergisi sınırı 200.`);
}
add(new Paragraph({ alignment: AlignmentType.CENTER, pageBreakBefore: true, spacing: { after: 60 },
  children: [new TextRun({ text: TITLE_TR, bold: true, size: 28 })] }));
add(P("Araştırma Makalesi / Research Article", { align: AlignmentType.CENTER, after: 120, run: { size: SZ } }));
add(P("Ramazan POLAT<sup>1*</sup>, <ph>Ad SOYAD</ph><sup>2</sup>", { align: AlignmentType.CENTER, after: 40 }));
add(P("<sup>1</sup>Sakarya Üniversitesi, <ph>Fakülte, Bölüm</ph>, Sakarya, Türkiye (ramazanpolat@sakarya.edu.tr)", { align: AlignmentType.CENTER, after: 0, run: { size: SZ } }));
add(P("ORCID: 0000-0002-9788-5241", { align: AlignmentType.CENTER, after: 0, run: { size: SZ } }));
add(P("<sup>2</sup><ph>Kurum, Fakülte, Bölüm, Şehir, Türkiye</ph> (osman.villi@toros.edu.tr)", { align: AlignmentType.CENTER, after: 0, run: { size: SZ } }));
add(P("ORCID: 0000-0002-8174-409X", { align: AlignmentType.CENTER, after: 0, run: { size: SZ } }));
add(P("* Sorumlu yazar", { align: AlignmentType.CENTER, after: 240, run: { size: SZ } }));
add(P("<b>ÖZ</b>", { align: AlignmentType.CENTER, after: 60 }));
add(P(ABS_TR, { run: { size: SZ } }));
add(P("<b>Anahtar Kelimeler:</b> Gezgin satıcı problemi, Held-Karp, karayolu ağı, metasezgisel yöntemler, kültürel miras turizmi.", { run: { size: SZ }, after: 240 }));
add(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 120 }, children: [new TextRun({ text: TITLE_EN, bold: true, size: 24 })] }));
add(P("<b>ABSTRACT</b>", { align: AlignmentType.CENTER, after: 60 }));
add(P(ABS_EN, { run: { size: SZ } }));
add(P("<b>Keywords:</b> Traveling salesman problem, Held-Karp, road network, metaheuristics, cultural heritage tourism.", { run: { size: SZ }, after: 240 }));

// 1. GİRİŞ
add(H1("1. GİRİŞ (INTRODUCTION)"));
add(P("Kültürel miras alanları, turizmin en önemli çekim unsurları arasındadır (Richards, 2018). Ancak ziyaretçilerin vakti çoğunlukla kısıtlıdır ve geniş bir alana dağılmış çok sayıda noktayı gezmek isteyenler için ziyaret sırası, yolda geçen süreyi ve maliyeti doğrudan belirler. Mersin, Toros Dağları ile Akdeniz kıyısı arasında uzanan antik kentleri, kaleleri, erken Hristiyanlık dönemine ait hac yerleri ve doğal alanlarıyla bu açıdan zengin bir bölgedir. İlde UNESCO Dünya Mirası Geçici Listesi'nde Alahan Manastırı (2000), Saint Paul Kilisesi, Saint Paul Kuyusu ve çevresindeki tarihî doku (2000), Mamure Kalesi (2012) ve Korykos Antik Kenti (2014) yer almaktadır (UNESCO World Heritage Centre, t.y.). Bölgenin kültürel rota potansiyeli, Adana ve Mersin'i kapsayan Çukurova Kültürel Rota Sistemi çalışmasında da vurgulanmıştır (ÇEKÜL Vakfı, 2014). Kültür rotalarına ilişkin çalışmalar çoğunlukla yerel katılım, kırsal kalkınma ve rota kurgusu gibi planlama boyutlarına odaklanmakta (Üstündağ ve Özer, 2021; Gül vd., 2019), ziyaret sırasının nicel olarak optimizasyonuna daha az yer vermektedir."));
add(P("Bir nokta kümesindeki her noktaya bir kez uğrayan en kısa turun bulunması problemi gezgin satıcı problemi (GSP) olarak bilinir ve NP-zor problemler sınıfındadır (Garey ve Johnson, 1979). Başlangıcına dönen kapalı bir turda olası tur sayısı asimetrik uzaklıklarda (<i>n</i> − 1)!, simetrik uzaklıklarda (<i>n</i> − 1)!/2 ile büyür (Applegate vd., 2006; Kuzu vd., 2014); başlangıç ve bitiş noktası sabit açık bir yolda ise (<i>n</i> − 2)! farklı sıra vardır. Bu çalışmadaki 17 nokta için bu sayı 15! ≈ 1,31 × 10<sup>12</sup>'dir ve tüm sıraların tek tek denenmesi pratik değildir. GSP için kesin yöntemler, dinamik programlamaya dayalı Held-Karp algoritmasından (Bellman, 1962; Held ve Karp, 1962) dal-sınır ve kesme düzlemi yöntemlerine kadar uzanır; dal-kesme tabanlı çözücüler çok büyük örnekleri de kesin olarak çözebilmektedir (Applegate vd., 2006). Büyük problemlerde ise genetik algoritma (Holland, 1975; Goldberg, 1989; Larrañaga vd., 1999) ve benzetilmiş tavlama (tavlama benzetimi; Kirkpatrick vd., 1983) gibi metasezgisel yöntemler yaygın olarak kullanılır."));
add(P("Turist rotası tasarımı literatüründe problem, çoğunlukla ziyaret süresi, açılış saatleri ve noktaların çekicilik puanları gibi kısıtları içeren oryantiring (orienteering) problemi türleri olarak ele alınmaktadır (Souffriau vd., 2008; Vansteenwegen vd., 2011; Gavalas vd., 2014). Güncel derlemeler, oryantiring probleminin zaman pencereli ve çok günlü türleri gibi pek çok genişletmesini ve bunların çözümünde ağırlıkla sezgisel ve metasezgisel yöntemlerin kullanıldığını ortaya koymaktadır (Gunawan vd., 2016; Ruiz-Meza ve Montoya-Torres, 2022). Türkiye'deki çalışmalarda Kuzu vd. (2014), sekiz metasezgisel yöntemi 18 TSPLIB problemi üzerinde karşılaştırmış ve popülasyon temelli yöntemlerin daha iyi sonuç verdiğini bildirmiştir. Pulat ve Deveci Kocakoç (2017), başlangıç popülasyonunun ve çaprazlama operatörünün GA performansına etkisini incelemiş; Karagül (2019), 2-opt ile iyileştirilen yeni bir başlangıç sezgiseli önermiştir. Özkan vd. (2008), GA'yı yerel arama sezgileriyle birleştiren melez bir yöntemle Türkiye'nin 81 ilini karayolu bağlantısıyla dolaşan en kısa güzergâhı bulmuş ve yöntemin TSPLIB örneklerinde az sayıda nesilde bilinen en iyi çözümlere ulaştığını ya da çok yaklaştığını bildirmiştir. Gerçek uygulamalar arasında Taşyürek ve Erat (2022), Kayseri'de sayaç okuma güzergâhını karınca kolonisi ve genetik algoritma ile belirlemiş; Yılmaz Yalçıner (2021), Karadeniz Bölgesi'nde kapasite kısıtlı araç rotalama problemini benzetilmiş tavlama ile çözmüştür. GA, zaman pencereli araç rotalama problemine de uygulanmıştır (Aksakal, 2014); Hudoud (2021) ise rota planlama algoritmalarını sınıflandırarak gerçek yol ağlarındaki başarımlarını karşılaştırmıştır. Bu çalışmaların önemli bir kısmı test problemlerinde ya da Öklid uzaklıklarıyla yürütülmekte (ör. Kuzu vd., 2014; Pulat ve Deveci Kocakoç, 2017); gerçek uygulamalarda ise metasezgisel çözümler çoğu zaman kanıtlanmış bir optimumla karşılaştırılamamaktadır. Oysa dağlık ve kıyı boyunca uzanan bir bölgede kuş uçuşu uzaklık ile karayolu uzaklığı arasındaki fark büyüktür; açık kaynaklı OpenStreetMap verisi, OSMnx gibi ağ çözümleme araçları ve OSRM gibi yönlendirme motorları (Haklay ve Weber, 2008; Luxen ve Vetter, 2011; Boeing, 2017) gerçek yol ağı uzaklıklarını elde etmeyi kolaylaştırmaktadır."));
add(P("Çalışmanın katkısı yeni bir algoritma önermek değil, uygulamalı ve yöntemseldir: (i) Mersin'deki 17 kültürel ve doğal miras alanı için gerçek karayolu ağından elde edilen asimetrik mesafe ve süre matrisleri oluşturulmuş ve en kısa gezi rotası Held-Karp algoritmasıyla kesin olarak belirlenmiştir; (ii) kuş uçuşu ve karayolu uzaklıklarıyla bulunan rotalar arasındaki fark, çalışma rotasının yanı sıra tüm başlangıç–bitiş çiftleri için nicel olarak ortaya konmuş, mesafe ve süre amaçları da karşılaştırılmıştır; (iii) kesin optimum, basit bir planlama sezgiseli ve iki metasezgiselle karşılaştırılmış; GA ve BT bu optimuma göre 30'ar bağımsız koşuyla değerlendirilmiş, yerel aramanın GA'daki rolü eşit değerlendirme bütçesiyle sınanmıştır; (iv) yöntemler, harita üzerinde sonuç gösteren açık kaynaklı bir masaüstü yazılımda bir araya getirilmiştir. Makalenin geri kalanında 2. bölümde veri ve yöntemler, 3. bölümde bulgular, 4. bölümde tartışma, 5. bölümde ise sonuçlar sunulmaktadır."));

// 2. MATERYAL VE YÖNTEM
add(H1("2. MATERYAL VE YÖNTEM (MATERIAL AND METHOD)"));
add(H2("2.1. Çalışma Alanı ve Veri (Study Area and Data)"));
add(P(`Çalışmada Mersin'in kültür turizmi açısından öne çıkan, UNESCO Dünya Mirası Geçici Listesi'ndeki alanları da kapsayan 17 kültürel ve doğal miras alanı ele alınmıştır (Çizelge 1, Şekil 1). Alanların koordinatları, giriş ya da merkez noktaları esas alınarak harita üzerinden belirlenmiş ve OpenStreetMap ve Wikidata kayıtlarıyla karşılaştırılarak doğrulanmıştır (Haklay ve Weber, 2008; Vrandečić ve Krötzsch, 2014). Geniş bir alana yayılan Gülek – Karboğazı (K16) ve Göksu Deltası (K17), alan içindeki birer yol noktasıyla temsil edilmiştir. Gülek – Karboğazı'nın noktası geçitten geçen karayolu üzerindedir; Göksu Deltası'nın noktası ise deltadaki iki kuş gözlem kulesinden Paradeniz Lagünü kıyısındakine yaklaşık ${tr(K17.dogu_kule.uzaklik_mevcut_km, 1)} km uzaklıktadır. Gezinin Alahan Manastırı'nda (K1) başlayıp Tarsus'taki Saint Paul Anıt Müzesi ve Kuyusu'nda (K2) bitmesi öngörülmüştür; yazılımda başlangıç ve bitiş noktaları kullanıcı tarafından değiştirilebilmektedir.`));
add(TABLE("Çalışmada ele alınan kültürel ve doğal miras alanları (Cultural and natural heritage sites considered in the study)",
  ["Kod", "Alan", "Tür", "Boylam (°D)", "Enlem (°K)"],
  SITES.map(([k, n, t]) => [k, n, t, tr(loc[k].Longitude, 6), tr(loc[k].Latitude, 6)]),
  [700, 3150, 2960, 1130, 1130], ["l", "l", "l", "r", "r"]));
add(FIGURE("Sekil_1_calisma_alani.png", "Çalışma alanı ve miras alanlarının konumları; sağ altta Kızkalesi – Narlıkuyu çevresinin büyütülmüş görünümü (Study area and locations of the heritage sites; inset: enlarged view of the Kızkalesi – Narlıkuyu area)", FIG_W));

add(H2("2.2. Karayolu Mesafe ve Süre Matrisleri (Road Distance and Duration Matrices)"));
add(P(`Alanlar arasındaki uzaklıklar, OpenStreetMap verisi üzerinde çalışan açık kaynaklı OSRM yönlendirme motorunun (Luxen ve Vetter, 2011) tablo servisinden, herkese açık demo sunucusu (router.project-osrm.org) üzerinden otomobil profiliyle alınmıştır (Project OSRM, t.y.). Tablo servisi otomobil profiline göre en hızlı yolları bulur; mesafe matrisi bu yolların uzunluklarından oluşur, yani en kısa karayolu mesafesini değil, en hızlı yolun uzunluğunu verir (Project OSRM, t.y.). Bu nedenle karayolu mesafesine göre optimum, etapların en hızlı yollarının toplam uzunluğunu en küçükleyen ziyaret sırasıdır. Servis, her alanı en yakın yol noktasına bağlamış ve 17 × 17 boyutlu mesafe (km) ile sürüş süresi (min) matrislerini üretmiştir. Alanların yol ağına bağlanma uzaklığı en fazla ${data.snap_max_m} m'dir. Demo sunucusu kullandığı OSM verisinin tarihini bildirmediği ve veri zamanla güncellendiği için matrisler 4 Aralık 2026'da bir kez üretilip saklanmış, tüm deneyler bu dosyadan yürütülmüştür; dosya veri ve kod deposunda paylaşılmaktadır. Aynı sorgu ${trTarih(OG.tarih)} tarihinde yinelendiğinde ${OG.cift_sayisi} yönlü etaptan yalnızca ${OG.degisen.length} tanesi (${OGETAP}) değişmiş ve en fazla ${tr(OG.km_max_fark)} km ile ${tr(OG.min_max_fark)} min kısalmıştır; mesafe optimumunun ziyaret sırası aynı kalmış, uzunluğu ${tr(OG.mesafe_opt.simdi)} km olmuştur.`));
add(P(`Tek yönlü yollar ve dönüş kısıtları nedeniyle matris asimetriktir: <i>d</i>(<i>i</i>, <i>j</i>) ile <i>d</i>(<i>j</i>, <i>i</i>) arasındaki fark ortalama ${tr(AS.mean)} km, en fazla ${tr(AS.max)} km'dir (${AS.max_pair.join("–")}). Asimetrinin büyük bölümü Alahan Manastırı'ndan kaynaklanmaktadır: Manastır yolu Karaman–Silifke karayoluna (D715) yalnızca kuzey yönünde bağlandığından, güneydeki alanlara gitmek için yaklaşık 12,3 km kuzeydeki kavşaktan geri dönmek gerekmekte ve K1'den çıkışlar varışlardan ortalama ${tr(AS.k1_out_minus_in)} km daha uzun olmaktadır. K1 dışarıda bırakıldığında ortalama fark ${tr(AS.mean_wo_k1)} km'ye düşmektedir. Bu kavşakta güney yönüne doğrudan dönüş olup olmadığı arazide <ph>yazarlar tarafından doğrulanmalı</ph>. Dönüş kısıtının etkisini görmek için K1'den çıkış uzaklıkları K1'e varış uzaklıklarıyla değiştirildiğinde optimum ziyaret sırası değişmemekte (eşit uzunluktaki iki optimumdan biri elde edilmektedir), rota uzunluğu ise %${tr(-K1S.diff_pct, 1)} kısalarak ${tr(K1S.km)} km'ye inmektedir. Bu, ziyaret sırasını değiştirmeyen bir düzey kaymasıdır; büyüklüğü ise Bölüm 3.3'teki kuş uçuşu etkisiyle karşılaştırılabilir düzeydedir. Karşılaştırma amacıyla kuş uçuşu uzaklıklar da haversine bağıntısıyla, ortalama Dünya yarıçapı <i>R</i> = 6371,0088 km alınarak (Moritz, 2000) hesaplanmıştır. Her alan çifti için iki yöndeki karayolu uzaklığının ortalamasının kuş uçuşu uzaklığa oranı (dolambaç oranı) ortalama ${tr(RT.mean)} (medyan ${tr(RT.median)}; en düşük ${tr(RT.min)}, en yüksek ${tr(RT.max)}) bulunmuştur. Bu oran literatürde dolambaç katsayısı (<i>circuity factor</i>) olarak bilinir (Ballou vd., 2002; Boscoe vd., 2012).`));

add(H2("2.3. Problem Tanımı (Problem Definition)"));
add(P("<i>n</i> noktalı bir problemde başlangıç noktası <i>s</i>, bitiş noktası <i>t</i> ve <i>m</i> = <i>n</i> − 2 ara noktadan oluşan <i>M</i> kümesi verildiğinde amaç, ara noktaların π = (π<sub>1</sub>, …, π<sub>m</sub>) sıralamasını, Denklem (1)'deki toplam uzaklığı en küçükleyecek biçimde belirlemektir. Burada <i>d</i>(<i>i</i>, <i>j</i>), <i>i</i> noktasından <i>j</i> noktasına karayolu uzaklığıdır ve asimetrik olabilir; amaç süre olarak seçildiğinde <i>d</i> yerine süre matrisi kullanılır.", { keepNext: true }));
add(EQ([mr("C(π)=d(s,"), sub("π", "1"), mr(")+"),
  new MathSum({ children: [mr("d("), sub("π", "i"), mr(","), sub("π", "i+1"), mr(")")], subScript: [mr("i=1")], superScript: [mr("m−1")] }),
  mr("+d("), sub("π", "m"), mr(",t)")]));
add(P("Bu problem, kapalı GSP'nin uç noktaları sabit açık yol türüdür. Çalışmadaki örnekte <i>m</i> = 15 olduğundan çözüm uzayı 15! ≈ 1,31 × 10<sup>12</sup> sıradan oluşmaktadır."));

add(H2("2.4. Held-Karp Algoritması (Held-Karp Algorithm)"));
add(P("Held-Karp algoritması (Bellman, 1962; Held ve Karp, 1962), GSP'yi alt kümeler üzerinde dinamik programlama ile kesin olarak çözer. <i>D</i>(<i>S</i>, <i>k</i>), <i>s</i> noktasından çıkıp <i>S</i> ⊆ <i>M</i> kümesindeki noktaların hepsine birer kez uğrayan ve <i>k</i> ∈ <i>S</i> noktasında biten en kısa yolun uzunluğu olmak üzere başlangıç değerleri Denklem (2), yineleme bağıntısı Denklem (3), optimum rota uzunluğu ise Denklem (4) ile hesaplanır.", { keepNext: true }));
add(EQ([mr("D({k},k)=d(s,k),  k∈M")]));
add(EQ([mr("D(S,k)="), sub("min", "j∈S∖{k}"), mr("[D(S∖{k},j)+d(j,k)],  |S|≥2")]));
add(EQ([sup("C", "*"), mr("="), sub("min", "k∈M"), mr("[D(M,k)+d(k,t)]")]));
add(P("Algoritmanın zaman karmaşıklığı O(2<sup>m</sup> <i>m</i><sup>2</sup>), bellek gereksinimi O(2<sup>m</sup> <i>m</i>)'dir. Bu çalışmadaki örnekte 2<sup>15</sup> = 32.768 alt küme ve <i>k</i> ∈ <i>S</i> koşulunu sağlayan <i>m</i>·2<sup>m−1</sup> = 245.760 durum incelenmektedir. Algoritma NumPy (Harris vd., 2020) ile vektörel olarak uygulanmış, her durum için önceki noktanın tutulmasıyla optimum sıra geriye doğru elde edilmiştir. Yineleme yönlü uzaklıkları kullandığından asimetrik matrislerde de doğrudur. Yazılımda, kişisel bilgisayarda birkaç saniyede çözüm alınabilmesi için en fazla 20 ara nokta kabul edilmektedir (Bölüm 3.4)."));

add(H2("2.5. Genetik Algoritma (Genetic Algorithm)"));
add(P("Genetik algoritmada her birey, ara noktaların bir permütasyonu ile temsil edilir ve uygunluk değeri Denklem (1)'deki rota uzunluğudur. Başlangıç popülasyonu <i>P</i> rastgele rotadan oluşur. Her nesilde ebeveynler doğrusal sıralamaya dayalı seçimle (Baker, 1985) belirlenir; uzunluğa göre sıralanan popülasyonda <i>r</i>. sıradaki (<i>r</i> = 1 en kısa) bireyin seçilme olasılığı Denklem (5) ile verilir.", { keepNext: true }));
add(EQ([mr("p(r)=2(P−r+1) / [P(P+1)]")]));
add(P("Çaprazlama, kapalı turlar için önerilen açgözlü alt tur çaprazlamasının (<i>greedy subtour crossover</i>, GSX; Sengoku ve Yoshihara, 1998) bir uyarlamasıdır: rastgele seçilen bir nokta çocuğun ilk ara noktası yapılır; birinci ebeveynde bu noktayı izleyen noktalar çocuğun başından, ikinci ebeveynde bu noktadan önce gelen noktalar ise çocuğun sonundan başlayarak, daha önce eklenmiş bir noktaya rastlanana kadar sırayla eklenir. Ebeveynler GSX'teki gibi döngüsel olarak dolaşılır (dizinin sonundan başına geçilir) ve kalan noktalar rastgele sırayla aradaki boşluğa yerleştirilir. Bu uyarlamanın, uç noktaları sabit açık yolda iki sonucu vardır: seçilen nokta her zaman başlangıç noktasından hemen sonra ziyaret edilir ve döngüsel dolaşma, ebeveynlerin hiçbirinde bulunmayan kenarlar üretebilir. Bu kusurlar her çocuğa uygulanan 2-opt ile kısmen giderilmektedir. Her nesilde <i>λ</i> çocuk üretilir. Mutasyon, her nesilde <i>p</i><sub>m</sub> olasılıkla rastgele seçilen bir rotada bir noktanın başka bir konuma taşınmasıdır (araya ekleme mutasyonu). Popülasyonda zaten bulunan rotalar yeniden eklenmez; ebeveynler ve çocuklar birlikte sıralanır ve en kısa <i>P</i> rota bir sonraki nesle aktarılır (elitist yerleştirme). Üretilen her yeni rotaya bir tur 2-opt yerel araması (Croes, 1958) uygulandığından yöntem, hibrit (memetik) bir GA'dır (Moscato, 1989). 2-opt'ta başlangıç ve bitiş noktaları sabit tutularak ara noktaların en az iki noktadan oluşan her ardışık parçasının ters çevrilmesi denenir (<i>m</i>(<i>m</i> − 1)/2 = 105 hamle); rotayı kısaltan hamle bulunduğu anda uygulanır. Asimetrik matriste bir rota parçası ters çevrildiğinde parçanın iç kenarlarının yönü de değiştiğinden 2-opt kazancı, ileri ve geri yön kenar toplamları önek dizilerinde tutularak her aday için O(1) zamanda tam olarak hesaplanmıştır. Algoritma <i>G</i> nesil sonunda durur. Akış şeması Şekil 2a'da, parametreler Çizelge 2'de verilmiştir."));

add(H2("2.6. Benzetilmiş Tavlama (Simulated Annealing)"));
add(P("Benzetilmiş tavlama (Kirkpatrick vd., 1983) rastgele bir başlangıç rotasıyla başlar. Her adımda rotanın rastgele seçilen bir parçası ters çevrilerek komşu çözüm üretilir (2-opt hamlesi). Rota uzunluğundaki değişim Δ<i>C</i> olmak üzere komşu çözüm, Metropolis ölçütüne (Metropolis vd., 1953) göre Denklem (6)'daki olasılıkla kabul edilir; böylece daha uzun rotalar da yüksek sıcaklıkta kabul edilerek yerel optimumlardan kaçınılır.", { keepNext: true }));
add(EQ([mr("p("), mr("kabul"), mr(")="), mr("min"), mr("{1, "), mr("exp"), mr("(−ΔC/T)}")]));
add(P("Her sıcaklıkta <i>L</i> komşu denendikten sonra sıcaklık Denklem (7)'deki geometrik soğutma ile düşürülür ve <i>T</i> ≤ <i>T</i><sub>min</sub> olduğunda algoritma durur. Bu durumda sıcaklık adımı sayısı <i>Q</i>, Denklem (8) ile belirlenir (denemeler <i>T</i><sub>0</sub>, …, <i>T</i><sub>Q−1</sub> sıcaklıklarında yapılır). Uzaklıklar km cinsinden olduğundan sıcaklık da km biriminde yorumlanmalıdır. Arama boyunca bulunan en kısa rota saklanır ve sonuç olarak döndürülür. Akış şeması Şekil 2b'de verilmiştir.", { keepNext: true }));
add(EQ([sub("T", "q+1"), mr("=α·"), sub("T", "q")]));
add(EQ([mr("Q=⌈"), mr("ln"), mr("("), sub("T", "min"), mr("/"), sub("T", "0"), mr(")/"), mr("ln"), mr(" α⌉=3.675")]));
add(TABLE("Algoritma parametreleri (Algorithm parameters)",
  ["Yöntem", "Parametre", "Değer"],
  [["Genetik algoritma", "Popülasyon büyüklüğü (<i>P</i>)", "50"],
   ["", "Nesil başına çocuk sayısı (<i>λ</i>)", "10"],
   ["", "Nesil sayısı (<i>G</i>)", "500"],
   ["", "Mutasyon olasılığı (<i>p</i><sub>m</sub>, nesil başına)", "0,01"],
   ["", "Yerel arama", "Her yeni rotaya bir tur 2-opt"],
   ["Benzetilmiş tavlama", "Başlangıç sıcaklığı (<i>T</i><sub>0</sub>)", "1000"],
   ["", "Bitiş sıcaklığı (<i>T</i><sub>min</sub>)", "10<sup>−5</sup>"],
   ["", "Soğuma katsayısı (α)", "0,995"],
   ["", "Sıcaklık başına deneme (<i>L</i>)", "100"],
   ["", "Sıcaklık adımı / toplam deneme", "3.675 / 367.500"],
   ["Held-Karp", "En fazla ara nokta", "20"],
   ["Karşılaştırma yöntemleri", "2-opt'suz GA: nesil sayısı (aynı / eşit bütçe)", `500 / ${tsd(EB.gens)}`],
   ["", "2-opt'suz GA, eşit bütçe, <i>p</i><sub>m</sub> = 1: nesil sayısı", tsd(EB.gens1)],
   ["", "Çok başlangıçlı 2-opt: başlangıç sayısı", String(data.ms_starts)]],
  [2500, 4170, 2400], ["l", "l", "l"]));
add(FIGURE("Sekil_2_akis_semalari.png", "(a) Genetik algoritma ve (b) benzetilmiş tavlama akış şemaları (Flowcharts of the genetic algorithm (a) and simulated annealing (b))", FIG_W));

add(H2("2.7. Yazılım ve Deney Düzeni (Software and Experimental Setup)"));
add(P(`Yöntemler, Python ile geliştirilen ve PyQt6 arayüzü üzerinden çalışan bir masaüstü yazılımda uygulanmıştır (Şekil 3). Kullanıcı, konumları ve isteğe bağlı olarak mesafe ve süre matrislerini içeren Excel dosyasını yükler, başlangıç ve bitiş noktalarını ve yöntem parametrelerini girer; sonuç rota, harita üzerinde OSRM'den alınan yol geometrisiyle ve ziyaret sırasıyla gösterilir; her etabın ve rotanın tamamının karayolu mesafesi ile sürüş süresi de raporlanır ve rota Excel dosyasına aktarılabilir. “Mesafe” satırı saklanan matrisle bulunan uzunluğu, “Karayolu” satırı ise rotanın OSRM'den anlık sorgulanan uzunluğunu ve süresini gösterir; Şekil 3'teki ${tr(OG.mesafe_opt.once)} ve ${tr(OG.mesafe_opt.simdi)} km değerleri arasındaki fark, Bölüm 2.2'de belirtilen veri güncellemesinden kaynaklanır. Karayolu matrisleri ayrı bir komut dosyasıyla OSRM'den üretilmektedir.`));
add(P(`Held-Karp bir kez, GA ve BT ise farklı rastgele sayı tohumlarıyla (0–29) 30'ar kez bağımsız olarak çalıştırılmıştır. GA'nın başarısında yerel aramanın payını görmek için iki karşılaştırma yöntemi de aynı tohumlarla çalıştırılmıştır: yeni rotalara 2-opt uygulanmayan GA (2-opt'suz GA) ve ${data.ms_starts} rastgele rotanın her birine 2-opt'u iyileşme kalmayana kadar uygulayıp en kısasını seçen çok başlangıçlı 2-opt. Yöntemlerin harcadığı emek, değerlendirilen aday çözüm sayısıyla (bütçe) ölçülmüştür: oluşturulan her rota ve 2-opt'un denediği her hamle birer aday sayılır; 15 ara noktada bir 2-opt turu ${EB.moves} hamle dener, BT'de ise her komşu denemesi bir adaydır. Buna göre 2-opt'lu GA bir koşuda yaklaşık ${tsd(EB.budget)} aday değerlendirir. 2-opt'suz GA'nın başarısızlığının yalnızca daha az aday değerlendirmesinden kaynaklanıp kaynaklanmadığını görmek için bu GA, aynı bütçeye ulaşacak nesil sayısıyla (${tsd(EB.gens)} nesil) da çalıştırılmıştır (eşit bütçe). Mutasyonun etkisini görmek için eşit bütçeli koşular her nesilde bir mutasyonla (<i>p</i><sub>m</sub> = 1; ${tsd(EB.gens1)} nesil) tekrarlanmıştır. Her koşu için rota uzunluğu, optimumdan sapma (Denklem 9), en iyi çözümün bulunduğu son iyileşme adımı (GA'da nesil, BT'de sıcaklık adımı, çok başlangıçlı 2-opt'ta başlangıç sırası), değerlendirilen aday çözüm sayısı ve çalışma süresi kaydedilmiştir.`, { keepNext: true }));
add(EQ([mr("Sapma (%)"), mr("=100·(C−"), sup("C", "*"), mr(")/"), sup("C", "*")]));
add(P(`Metasezgiseller stokastik olduğundan başarımları tek bir koşuyla değil, bağımsız koşuların sonuçlarıyla değerlendirilmiştir (Derrac vd., 2011). Hesaplama yükü açısından GA bir koşuda yaklaşık 5.055 rota üretmekte ve her birinde 105 aday 2-opt hamlesi değerlendirmekte (yaklaşık 5,3 × 10<sup>5</sup> değerlendirme), BT ise 367.500 komşu çözüm denemektedir; iki yöntemin arama bütçeleri aynı mertebededir, ancak GA'daki değerlendirmeler O(1), BT'nin asimetrik matristeki değerlendirmeleri ise rotanın yeniden hesaplanmasıyla O(<i>m</i>) zamanlıdır. Çok başlangıçlı 2-opt başlangıç başına ortalama ${tr(data.ms_passes, 1)} tur, yani bir koşuda yaklaşık ${sci1(data.ms_starts * data.ms_passes * 105)} aday hamle değerlendirmektedir. Deneyler Intel Core Ultra 9 285K işlemci ve 64 GB bellek bulunan bir bilgisayarda, Windows 11 işletim sistemi altında Python 3.14 ve NumPy 2.5 ile yürütülmüştür.`));
add(FIGURE("Sekil_3_yazilim_arayuzu.png", "Geliştirilen yazılımın arayüzü: Held-Karp sonucu; başlangıç ve bitiş noktaları dosyadaki sıra numarasıyla, 0'dan başlayarak girilir; rota OSRM'den alınan yol geometrisiyle çizilmiş, noktalar ziyaret sırasına göre numaralandırılmıştır; rota satırındaki numaralar alan kodlarıdır, örneğin 11 = K11 (User interface of the developed software showing the Held-Karp result)", FIG_W));

// 3. BULGULAR
add(H1("3. BULGULAR (RESULTS)"));
add(H2("3.1. Optimum Rota (Optimal Route)"));
add(P(`Held-Karp algoritmasıyla karayolu mesafesine göre bulunan optimum rotanın uzunluğu ${tr(OPT)} km, toplam sürüş süresi ${tr(optTime, 1)} min (yaklaşık ${hm(optTime)}) olarak bulunmuştur. Rota Alahan Manastırı'ndan güneye inerek önce batıdaki kıyı alanlarını (Kelenderis, Anemurium, Mamure Kalesi), ardından Aya Tekla ve Göksu Deltası'nı, Narlıkuyu ile Cennet ve Cehennem Obrukları'nı ziyaret etmekte; iç kesimdeki Uzuncaburç ve Adamkayalar'a çıktıktan sonra Korykos, Elaiussa Sebaste ve Kanlıdivane ile kıyıya dönmekte; Soloi Pompeiopolis, Ashab-ı Kehf ve Gülek – Karboğazı üzerinden Tarsus'ta sona ermektedir (Çizelge 3, Şekil 4). En uzun etap, D715 üzerindeki geri dönüşü de içeren Alahan Manastırı – Kelenderis etabıdır (${tr(LL.km)} km). Aya Tekla – Göksu Deltası etabı ise yalnızca ${tr(legTo("K17")["Ara mesafe (km)"])} km olmasına karşın düşük hızlı yollar nedeniyle ${tr(legTo("K17")["Ara süre (dk)"], 1)} min sürmektedir. Mesafe bakımından optimum tek değildir: Kelenderis, Antalya–Mersin karayoluna ${tr(data.snap_m.K11, 1)} m'den bağlandığından bu yoldan geçen etaplar Kelenderis'i uzunluklarını değiştirmeden içerebilmektedir. Alahan Manastırı'ndan Anemurium'a inen etap da, Mamure Kalesi'nden Aya Tekla'ya giden etap da bu noktadan geçtiği için Kelenderis'in Anemurium dönüşünde ziyaret edildiği K1–K13–K3–K11–K4 başlangıcı da aynı uzunlukta bir rota vermektedir; iki rota arasındaki süre farkı ihmal edilebilir düzeydedir (< 0,1 min). Bu eşitlik, noktaların yol ağına bağlanmasından doğan bir yapaylıktır.`));
add(FIGURE("Sekil_4_optimum_rota.png", "Karayolu mesafesine göre optimum rota; numaralar ziyaret sırasını, çizgi OSRM ile elde edilen yol geometrisini göstermektedir, sağ altta Kızkalesi – Narlıkuyu çevresi (Road-distance optimal tour; numbers show the visiting order and the line the OSRM road geometry)", FIG_W));
add(TABLE("Karayolu mesafesine göre Held-Karp optimum rotası (Held-Karp optimal tour for road distance)",
  ["Sıra", "Kod", "Alan", "Ara mesafe (km)", "Kümülatif (km)", "Ara süre (min)", "Kümülatif süre (min)"],
  legs.map((r) => [String(r["Sıra"] + 1), r["Kod"], nameOf[r["Kod"]], tr(r["Ara mesafe (km)"]), tr(r["Kümülatif (km)"]), tr(r["Ara süre (dk)"], 1), tr(r["Kümülatif süre (dk)"], 1)]),
  [560, 620, 3010, 1220, 1220, 1120, 1320], ["c", "l", "l", "r", "r", "r", "r"],
  "Not: Değerler ayrı ayrı yuvarlandığından ara değerlerin toplamı kümülatif değerden son basamakta farklı olabilir."));
add(P(`Optimizasyonun pratik değerini görmek için optimum rota, her adımda en yakın ziyaret edilmemiş alana giden en yakın komşu sezgiseliyle (Rosenkrantz vd., 1977) de karşılaştırılmıştır. Alahan Manastırı'ndan başlayan en yakın komşu rotası batıdaki Kelenderis, Mamure Kalesi ve Anemurium'u sona bıraktığından bu alanlardan Tarsus'a uzun bir dönüş yolu içermektedir. Bu rota ${tr(NN.km)} km uzunluğundadır; optimumdan ${tr(NN.over_opt_km)} km (%${tr(NN.over_opt_pct, 1)}) daha uzundur ve sürüşü ${tr(NN.min - optTime, 1)} min daha uzun sürmektedir.`));

add(H2("3.2. Algoritmaların Karşılaştırılması (Comparison of the Algorithms)"));
const row = (name, r, step) => [name, tr(r["En iyi (km)"]), tr(r["Ortalama (km)"]), tr(r["Std. sapma (km)"]), tr(r["En kötü (km)"]), r["Optimuma ulaşma"], tr(r["Ort. sapma (%)"]), step, tsd(EVAL(r)), tr(r["Ort. çalışma süresi (sn)"], 2)];
add(P(`Çizelge 4, 30 bağımsız koşunun sonuçlarını özetlemektedir. GA ve BT, 30 koşunun tamamında Held-Karp optimumuna ulaşmış; iki yöntem de Bölüm 3.1'de belirtilen eşit uzunluktaki iki optimum rotayı bulmuştur. GA, ${FG.step0} koşuda optimumu başlangıç popülasyonunda, yani rastgele üretilip 2-opt ile iyileştirilen 50 rota arasında bulmuş; diğer koşularda da en geç ${FG.step_max}. nesilde optimuma ulaşmıştır. BT ise optimuma ortalama ${Math.round(FS.step_mean)}. sıcaklık adımında (en erken ${FS.step_min}., en geç ${FS.step_max}. adımda), yani soğuma sürecinin yaklaşık ilk dörtte birinde ulaşmıştır.`));
add(P(`Çalışma süreleri Held-Karp için ${tr(HK["Ort. çalışma süresi (sn)"], 2)} s, GA için ${tr(GA["Ort. çalışma süresi (sn)"], 2)} s ve BT için ${tr(SA["Ort. çalışma süresi (sn)"], 2)} s'dir. GA, optimumu çoğu koşuda başlangıç popülasyonunda bulmasına karşın 500 nesil boyunca çalıştığından süresinin büyük bölümünü iyileşme sağlamayan nesillerde geçirmiştir. Aynı deney kuş uçuşu uzaklıklarla tekrarlandığında da GA ve BT 30 koşunun tamamında optimuma (${tr(data.air_exp.opt)} km) ulaşmış; Held-Karp bu problemi ${tr(data.air_exp.hk_sec)} s'de çözmüştür.`));
add(P(`Karşılaştırma yöntemleri 2-opt'un GA'daki rolünü göstermektedir. Aynı parametrelerle (500 nesil) 2-opt yerel araması kapatılan GA hiçbir koşuda optimuma ulaşamamış; ortalama rota uzunluğu ${tr(G0S["Ortalama (km)"])} km (%${tr(G0S["Ort. sapma (%)"])} sapma), en iyi sonucu ${tr(G0S["En iyi (km)"])} km olmuştur. Ancak bu GA, 2-opt'lu GA'nın yaklaşık yüzde biri kadar aday çözüm değerlendirmektedir (Çizelge 4). Bütçe eşitlendiğinde 2-opt'suz GA ${G0E.hits} koşuda optimuma ulaşmış (ortalama sapma %${tr(G0ES["Ort. sapma (%)"])}); her nesilde bir mutasyon uygulandığında ise 30 koşunun tamamında optimumu ortalama ${tsd(G0E1.step_mean)}. nesilde (en geç ${tsd(G0E1.step_max)}.) bulmuştur. Dolayısıyla 2-opt, GA'nın optimuma ulaşmasının tek yolu değildir; GA'nın optimuma 500 nesil içinde, yani çok daha az aday değerlendirerek ulaşmasını sağlamaktadır. ${data.ms_starts} rastgele rotaya 2-opt'u yerel optimuma kadar uygulayan çok başlangıçlı 2-opt ise 30 koşunun tamamında optimumu ortalama ${Math.round(MS.step_mean)}. başlangıçta (en geç ${MS.step_max}.) bulmuştur; bunun için koşu başına ortalama ${tsd(EVAL(MSS))} aday (GA'nın bütçesinin %${tr(MSPCT, 1)}) ve ${tr(MSS["Ort. çalışma süresi (sn)"], 2)} s yetmiştir. Kuş uçuşu deneyinde de 2-opt'suz GA aynı nesil sayısında hiçbir koşuda, eşit bütçeyle ${AX.ga0eq.hits} koşuda ve her nesilde bir mutasyonla 30 koşunun tamamında optimuma ulaşmış; çok başlangıçlı 2-opt her koşuda ulaşmıştır.`));
add(TABLE("Yöntemlerin 30 bağımsız koşudaki sonuçları; karayolu mesafesi, uzunluklar km, süreler s (Results of the methods over 30 independent runs; road distance, lengths in km, times in s)",
  ["Yöntem", "En iyi", "Ortalama", "Std. sapma", "En kötü", "Optimuma ulaşma", "Ort. sapma (%)", "Ort. son iyileşme adımı", "Ort. aday çözüm", "Ort. süre (s)"],
  [row("Genetik algoritma", GA, `${tr(GA["Ort. son iyileşme adımı"], 1)} / 500`),
   row("Benzetilmiş tavlama", SA, `${tr(SA["Ort. son iyileşme adımı"], 1)} / 3.675`),
   row("2-opt'suz GA", G0S, `${tr(G0S["Ort. son iyileşme adımı"], 1)} / 500`),
   row("2-opt'suz GA, eşit bütçe", G0ES, `${tsd1(G0ES["Ort. son iyileşme adımı"])} / ${tsd(EB.gens)}`),
   row("2-opt'suz GA, eşit bütçe, <i>p</i><sub>m</sub> = 1", G0E1S, `${tsd1(G0E1S["Ort. son iyileşme adımı"])} / ${tsd(EB.gens1)}`),
   row("Çok başlangıçlı 2-opt", MSS, `${tr(MSS["Ort. son iyileşme adımı"], 1)} / ${data.ms_starts}`),
   ["Held-Karp (kesin)", tr(HK["En iyi (km)"]), "–", "–", "–", "kesin", "0,00", "–", "–", tr(HK["Ort. çalışma süresi (sn)"], 2)]],
  [1900, 760, 800, 760, 760, 800, 780, 1050, 900, 560], ["l", "r", "r", "r", "r", "c", "r", "c", "r", "r"],
  `Not: Son iyileşme adımı, GA'da en iyi rotanın bulunduğu nesli, BT'de sıcaklık adımını, çok başlangıçlı 2-opt'ta başlangıç sırasını gösterir. GA'da ${FG.step0} koşuda optimum başlangıç popülasyonunda (0. nesil), diğerlerinde en geç ${FG.step_max}. nesilde bulunmuştur. Aday çözüm, oluşturulan rota ve 2-opt hamlesi sayısıdır (Bölüm 2.7). Karşılaştırma yöntemleri aynı tohumlarla çalıştırılmıştır.`));

add(H2("3.3. Uzaklık Modelinin ve Amaç Fonksiyonunun Etkisi (Effect of the Distance Model and the Objective Function)"));
add(P(`Çizelge 5, farklı uzaklık modelleri ve amaçlarla elde edilen optimum rotaları karşılaştırmaktadır. Kuş uçuşu uzaklığa göre optimum olan rota karayolunda ${tr(MA.road)} km uzunluğundadır; karayolu optimumundan ${tr(data.air_route_extra_km)} km (%${airPct}) daha uzundur ve ${tr(data.air_route_extra_min, 1)} min daha uzun sürmektedir. İki rota ziyaret sırasında da ayrışmaktadır: kuş uçuşu modeli batıda önce Mamure Kalesi'ne inerken karayolu optimumunun eşit uzunluktaki iki biçimi de Mamure Kalesi'ni Anemurium'dan sonra ziyaret etmektedir; Aya Tekla ile Göksu Deltası'nın ve rotanın sonundaki Ashab-ı Kehf ile Gülek – Karboğazı'nın sırası ve Uzuncaburç'un rotaya katıldığı nokta da iki modelde farklıdır. Kuş uçuşu uzaklıklarla planlama yapıldığında rota uzunluğu da büyük ölçüde eksik tahmin edilmektedir: kuş uçuşu optimumu ${tr(MA.air)} km görünürken aynı rota karayolunda ${tr(MA.road)} km uzunluğundadır (%${tr(data.air_underestimate_pct, 1)} eksik tahmin). Kuş uçuşu uzaklık karayolu uzaklığının alt sınırı olduğundan bu eksik tahmin beklenen bir sonuçtur; asıl önemli olan, ziyaret sırasının değişmesinden kaynaklanan kayıptır. Sürüş süresi en küçüklendiğinde ise ${tr(MT.time, 1)} min süren bir rota elde edilmektedir; bu rota mesafe optimumundan ${tr(data.time_saving_min, 1)} min (%${tr(data.time_saving_pct, 1)}) daha kısa sürmekte, buna karşın ${tr(data.time_extra_km)} km (%${tr(data.time_extra_pct)}) daha uzundur.`));
add(TABLE("Uzaklık modeli ve amaç fonksiyonuna göre optimum rotalar (Optimal tours by distance model and objective function)",
  ["Amaç", "Kuş uçuşu (km)", "Karayolu (km)", "Süre (min)", "Ziyaret sırası"],
  data.models.map((m) => [m["Amaç"], tr(m.air), tr(m.road), tr(m.time, 1), m.order.join("–")]),
  [1500, 1000, 1000, 850, 4720], ["l", "r", "r", "r", "l"]));

add(P(`Bu farkın seçilen başlangıç ve bitiş noktalarına özgü olup olmadığını görmek için 17 alanın tüm ${PS.pairs} sıralı başlangıç–bitiş çifti için kuş uçuşu ve karayolu optimumları Held-Karp ile ayrı ayrı bulunmuştur (${PS.problems} problem, toplam ${tr(PS.hk_total_sec, 0)} s). Hiçbir çiftte kuş uçuşu optimumu karayolu optimumuyla aynı çıkmamıştır. Kuş uçuşu optimumu karayolunda, karayolu optimumundan ortalama %${tr(PS.gap_pct.mean)} (medyan %${tr(PS.gap_pct.median)}; alt ve üst çeyrek %${tr(PS.gap_pct.q1)} ve %${tr(PS.gap_pct.q3)}; en az %${tr(PS.gap_pct.min)}, en çok %${tr(PS.gap_pct.max)}) ve ortalama ${tr(PS.gap_km_mean)} km daha uzundur (Şekil 5). Alahan–Tarsus çiftindeki fark (%${airPct}) bu dağılımın orta kesimindedir. Fark ${data.pairs_lt1} çiftte %1'in altında kalmaktadır. Çiftler aynı 17 noktayı paylaştığından bu analiz başka bölgelere genelleme değil, sonucun başlangıç ve bitiş noktası seçimine karşı sağlam olduğunu göstermektedir. Kuş uçuşu modeli rota uzunluğunu da bütün çiftlerde eksik tahmin etmektedir (%${tr(PS.underestimate_pct.min, 1)}–${tr(PS.underestimate_pct.max, 1)}).`));
add(FIGURE("Sekil_5_tum_ciftler.png", `17 alanın tüm ${PS.pairs} başlangıç–bitiş çiftinde kuş uçuşu optimumunun karayolu optimumuna göre fazlalığı; %1'lik dilimler, kesikli çizgi medyanı, üçgen Alahan → Tarsus çiftini göstermektedir (Excess road length of the straight-line optimum over the road optimum for all ${PS.pairs} start–end pairs)`, Math.round(FIG_W * 9 / 16)));
add(H2("3.4. Held-Karp Algoritmasının Ölçeklenebilirliği (Scalability of the Held-Karp Algorithm)"));
const SC = Object.fromEntries(data.scaling.map((r) => [r.m, r]));
add(P(`Held-Karp algoritmasının ara nokta sayısına göre çalışma süresi ve bellek gereksinimi, elemanları U(1, 100) dağılımından üretilen rastgele asimetrik matrislerle ölçülmüştür (Çizelge 6). Ara nokta sayısı 15'ten 20'ye çıktığında olası sıra sayısı yaklaşık 1,9 milyon kat artarken Held-Karp'ın süresi ${tr(SC[15].sec_median)} s'den ${tr(SC[20].sec_median)} s'ye yükselmekte, dinamik programlama tablolarının bellek gereksinimi ise yaklaşık ${Math.round(SC[20].mem_mib / SC[15].mem_mib)} kat artmaktadır. Ölçülen en büyük örnek ${data.scaling[data.scaling.length - 1].n} noktalıdır; bellek her ek ara noktada iki katından fazla arttığından bu uygulamayla 23 ara noktada (25 toplam nokta) yaklaşık 1,6 GiB, 25 ara noktada (27 toplam nokta) yaklaşık 7 GiB gerekir. Bu nedenle yöntem yaklaşık 25 toplam noktanın ötesinde kişisel bilgisayarlarda pratik olmaktan çıkar; yazılım ise 20 ara noktayla sınırlandırılmıştır. Bu sınır Held-Karp'ın bu uygulamasına özgüdür: kullanılmayan durumlar tablodan çıkarılarak bellek yaklaşık yarıya indirilebilir; tamsayılı programlama ve dal-kesme tabanlı kesin yöntemler ise çok daha büyük örnekleri çözebilmektedir (Applegate vd., 2006).`));
add(TABLE("Held-Karp algoritmasının çalışma süresi ve bellek gereksinimi (Run time and memory requirement of the Held-Karp algorithm)",
  ["Ara nokta (<i>m</i>)", "Toplam nokta (<i>n</i>)", "Olası sıra sayısı (<i>m</i>!)", "Süre (s)", "Bellek (MiB)"],
  data.scaling.map((r) => [String(r.m), String(r.n), sciPos(r.perms), tr(r.sec_median), tr(r.mem_mib, 1)]),
  [1700, 1700, 2270, 1700, 1700], ["c", "c", "c", "r", "r"],
  `Not: Süreler ${data.ek_tekrar} tekrarın medyanıdır. Bellek, dinamik programlama tablosu (float64) ile önceki nokta tablosunun (int8) toplamıdır (1 MiB = 2<sup>20</sup> bayt).`));

// 4. TARTIŞMA
add(H1("4. TARTIŞMA (DISCUSSION)"));
add(P(`Bulgular, bu ölçekteki bir kültürel miras gezisi için kesin çözümün hem pratik hem de değerli olduğunu göstermektedir: basit bir planlama kuralı olan en yakın komşu sezgiseliyle oluşturulan rota optimumdan %${tr(NN.over_opt_pct, 1)} daha uzundur. Held-Karp algoritması 17 noktalı problemi 0,2 saniyenin altında çözmüş ve bu örnekte metasezgisellerden de hızlı çalışmıştır; ancak süre karşılaştırması uygulamaya bağlıdır (Held-Karp NumPy ile vektörel olarak, GA ve BT ise Python döngüleriyle uygulanmıştır). Held-Karp ayrıca metasezgisellerin değerlendirilmesi için kanıtlanmış bir referans sağlamaktadır. Bu örnekte GA ve BT de her koşuda optimumu bulmuştur, fakat bunun bilinmesi kesin çözüm sayesinde mümkündür: metasezgiseller buldukları çözümün optimum olduğunu kanıtlayamaz. Üstelik mesafe optimumu tek değildir ve süre bakımından en iyi rota mesafe optimumundan yalnızca ${tr(data.time_extra_km)} km uzundur (Çizelge 5); birbirine bu kadar yakın çözümleri kesin çözüm olmadan ayırt etmek güçtür. Eşit uzunluktaki iki optimumun ise noktaların yol ağına bağlanmasından doğduğu unutulmamalıdır (Bölüm 3.1).`));
add(P(`İki metasezgiselin her koşuda optimuma ulaşması, 15 ara noktalı bu örneğin yöntemleri ayırt edecek kadar zor olmadığını göstermektedir. Karşılaştırma yöntemleri GA'nın başarısını yorumlamaya da yardımcı olmaktadır. Aynı nesil sayısında 2-opt'suz GA optimumu hiç bulamamakta, ancak eşit değerlendirme bütçesiyle ve yeterli mutasyonla her koşuda bulmaktadır (Çizelge 4). Dolayısıyla bu örnekte 2-opt GA'nın başarısının tek kaynağı değildir: çaprazlama ve mutasyon da yeterli bütçeyle optimuma ulaşabilmekte, 2-opt ise bunun için gereken nesil sayısını büyük ölçüde azaltmaktadır. 2-opt'suz GA'nın mutasyon olasılığına duyarlı olması, metasezgisellerin parametreleri ayarlanmadan ve eşit bütçe gözetilmeden yapılan karşılaştırmalarının yanıltıcı olabileceğini de göstermektedir (Hooker, 1995). Rastgele başlangıçlara yalnızca 2-opt uygulayan basit bir yöntem ise optimumu GA'nın bütçesinin küçük bir bölümüyle her koşuda bulmaktadır; bu ölçekte en verimli yöntem budur. Özkan vd. (2008) de GA'yı yerel aramayla birleştiren yöntemlerinin TSPLIB örneklerinde az sayıda nesilde iyi sonuçlar ürettiğini bildirmiştir. BT ise yerel arama kullanmadan optimuma ulaşmakta, ancak bunun için soğuma sürecinin yaklaşık ilk dörtte birine gereksinim duymakta, kalan adımlarda iyileşme sağlamamaktadır. Metasezgisellerin ve operatörlerinin katkısının ortaya konması için daha fazla nokta içeren örnekler gereklidir.`));
add(P(`Uzaklık modelinin seçimi sonucu doğrudan etkilemektedir: tüm ${PS.pairs} başlangıç–bitiş çiftinde kuş uçuşu uzaklıkla bulunan rota karayolu optimumundan farklıdır ve karayolunda ortalama %${tr(PS.gap_pct.mean, 1)} daha uzundur. Bu bulgu başlangıç ve bitiş seçimine karşı sağlamdır; başka bölgelere genellenmesi için farklı yol ağlarında sınanması gerekir. Kuş uçuşu uzaklık karayolu uzaklığının alt sınırı olduğundan rota uzunluğunu eksik tahmin etmesi beklenen bir sonuçtur; pratik açıdan önemli olan, yanlış uzaklık modelinin ziyaret sırasını değiştirmesinden doğan kayıptır. Dağlık iç kesimler ile kıyı arasında yolların dolambaçlı olması (dolambaç oranı ortalama ${tr(RT.mean)}) ve tek yönlü bağlantılar bu farkı büyütmektedir. Asimetrik matris, Alahan Manastırı örneğinde görüldüğü gibi gidiş ve dönüşün farklı olduğu durumları da modele yansıtmaktadır; ancak bu tek dönüş kısıtı optimum rotanın uzunluğunu ${tr(-K1S.diff_km)} km değiştirdiğinden yol ağı verisinin doğruluğu sonuçlar için belirleyicidir. Mesafe ve süre amaçları ise bu örnekte farklı ziyaret sıraları üretse de birbirine çok yakın rotalar vermektedir (${tr(data.time_saving_min, 1)} min ve ${tr(data.time_extra_km)} km fark). OSRM'nin mesafe matrisi en hızlı yolların uzunluklarından oluştuğundan iki amaç büyük ölçüde aynı etap yollarını kullanmaktadır; OSRM sürelerinin trafiksiz ortalama değerler olduğu da düşünüldüğünde bu fark pratikte önemsizdir.`));
add(P(`Çalışmanın bazı sınırlılıkları vardır. Optimum rotanın sürüş süresi yaklaşık 12 saattir; alanlarda geçirilecek süreler eklendiğinde gezi tek günde tamamlanamaz. Alanların ziyaret süreleri, açılış saatleri, ziyaretçi tercihleri ve günlük süre sınırı modele katılmamıştır. Bu kısıtlar, problemin zaman pencereli ve çok günlü oryantiring problemi olarak ele alınmasını gerektirmektedir (Vansteenwegen vd., 2011; Gavalas vd., 2014). Ayrıca sürüş süreleri trafik ve mevsimsel koşulları yansıtmayan ortalama değerlerdir ve OpenStreetMap verisindeki eksiklikler sonucu etkileyebilir (Bölüm 2.2). Geniş alanların temsil noktası da sonucu etkileyebilir: Göksu Deltası'nın noktası Paradeniz kıyısındaki gözlem kulesine taşındığında rota ${tr(K17.dogu_kule.mesafe_opt.km - K17B.mesafe_km)} km, deltanın batısındaki gözlem kulesine taşındığında ise ${tr(K17.bati_kule.mesafe_opt.km - K17B.mesafe_km)} km (%${tr((K17.bati_kule.mesafe_opt.km - K17B.mesafe_km) / K17B.mesafe_km * 100, 1)}) uzamakta ve ${tr(K17.bati_kule.mesafe_opt.min - K17B.mesafe_min, 1)} min daha uzun sürmektedir; her iki durumda da mesafe ve süre optimumlarının ziyaret sırası değişmemektedir. Deltaya giden etapların ortalama hızının her üç noktada da ${Math.floor(K17HIZ[0])}–${Math.ceil(K17HIZ[1])} km/h arasında kalması, düşük hızın noktanın seçiminden değil deltanın iç yollarından kaynaklandığını göstermektedir. Son olarak algoritma karşılaştırması tek ve küçük bir örneğe dayanmaktadır; metasezgisellerin farkları daha büyük örneklerde incelenmelidir.`));

// 5. SONUÇ
add(H1("5. SONUÇ (CONCLUSION)"));
add(P(`Bu çalışmada Mersin'deki 17 kültürel ve doğal miras alanı için en kısa gezi rotası, gerçek karayolu ağından elde edilen asimetrik mesafe ve süre matrisleriyle Held-Karp algoritması kullanılarak kesin olarak belirlenmiş; genetik algoritma ve benzetilmiş tavlama bu optimuma göre değerlendirilmiştir. Alahan Manastırı'ndan başlayıp Tarsus'ta biten optimum rota ${tr(OPT)} km uzunluğundadır (sürüş süresi ${tr(optTime, 1)} min, yaklaşık ${tr(optTime / 60, 1)} h); en yakın komşu sezgiseliyle planlanan rota bundan %${tr(NN.over_opt_pct, 1)} daha uzundur. Kuş uçuşu uzaklıkla planlanan rota karayolunda %${airPct} daha uzun olmuş; tüm ${PS.pairs} başlangıç–bitiş çiftinde de kuş uçuşu optimumu karayolu optimumundan farklı ve karayolunda ortalama %${tr(PS.gap_pct.mean, 1)} daha uzun çıkmıştır. Held-Karp optimumu 0,2 saniyenin altında bulmuş; GA ve BT de 30 koşunun tamamında optimuma ulaşmıştır. 2-opt yerel araması kapatılan GA aynı nesil sayısında optimumu hiç bulamamış, eşit değerlendirme bütçesi ve yeterli mutasyonla ise her koşuda bulmuştur; rastgele başlangıçlara yalnızca 2-opt uygulayan basit bir yöntem optimumu GA'nın bütçesinin küçük bir bölümüyle her koşuda bulmuştur.`));
add(P("Elde edilen sonuçlar uygulama için şu önerileri desteklemektedir: (i) rota planlamasında kuş uçuşu uzaklık yerine gerçek yol ağı uzaklıkları ve süreleri kullanılmalıdır; (ii) yaklaşık 25 noktaya kadar olan turist rotalarında optimum, Held-Karp ile kişisel bilgisayarda kesin olarak bulunabilir; daha büyük problemlerde tamsayılı programlama ve dal-kesme tabanlı kesin yöntemler ya da metasezgiseller kullanılabilir; (iii) metasezgiseller kesin optimumun yanı sıra eşit değerlendirme bütçesiyle ve yerel aramayı tek başına kullanan basit bir yöntemle de karşılaştırılmalıdır, çünkü bu örnekte en basit yöntem en verimli yöntem olmuştur. Geliştirilen yazılım, farklı başlangıç ve bitiş noktalarıyla rota üretebildiğinden yerel yönetimler ve turizm paydaşları için bir karar destek aracına temel oluşturabilir; aracın kullanıcılarla değerlendirilmesi gelecek çalışmalara bırakılmıştır. Gelecek çalışmalarda ayrıca ziyaret süreleri, açılış saatleri ve günlük süre sınırı modele eklenerek çok günlü kişiselleştirilmiş rotalar üretilmesi ve yaklaşımın daha fazla alan içeren bölgesel ölçekli problemlere genişletilmesi planlanmaktadır."));

// BEYANLAR (Politeknik Dergisi yazım kurallarındaki başlıklar)
add(H1("TEŞEKKÜR (ACKNOWLEDGEMENT)"));
add(P("<ph>Varsa destekleyen kurum, proje numarası ve teşekkürler</ph>"));
add(H1("ETİK STANDARTLARIN BEYANI (DECLARATION OF ETHICAL STANDARDS)"));
add(P("Bu makalenin yazar(lar)ı çalışmalarında kullandıkları materyal ve yöntemlerin etik kurul izni ve/veya yasal-özel bir izin gerektirmediğini beyan ederler."));
add(H1("YAZARLARIN KATKILARI (AUTHORS' CONTRIBUTIONS)"));
add(P("Ramazan POLAT: <ph>Katkısı (ör. kavramsallaştırma, yazılım, veri toplama, analiz, yazım)</ph>"));
add(P("<ph>Ad SOYAD</ph>: <ph>Katkısı (ör. kavramsallaştırma, yazılım, veri toplama, analiz, yazım)</ph>"));
add(H1("ÇIKAR ÇATIŞMASI (CONFLICT OF INTEREST)"));
add(P("Bu çalışmada herhangi bir çıkar çatışması yoktur."));
add(H1("VERİ VE KOD ERİŞİLEBİLİRLİĞİ (DATA AND CODE AVAILABILITY)"));
add(P("Konum verileri, karayolu matrisleri, yazılım ve deneyleri yeniden üretmeye yarayan komut dosyaları https://github.com/ramazanpolatsakarya/rota_optimizasyonu adresinde paylaşılmaktadır. Harita altlıkları © OpenStreetMap katkıcıları verisinden üretilmiştir.", { align: AlignmentType.LEFT }));
add(H1("ÜRETKEN YAPAY ZEKÂ KULLANIMI (USE OF GENERATIVE ARTIFICIAL INTELLIGENCE)"));
add(P("<hl>Yazılımın geliştirilmesinde (kod düzeltmeleri, Held-Karp uygulaması, deney ve karayolu matrisi komut dosyaları), şekillerin üretilmesinde ve makale metninin revizyonunda Anthropic'in Claude adlı üretken yapay zekâ aracından yararlanılmıştır. Üretilen kod, sayısal sonuçlar ve metin yazar(lar) tarafından denetlenmiştir; içeriğin tüm sorumluluğu yazar(lar)a aittir.</hl>"));

// KAYNAKLAR: numaralı, metindeki ilk geçiş sırasına göre (Politeknik Dergisi)
add(H1("KAYNAKLAR (REFERENCES)"));
const REFDB = Object.fromEntries(KAYNAKCA.load().map((r) => [r.id, r]));
const unused = Object.keys(REFDB).filter((id) => !ATIF.order.includes(id));
if (unused.length) throw new Error(`Metinde atıflanmayan kaynaklar: ${unused.join(", ")}`);
ATIF.order.forEach((id, i) => add(new Paragraph({ children: runs(`[${i + 1}] ${KAYNAKCA.renderPoliteknik(REFDB[id])}`, { size: SZ }),
  alignment: AlignmentType.LEFT, indent: { left: 454, hanging: 454 }, spacing: { after: 60, line: 252 } })));
// Atıf sırası kaynakca.py'nin denetimi ve atıf listesi için saklanır.
fs.mkdirSync(path.join(__dirname, "cikti"), { recursive: true });
fs.writeFileSync(path.join(__dirname, "cikti", "atif_sirasi.json"), JSON.stringify({ belge: OUT, sira: ATIF.order }, null, 1));

// ---------------------------------------------------------------- belge
const doc = new Document({
  creator: "Yazarlar", title: "Kültürel Miras Gezilerinde Gerçek Yol Ağıyla Rota Optimizasyonu",
  styles: {
    default: { document: { run: { font: FONT, size: 24 } } },
    paragraphStyles: [
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: 24, bold: true }, paragraph: { spacing: { before: 280, after: 140 }, keepNext: true, outlineLevel: 0 } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: 24, bold: true }, paragraph: { spacing: { before: 200, after: 100 }, keepNext: true, outlineLevel: 1 } },
      { id: "Heading3", name: "Heading 3", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: 24, bold: true, italics: true }, paragraph: { spacing: { before: 160, after: 80 }, keepNext: true, outlineLevel: 2 } },
    ],
  },
  sections: [{
    properties: { page: { size: { width: 11906, height: 16838 }, margin: { top: 1418, bottom: 1418, left: 1418, right: 1418 } } },
    footers: { default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.CENTER,
      children: [new TextRun({ children: [PageNumber.CURRENT], size: 18 })] })] }) },
    children: C,
  }],
});
Packer.toBuffer(doc).then(async (raw) => {
  const JSZip = require("jszip"); const zip = await JSZip.loadAsync(raw);
  let xml = await zip.file("word/document.xml").async("string");
  const upright = ["min", "exp", "ln", "kabul", "Sapma (%)"];
  for (const f of upright) xml = xml.split("<m:r><m:t>" + f + "</m:t></m:r>").join('<m:r><m:rPr><m:sty m:val="p"/></m:rPr><m:t>' + f + "</m:t></m:r>");
  zip.file("word/document.xml", xml);
  const b = await zip.generateAsync({ type: "nodebuffer", compression: "DEFLATE" });
  fs.writeFileSync(OUT, b); console.log("yazıldı:", OUT, b.length, "bayt; tablo", tabNo, "şekil", figNo, "denklem", eqNo); });
