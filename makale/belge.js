// Makale (Ön Çalışma-2.docx) üretici. Metindeki sayılar data.json'dan (makale/veri.py) gelir.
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
const tr = (v, nd = 2) => Number(v).toFixed(nd).replace(".", ",");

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
  children: runs(text, o.run || {}), alignment: o.align || AlignmentType.JUSTIFIED,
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
  const keep = rows.length <= 8; // kısa tablolar sayfa arasında bölünmesin
  const cell = (text, i, header, lastRow) => new TableCell({
    width: { size: widths[i], type: WidthType.DXA },
    verticalAlign: VerticalAlign.CENTER,
    margins: { top: 30, bottom: 30, left: 70, right: 70 },
    borders: { top: none, left: none, right: none, bottom: header ? thin : (lastRow ? thick : none) },
    children: [new Paragraph({
      children: runs(String(text), { size: 18, bold: header }),
      alignment: header ? (aligns[i] === "l" ? AlignmentType.LEFT : AlignmentType.CENTER)
        : ({ l: AlignmentType.LEFT, c: AlignmentType.CENTER, r: AlignmentType.RIGHT }[aligns[i]]),
      spacing: { after: 0, line: 240 },
      keepNext: keep && !lastRow,
    })],
  });
  const body = rows.map((r, k) => new TableRow({ cantSplit: true, children: r.map((t, i) => cell(t, i, false, k === rows.length - 1)) }));
  const out = [
    new Paragraph({ children: runs(`<b>Tablo ${tabNo}.</b> ${caption}`, { size: 20 }), keepNext: true,
      spacing: { before: 120, after: 60 } }),
    new Table({
      width: { size: TEXT_W, type: WidthType.DXA }, columnWidths: widths,
      borders: { top: thick, bottom: none, left: none, right: none, insideHorizontal: none, insideVertical: none },
      rows: [new TableRow({ tableHeader: true, cantSplit: true, children: headers.map((t, i) => cell(t, i, true, false)) }), ...body],
    }),
  ];
  out.push(new Paragraph({ children: note ? runs(note, { size: 17 }) : [], spacing: { before: 40, after: 160 } }));
  return out;
}

function FIGURE(file, caption, widthPx) {
  figNo += 1;
  const buf = fs.readFileSync(path.join(FIG, file));
  const w = buf.readUInt32BE(16), h = buf.readUInt32BE(20); // PNG IHDR
  return [
    new Paragraph({ alignment: AlignmentType.CENTER, keepNext: true, spacing: { before: 120, after: 60 },
      children: [new ImageRun({ type: "png", data: buf, transformation: { width: widthPx, height: Math.round(widthPx * h / w) } })] }),
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 180 }, children: runs(`<b>Şekil ${figNo}.</b> ${caption}`, { size: 20 }) }),
  ];
}

// ---------------------------------------------------------------- veriler
const S = Object.fromEntries(data.summary.map((r) => [r["Yöntem"], r]));
const GA = S["Genetik Algoritma"], SA = S["Benzetilmiş Tavlama"], HK = S["Held-Karp (kesin)"];
const OPT = HK["En iyi (km)"];
const legs = data.hk_legs;
const optTime = legs[legs.length - 1]["Kümülatif süre (dk)"];
const [MA, MR, MT] = data.models; // kuş uçuşu, karayolu mesafe, karayolu süre optimumları
const sci = (p) => { const e = Math.floor(Math.log10(p)); return `${tr(p / 10 ** e, 1)} × 10<sup>−${-e}</sup>`; };
const hm = (min) => `${Math.floor(min / 60)} sa ${Math.round(min % 60)} dk`;
const WORDS = ["sıfır", "bir", "iki", "üç", "dört", "beş", "altı", "yedi", "sekiz", "dokuz", "on"];
const legTo = (code) => legs.find((r) => r["Kod"] === code);
const LL = data.longest_leg, AS = data.asym, RT = data.ratio;
const airPct = tr(data.air_route_extra_pct, 1);
const SITES = [
  ["K1", "Alahan Manastırı", "Bizans dönemi manastır kompleksi"],
  ["K2", "Saint Paul Anıt Müzesi ve Kuyusu", "Dini yapı, hac yeri"],
  ["K3", "Mamure Kalesi", "Ortaçağ kalesi"],
  ["K4", "Aya Tekla (Meryemlik)", "Erken Hristiyanlık hac merkezi"],
  ["K5", "Ashab-ı Kehf Mağarası", "Dini ziyaret yeri"],
  ["K6", "Kanlıdivane (Kanytelleis)", "Antik kent"],
  ["K7", "Cennet ve Cehennem Obrukları", "Karstik obruk (doğal miras)"],
  ["K8", "Korykos – Kızkalesi Örenyeri", "Antik kent ve kaleler"],
  ["K9", "Adamkayalar", "Roma dönemi kaya kabartmaları"],
  ["K10", "Elaiussa Sebaste (Ayaş)", "Antik kent"],
  ["K11", "Kelenderis (Aydıncık)", "Antik kent"],
  ["K12", "Uzuncaburç (Diokaisareia)", "Antik kent"],
  ["K13", "Anemurium (Anamuryum)", "Antik kent"],
  ["K14", "Narlıkuyu", "Kıyı yerleşimi, mozaik müzesi"],
  ["K15", "Soloi Pompeiopolis", "Antik kent"],
  ["K16", "Gülek – Karboğazı", "Tarihi geçit ve yayla alanı"],
  ["K17", "Göksu Deltası", "Sulak alan (doğal miras)"],
];
const loc = Object.fromEntries(data.locations.map((r) => [r.Name, r]));
const nameOf = Object.fromEntries(SITES.map((s) => [s[0], s[1]]));

// ---------------------------------------------------------------- içerik
const C = [];
const add = (...xs) => xs.flat().forEach((x) => C.push(x));

add(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 120 },
  children: [new TextRun({ text: "Kültürel Miras Gezilerinde Rota Optimizasyonu: Mersin Örneğinde Held-Karp, Genetik Algoritma ve Benzetilmiş Tavlamanın Karşılaştırılması", bold: true, size: 28 })] }));
add(P("<ph>Ad SOYAD</ph><sup>1*</sup>, <ph>Ad SOYAD</ph><sup>2</sup>", { align: AlignmentType.CENTER, after: 40 }));
add(P("<sup>1</sup> <ph>Kurum, Fakülte, Bölüm, Şehir, Türkiye</ph> (osman.villi@toros.edu.tr; ORCID: 0000-0002-8174-409X)", { align: AlignmentType.CENTER, after: 0, run: { size: 18 } }));
add(P("<sup>2</sup> <ph>Kurum, Fakülte, Bölüm, Şehir, Türkiye</ph> (myakar@mersin.edu.tr; ORCID: 0000-0002-2664-6251)", { align: AlignmentType.CENTER, after: 0, run: { size: 18 } }));
add(P("* Sorumlu yazar", { align: AlignmentType.CENTER, after: 240, run: { size: 18 } }));

add(P("<b>Öz</b>", { after: 60 }));
add(P(`Kültürel miras alanlarını kısıtlı bir sürede gezmek isteyen ziyaretçiler için en kısa ziyaret sırasının belirlenmesi, başlangıç ve bitiş noktası sabit bir gezgin satıcı problemidir (GSP). Bu çalışmada Mersin ilindeki 17 kültürel ve doğal miras alanını kapsayan en kısa gezi rotası, kesin bir yöntem olan Held-Karp dinamik programlama algoritması ile iki metasezgisel yöntem, genetik algoritma (GA) ve benzetilmiş tavlama (BT), kullanılarak belirlenmiştir. Alanlar arası uzaklıklar kuş uçuşu yerine OpenStreetMap verisi üzerinde çalışan OSRM yönlendirme motorundan alınan asimetrik karayolu mesafe ve süre matrisleriyle modellenmiştir. Yöntemler geliştirilen masaüstü yazılımda uygulanmış, metasezgisellerin her biri 30 bağımsız koşu ile değerlendirilmiştir. Alahan Manastırı'ndan başlayıp Tarsus Saint Paul Anıt Müzesi'nde biten optimum rota ${tr(OPT)} km uzunluğunda ve yaklaşık ${tr(optTime / 60, 1)} saat sürüş süresindedir; Held-Karp bu çözümü 0,2 saniyenin altında bulmuştur. BT 30 koşunun tamamında optimuma ulaşırken GA ${GA["Optimuma ulaşma"].split("/")[0]} koşuda optimumu bulmuş, ortalama sapması %${tr(GA["Ort. sapma (%)"])} olmuştur (Mann–Whitney U, p < 0,001). Kuş uçuşu mesafeye göre bulunan optimum rota karayolunda ${tr(MA.road)} km tutmakta ve karayolu optimumundan %${airPct} daha uzun kalmaktadır. Sonuçlar, birkaç on noktaya kadar kesin çözümün pratik olduğunu, gerçek yol ağı verisinin ziyaret sırasını değiştirdiğini ve metasezgisellerin kesin çözümle karşılaştırılarak değerlendirilmesi gerektiğini göstermektedir.`, { run: { size: 20 } }));
add(P("<b>Anahtar Kelimeler:</b> Gezgin satıcı problemi, Held-Karp, Genetik algoritma, Benzetilmiş tavlama, Kültürel miras turizmi, Rota optimizasyonu", { run: { size: 20 }, after: 240 }));

add(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 120 },
  children: [new TextRun({ text: "Route Optimization for Cultural Heritage Tours: Comparing Held-Karp, Genetic Algorithm and Simulated Annealing in Mersin, Türkiye", bold: true, size: 24 })] }));
add(P("<b>Abstract</b>", { after: 60 }));
add(P(`For visitors who want to see cultural heritage sites within limited time, finding the shortest visiting order is a travelling salesman problem (TSP) with fixed start and end points. This study determines the shortest tour of 17 cultural and natural heritage sites in Mersin Province, Türkiye, using an exact method, the Held-Karp dynamic programming algorithm, and two metaheuristics, a genetic algorithm (GA) and simulated annealing (SA). Instead of straight-line distances, travel costs are modelled with asymmetric road distance and duration matrices obtained from the OSRM routing engine on OpenStreetMap data. The methods were implemented in a desktop application, and each metaheuristic was evaluated over 30 independent runs. The optimal tour, from Alahan Monastery to the St. Paul Memorial Museum in Tarsus, is ${OPT.toFixed(2)} km long with about ${(optTime / 60).toFixed(1)} hours of driving; Held-Karp found it in under 0.2 seconds. SA reached the optimum in all 30 runs, whereas GA reached it in ${GA["Optimuma ulaşma"].split("/")[0]} runs with a mean gap of ${GA["Ort. sapma (%)"].toFixed(2)}% (Mann–Whitney U, p < 0.001). The tour that is optimal for straight-line distances measures ${MA.road.toFixed(2)} km on the road network, ${data.air_route_extra_pct.toFixed(1)}% longer than the road-optimal tour. The results show that exact solution is practical for up to a few dozen sites, that real road-network data change the visiting order, and that metaheuristics should be assessed against the exact optimum.`, { run: { size: 20 } }));
add(P("<b>Keywords:</b> Travelling salesman problem, Held-Karp, Genetic algorithm, Simulated annealing, Cultural heritage tourism, Route optimization", { run: { size: 20 }, after: 240 }));

// 1. GİRİŞ
add(H1("1. Giriş"));
add(P("Kültürel miras alanları, turizmin en önemli çekim unsurları arasındadır. Ancak ziyaretçilerin zamanı çoğu zaman kısıtlıdır ve geniş bir alana dağılmış çok sayıda noktayı gezmek isteyenler için ziyaret sırası, yolda geçen süreyi ve maliyeti doğrudan belirler. Mersin, Toros Dağları ile Akdeniz kıyısı arasında uzanan antik kentleri, kaleleri, erken Hristiyanlık dönemine ait hac yerleri ve doğal alanlarıyla bu açıdan zengin bir bölgedir. İlde UNESCO Dünya Mirası Geçici Listesi'nde Alahan Manastırı (2000), Saint Paul Kilisesi, Saint Paul Kuyusu ve çevresindeki tarihi doku (2000), Mamure Kalesi (2012) ve Korykos Antik Kenti (2014) yer almaktadır (UNESCO World Heritage Centre, t.y.). Bölgenin kültürel rota potansiyeli, Adana ve Mersin'i kapsayan Çukurova Kültürel Rota Sistemi çalışmasında da vurgulanmıştır (ÇEKÜL Vakfı, 2014). Kültür rotalarına ilişkin çalışmalar çoğunlukla yerel katılım, kırsal kalkınma ve rota kurgusu gibi planlama boyutlarına odaklanmakta (Üstündağ ve Özer, 2021; Gül vd., 2019), ziyaret sırasının nicel olarak eniyilenmesine daha az yer vermektedir."));
add(P("Bir nokta kümesini her noktaya bir kez uğrayarak en kısa toplam yolla gezme problemi gezgin satıcı problemi (GSP) olarak bilinir ve NP-zor problemler sınıfındadır (Garey ve Johnson, 1979). Başlangıcına dönen kapalı bir turda olası tur sayısı (<i>n</i> − 1)! ile büyür (Kuzu vd., 2014); başlangıç ve bitiş noktası sabit açık bir yolda ise (<i>n</i> − 2)! farklı sıra vardır. Bu çalışmadaki 17 nokta için bu sayı 15! ≈ 1,31 × 10<sup>12</sup>'dir ve tüm sıraların tek tek denenmesi pratik değildir. GSP için kesin yöntemler, dinamik programlamaya dayalı Held-Karp algoritmasından (Bellman, 1962; Held ve Karp, 1962) dal-sınır ve kesme düzlemi yöntemlerine kadar uzanır (Applegate vd., 2006). Büyük problemlerde ise genetik algoritma (Holland, 1975; Goldberg, 1989; Larrañaga vd., 1999) ve benzetilmiş tavlama (Kirkpatrick vd., 1983) gibi metasezgisel yöntemler yaygın olarak kullanılır."));
add(P("Turist rotası tasarımı literatüründe problem, çoğunlukla ziyaret süresi, açılış saatleri ve noktaların çekicilik puanları gibi kısıtları içeren yönlendirme (orienteering) problemi türleri olarak ele alınmaktadır (Souffriau vd., 2008; Vansteenwegen vd., 2011; Gavalas vd., 2014). Türkiye'deki çalışmalarda Kuzu vd. (2014), sekiz metasezgisel yöntemi 18 TSPLIB problemi üzerinde karşılaştırmış ve popülasyon temelli yöntemlerin daha iyi sonuç verdiğini bildirmiştir. Pulat ve Deveci Kocakoç (2017), başlangıç popülasyonunun ve çaprazlama operatörünün GA performansına etkisini incelemiş; Karagül (2019), 2-opt ile iyileştirilen yeni bir başlangıç sezgiseli önermiştir. Gerçek uygulamalar arasında Taşyürek ve Erat (2022), Kayseri'de sayaç okuma güzergâhını karınca kolonisi ve genetik algoritma ile belirlemiş; Yılmaz Yalçıner (2021), Karadeniz Bölgesi'nde kapasite kısıtlı araç rotalama problemini benzetilmiş tavlama ile çözmüştür. Bu çalışmaların önemli bir kısmı test problemlerinde ya da Öklid uzaklıklarıyla yürütülmekte ve metasezgisel çözümler çoğu zaman kanıtlanmış bir optimumla karşılaştırılamamaktadır. Oysa dağlık ve kıyı boyunca uzanan bir bölgede kuş uçuşu uzaklık ile karayolu uzaklığı arasındaki fark büyüktür; açık kaynaklı OpenStreetMap verisi ve OSRM gibi yönlendirme motorları (Haklay ve Weber, 2008; Luxen ve Vetter, 2011) gerçek yol ağı uzaklıklarını elde etmeyi kolaylaştırmaktadır."));
add(P("Bu çalışmanın katkıları şunlardır: (i) Mersin'deki 17 kültürel ve doğal miras alanı için gerçek karayolu ağından elde edilen asimetrik mesafe ve süre matrisleri oluşturulmuştur; (ii) Held-Karp algoritmasıyla kesin optimum belirlenmiş ve GA ile BT bu optimuma göre, 30 bağımsız koşu ve istatistiksel test ile karşılaştırılmıştır; (iii) kuş uçuşu ve karayolu uzaklıklarıyla ve mesafe ile süre amaçlarıyla bulunan rotalar arasındaki farklar nicel olarak ortaya konmuştur; (iv) yöntemler, harita üzerinde sonuç gösteren açık kaynaklı bir masaüstü yazılımda bir araya getirilmiştir. Makalenin geri kalanında 2. bölümde veri ve yöntemler, 3. bölümde bulgular, 4. bölümde tartışma, 5. bölümde ise sonuçlar sunulmaktadır."));

// 2. MATERYAL VE YÖNTEM
add(H1("2. Materyal ve Yöntem"));
add(H2("2.1. Çalışma alanı ve veri"));
add(P("Çalışmada Mersin'de yerli ve yabancı ziyaretçilerin sıklıkla ziyaret ettiği, UNESCO Dünya Mirası Geçici Listesi'ndeki alanları da kapsayan 17 kültürel ve doğal miras alanı ele alınmıştır (Tablo 1, Şekil 1). Alanların koordinatları, giriş ya da merkez noktaları esas alınarak harita üzerinden belirlenmiş ve OpenStreetMap ile Wikidata kayıtlarıyla karşılaştırılarak doğrulanmıştır. Geniş bir alana yayılan Gülek – Karboğazı (K16) ve Göksu Deltası (K17), alan içindeki birer yol noktasıyla temsil edilmiştir. Gezinin Alahan Manastırı'nda (K1) başlayıp Tarsus'taki Saint Paul Anıt Müzesi ve Kuyusu'nda (K2) bitmesi öngörülmüştür; yazılımda başlangıç ve bitiş noktaları kullanıcı tarafından değiştirilebilmektedir."));
add(TABLE("Çalışmada ele alınan kültürel ve doğal miras alanları",
  ["Kod", "Alan", "Tür", "Boylam (°D)", "Enlem (°K)"],
  SITES.map(([k, n, t]) => [k, n, t, tr(loc[k].Longitude, 6), tr(loc[k].Latitude, 6)]),
  [700, 3150, 2960, 1130, 1130], ["l", "l", "l", "r", "r"]));
add(FIGURE("Sekil_1_calisma_alani.png", "Çalışma alanı ve miras alanlarının konumları (sağ altta Kızkalesi – Narlıkuyu çevresinin büyütülmüş görünümü)", 560));

add(H2("2.2. Karayolu mesafe ve süre matrisleri"));
add(P(`Alanlar arasındaki uzaklıklar, OpenStreetMap verisi üzerinde çalışan açık kaynaklı OSRM yönlendirme motorunun tablo servisinden (Luxen ve Vetter, 2011) otomobil profiliyle alınmıştır. Servis, her alanı en yakın yol noktasına bağlamış ve 17 × 17 boyutlu mesafe (km) ile sürüş süresi (dk) matrislerini üretmiştir. Alanların yol ağına bağlanma uzaklığı en fazla ${data.snap_max_m} m'dir. OSRM verisi zamanla güncellendiğinden matrisler Aralık 2026'da bir kez üretilip saklanmış ve tüm deneyler bu dosyadan yürütülmüştür.`));
add(P(`Tek yönlü yollar ve dönüş kısıtları nedeniyle matris asimetriktir: <i>d</i>(<i>i</i>, <i>j</i>) ile <i>d</i>(<i>j</i>, <i>i</i>) arasındaki fark ortalama ${tr(AS.mean)} km, en fazla ${tr(AS.max)} km'dir (${AS.max_pair.join("–")}). Asimetrinin büyük bölümü Alahan Manastırı'ndan kaynaklanmaktadır: Manastır yolu Karaman–Silifke karayoluna (D715) yalnızca kuzey yönünde bağlandığından, güneydeki alanlara gitmek için yaklaşık 12,3 km kuzeydeki kavşaktan geri dönmek gerekmekte ve K1'den çıkışlar varışlardan ortalama ${tr(AS.k1_out_minus_in)} km daha uzun olmaktadır. K1 dışarıda bırakıldığında ortalama fark ${tr(AS.mean_wo_k1)} km'ye düşmektedir. Bu kavşakta güney yönüne doğrudan dönüş olup olmadığı arazide <ph>yazarlar tarafından doğrulanmalı</ph>. Karşılaştırma amacıyla kuş uçuşu uzaklıklar da haversine bağıntısıyla (<i>R</i> = 6371,0088 km) hesaplanmıştır. Karayolu uzaklığının kuş uçuşu uzaklığa oranı alan çiftlerinde ortalama ${tr(RT.mean)} (medyan ${tr(RT.median)}; en düşük ${tr(RT.min)}, en yüksek ${tr(RT.max)}) bulunmuştur.`));

add(H2("2.3. Problem tanımı"));
add(P("Başlangıç noktası <i>s</i>, bitiş noktası <i>t</i> ve <i>m</i> = <i>n</i> − 2 ara noktadan oluşan <i>M</i> kümesi verildiğinde amaç, ara noktaların π = (π<sub>1</sub>, …, π<sub>m</sub>) sıralamasını, Denklem (1)'deki toplam uzaklığı en küçükleyecek biçimde belirlemektir. Burada <i>d</i>(<i>i</i>, <i>j</i>), <i>i</i> noktasından <i>j</i> noktasına karayolu uzaklığıdır ve asimetrik olabilir; amaç süre olarak seçildiğinde <i>d</i> yerine süre matrisi kullanılır.", { keepNext: true }));
add(EQ([mr("C(π)=d(s,"), sub("π", "1"), mr(")+"),
  new MathSum({ children: [mr("d("), sub("π", "i"), mr(","), sub("π", "i+1"), mr(")")], subScript: [mr("i=1")], superScript: [mr("m−1")] }),
  mr("+d("), sub("π", "m"), mr(",t)")]));
add(P("Bu problem, kapalı GSP'nin uç noktaları sabit açık yol türüdür. Çalışmadaki örnekte <i>m</i> = 15 olduğundan çözüm uzayı 15! ≈ 1,31 × 10<sup>12</sup> sıradan oluşmaktadır."));

add(H2("2.4. Held-Karp algoritması"));
add(P("Held-Karp algoritması (Bellman, 1962; Held ve Karp, 1962), GSP'yi alt kümeler üzerinde dinamik programlama ile kesin olarak çözer. <i>D</i>(<i>S</i>, <i>k</i>), <i>s</i> noktasından çıkıp <i>S</i> ⊆ <i>M</i> kümesindeki noktaların hepsine birer kez uğrayan ve <i>k</i> ∈ <i>S</i> noktasında biten en kısa yolun uzunluğu olmak üzere başlangıç değerleri Denklem (2), yineleme bağıntısı Denklem (3), optimum rota uzunluğu ise Denklem (4) ile hesaplanır.", { keepNext: true }));
add(EQ([mr("D({k},k)=d(s,k),  k∈M")]));
add(EQ([mr("D(S,k)="), sub("min", "j∈S∖{k}"), mr("[D(S∖{k},j)+d(j,k)]")]));
add(EQ([sup("C", "*"), mr("="), sub("min", "k∈M"), mr("[D(M,k)+d(k,t)]")]));
add(P("Algoritmanın zaman karmaşıklığı O(2<sup>m</sup> <i>m</i><sup>2</sup>), bellek gereksinimi O(2<sup>m</sup> <i>m</i>)'dir. Bu çalışmadaki örnekte 2<sup>15</sup> = 32.768 alt küme ve 491.520 durum incelenmektedir. Algoritma NumPy ile vektörel olarak uygulanmış, her durum için önceki noktanın tutulmasıyla optimum sıra geriye doğru elde edilmiştir. Yineleme yönlü uzaklıkları kullandığından asimetrik matrislerde de doğrudur. Bellek gereksinimi nedeniyle yazılımda en fazla 20 ara nokta kabul edilmektedir."));

add(H2("2.5. Genetik algoritma"));
add(P("Genetik algoritmada her birey, ara noktaların bir permütasyonu ile temsil edilir ve uygunluk değeri Denklem (1)'deki rota uzunluğudur. Başlangıç popülasyonu <i>P</i> rastgele rotadan oluşur. Her nesilde ebeveynler doğrusal sıralamaya dayalı seçimle belirlenir; uzunluğa göre sıralanan popülasyonda <i>r</i>. sıradaki (<i>r</i> = 1 en kısa) bireyin seçilme olasılığı Denklem (5) ile verilir.", { keepNext: true }));
add(EQ([mr("p(r)=2(P−r+1) / [P(P+1)]")]));
add(P("Çaprazlamada rastgele bir nokta çocuğun ilk genine yerleştirilir; ardından birinci ebeveynde bu noktayı izleyen noktalar çocuğun başından, ikinci ebeveynde bu noktadan önce gelen noktalar ise çocuğun sonundan, daha önce eklenmiş bir noktaya rastlanana kadar sırayla eklenir. Kalan noktalar rastgele sırayla boşluklara yerleştirilir. Her nesilde <i>C</i> çocuk üretilir. Mutasyon, her nesilde <i>p</i><sub>m</sub> olasılıkla rastgele seçilen bir rotada bir noktanın başka bir konuma taşınmasıdır (araya ekleme mutasyonu). Ebeveynler ve çocuklar birlikte sıralanır ve en kısa <i>P</i> rota bir sonraki nesle aktarılır (elitist yerleştirme). Üretilen her yeni rotaya bir tur 2-opt yerel araması (Croes, 1958) uygulandığından yöntem, hibrit (memetik) bir GA'dır. Asimetrik matriste bir rota parçası ters çevrildiğinde parçanın iç kenarlarının yönü de değiştiğinden 2-opt kazancı, ileri ve geri yön kenar toplamları önek dizilerinde tutularak her aday için O(1) zamanda tam olarak hesaplanmıştır. Algoritma <i>G</i> nesil sonunda durur. Akış şeması Şekil 2a'da, parametreler Tablo 2'de verilmiştir."));

add(H2("2.6. Benzetilmiş tavlama"));
add(P("Benzetilmiş tavlama (Kirkpatrick vd., 1983) rastgele bir başlangıç rotasıyla başlar. Her adımda rotanın rastgele seçilen bir parçası ters çevrilerek komşu çözüm üretilir (2-opt hamlesi). Rota uzunluğundaki değişim Δ<i>C</i> olmak üzere komşu çözüm, Metropolis ölçütüne (Metropolis vd., 1953) göre Denklem (6)'daki olasılıkla kabul edilir; böylece daha uzun rotalar da yüksek sıcaklıkta kabul edilerek yerel optimumlardan kaçınılır.", { keepNext: true }));
add(EQ([mr("p("), mr("kabul"), mr(")="), mr("min"), mr("{1, "), mr("exp"), mr("(−ΔC/T)}")]));
add(P("Her sıcaklıkta <i>L</i> komşu denendikten sonra sıcaklık Denklem (7)'deki geometrik soğutma ile düşürülür ve <i>T</i> ≤ <i>T</i><sub>min</sub> olduğunda algoritma durur. Bu durumda sıcaklık adımı sayısı Denklem (8) ile belirlenir. Uzaklıklar km cinsinden olduğundan sıcaklık da km biriminde yorumlanmalıdır. Arama boyunca bulunan en kısa rota saklanır ve sonuç olarak döndürülür. Akış şeması Şekil 2b'de verilmiştir.", { keepNext: true }));
add(EQ([sub("T", "k+1"), mr("=α·"), sub("T", "k")]));
add(EQ([mr("K=⌈"), mr("ln"), mr("("), sub("T", "min"), mr("/"), sub("T", "0"), mr(")/"), mr("ln"), mr(" α⌉=3675")]));
add(TABLE("Algoritma parametreleri",
  ["Yöntem", "Parametre", "Değer"],
  [["Genetik algoritma", "Popülasyon büyüklüğü (<i>P</i>)", "50"],
   ["", "Nesil başına çocuk sayısı (<i>C</i>)", "10"],
   ["", "Nesil sayısı (<i>G</i>)", "500"],
   ["", "Mutasyon olasılığı (<i>p</i><sub>m</sub>, nesil başına)", "0,01"],
   ["", "Yerel arama", "Her yeni rotaya bir tur 2-opt"],
   ["Benzetilmiş tavlama", "Başlangıç sıcaklığı (<i>T</i><sub>0</sub>)", "1000"],
   ["", "Bitiş sıcaklığı (<i>T</i><sub>min</sub>)", "10<sup>−5</sup>"],
   ["", "Soğuma katsayısı (α)", "0,995"],
   ["", "Sıcaklık başına deneme (<i>L</i>)", "100"],
   ["", "Sıcaklık adımı / toplam deneme", "3.675 / 367.500"],
   ["Held-Karp", "En fazla ara nokta", "20"]],
  [2500, 4170, 2400], ["l", "l", "l"]));
add(FIGURE("Sekil_2_akis_semalari.png", "(a) Genetik algoritma ve (b) benzetilmiş tavlama akış şemaları", 560));

add(H2("2.7. Yazılım ve deney düzeni"));
add(P("Yöntemler, Python ile geliştirilen ve PyQt6 arayüzü üzerinden çalışan bir masaüstü yazılımda uygulanmıştır (Şekil 3). Kullanıcı, konumları ve isteğe bağlı olarak mesafe ve süre matrislerini içeren Excel dosyasını yükler, başlangıç ve bitiş noktalarını ve yöntem parametrelerini girer; sonuç rota, harita üzerinde OSRM'den alınan yol geometrisiyle ve ziyaret sırasıyla gösterilir; her etabın ve rotanın tamamının karayolu mesafesi ile sürüş süresi de raporlanır ve rota Excel dosyasına aktarılabilir. Karayolu matrisleri ayrı bir komut dosyasıyla OSRM'den üretilmektedir."));
add(P(`Held-Karp bir kez, GA ve BT ise farklı rastgelelik tohumlarıyla (0–29) 30'ar kez bağımsız olarak çalıştırılmıştır. Her koşu için rota uzunluğu, optimumdan sapma (Denklem 9), en iyi çözümün bulunduğu son iyileşme adımı (GA'da nesil, BT'de sıcaklık adımı) ve çalışma süresi kaydedilmiştir. GA ve BT sonuç dağılımları, iki yönlü Mann–Whitney U testiyle karşılaştırılmıştır (Derrac vd., 2011). Hesaplama yükü açısından GA bir koşuda yaklaşık 5.055 rota üretmekte ve her birinde 78 aday 2-opt hamlesi değerlendirmekte (yaklaşık 3,9 × 10<sup>5</sup> değerlendirme), BT ise 367.500 komşu çözüm denemektedir; iki yöntemin arama bütçeleri aynı mertebededir. Deneyler Intel Core Ultra 9 285K işlemci ve 64 GB bellek bulunan bir bilgisayarda, Windows 11 işletim sistemi altında Python 3.14 ve NumPy 2.5 ile yürütülmüştür.`, { keepNext: true }));
add(EQ([mr("Sapma (%)"), mr("=100·(C−"), sup("C", "*"), mr(")/"), sup("C", "*")]));
add(FIGURE("Sekil_3_yazilim_arayuzu.png", "Geliştirilen yazılımın arayüzü (Held-Karp sonucu; rota OSRM'den alınan yol geometrisiyle çizilmiş, noktalar ziyaret sırasına göre numaralandırılmıştır)", 604));

// 3. BULGULAR
add(H1("3. Bulgular"));
add(H2("3.1. Optimum rota"));
add(P(`Held-Karp algoritmasıyla karayolu mesafesine göre bulunan optimum rota ${tr(OPT)} km uzunluğunda, toplam sürüş süresi ise ${tr(optTime, 1)} dk'dır (yaklaşık ${hm(optTime)}). Rota Alahan Manastırı'ndan güneye inerek önce batıdaki kıyı alanlarını (Kelenderis, Anemurium, Mamure Kalesi), ardından Aya Tekla ve Göksu Deltası'nı, Narlıkuyu ve Cennet-Cehennem'i ziyaret etmekte; iç kesimdeki Uzuncaburç ve Adamkayalar'a çıktıktan sonra Korykos, Elaiussa Sebaste ve Kanlıdivane ile kıyıya dönmekte; Soloi Pompeiopolis, Ashab-ı Kehf ve Gülek – Karboğazı üzerinden Tarsus'ta sona ermektedir (Tablo 3, Şekil 4). En uzun etap, D715 üzerindeki geri dönüşü de içeren Alahan Manastırı – Kelenderis etabıdır (${tr(LL.km)} km). Aya Tekla – Göksu Deltası etabı ise yalnızca ${tr(legTo("K17")["Ara mesafe (km)"])} km olmasına karşın düşük hızlı yollar nedeniyle ${tr(legTo("K17")["Ara süre (dk)"], 1)} dk sürmektedir. Mesafe bakımından optimum tek değildir: Alahan Manastırı'ndan Anamur'a inen yol Kelenderis'in bağlandığı noktadan geçtiğinden, Kelenderis'in Anamur dönüşünde ziyaret edildiği K1–K13–K3–K11–K4 başlangıcı da aynı uzunlukta bir rota vermektedir; iki rota arasındaki süre farkı 0,1 dk'nın altındadır.`));
add(TABLE("Karayolu mesafesine göre optimum rota (Held-Karp)",
  ["Sıra", "Kod", "Alan", "Ara mesafe (km)", "Kümülatif (km)", "Ara süre (dk)", "Kümülatif süre (dk)"],
  legs.map((r) => [String(r["Sıra"] + 1), r["Kod"], nameOf[r["Kod"]], tr(r["Ara mesafe (km)"]), tr(r["Kümülatif (km)"]), tr(r["Ara süre (dk)"], 1), tr(r["Kümülatif süre (dk)"], 1)]),
  [560, 620, 3010, 1220, 1220, 1120, 1320], ["c", "l", "l", "r", "r", "r", "r"]));
add(FIGURE("Sekil_4_optimum_rota.png", "Karayolu mesafesine göre optimum rota; numaralar ziyaret sırasını, çizgi OSRM ile elde edilen yol geometrisini göstermektedir (sağ altta Kızkalesi – Narlıkuyu çevresi)", 604));

add(H2("3.2. Algoritmaların karşılaştırılması"));
const row = (name, r, step) => [name, tr(r["En iyi (km)"]), tr(r["Ortalama (km)"]), tr(r["Std. sapma (km)"]), tr(r["En kötü (km)"]), r["Optimuma ulaşma"], tr(r["Ort. sapma (%)"]), step, tr(r["Ort. çalışma süresi (sn)"], 2)];
add(P(`Tablo 4 ve Şekil 5, 30 bağımsız koşunun sonuçlarını özetlemektedir. BT 30 koşunun tamamında Held-Karp optimumuna ulaşmıştır. GA ise ${GA["Optimuma ulaşma"]} koşuda optimumu bulmuş; ortalama rota uzunluğu ${tr(GA["Ortalama (km)"])} km, standart sapması ${tr(GA["Std. sapma (km)"])} km, medyanı ${tr(data.ga_median)} km ve en kötü sonucu ${tr(GA["En kötü (km)"])} km (%${tr(data.ga_worst_gap)} sapma) olmuştur. GA'nın optimum dışındaki koşuları birkaç farklı yerel optimumda toplanmıştır; örneğin ${WORDS[data.ga_mode_cnt]} koşu aynı uzunlukta (${tr(data.ga_mode_val)} km) bir çözümde kalmıştır. İki yöntemin sonuç dağılımları arasındaki fark istatistiksel olarak anlamlıdır (Mann–Whitney U = ${Math.round(data.mw_u)}, p = ${sci(data.mw_p)}).`));
add(TABLE("30 bağımsız koşunun özeti (karayolu mesafesi, km)",
  ["Yöntem", "En iyi", "Ortalama", "Std. sapma", "En kötü", "Optimum", "Ort. sapma (%)", "Ort. son iyileşme adımı", "Ort. süre (sn)"],
  [row("Genetik algoritma", GA, `${GA["Ort. son iyileşme adımı"]} / 500`),
   row("Benzetilmiş tavlama", SA, `${SA["Ort. son iyileşme adımı"]} / 3675`),
   ["Held-Karp (kesin)", tr(HK["En iyi (km)"]), "–", "–", "–", "kesin", "0,00", "–", tr(HK["Ort. çalışma süresi (sn)"], 2)]],
  [1730, 820, 900, 860, 820, 840, 1000, 1200, 900], ["l", "r", "r", "r", "r", "c", "r", "c", "r"],
  "Not: Son iyileşme adımı, GA'da en iyi rotanın bulunduğu nesli, BT'de sıcaklık adımını gösterir."));
add(P(`GA'nın en iyi çözümünü ortalama ${GA["Ort. son iyileşme adımı"]}. nesilde bulması ve kalan nesillerde iyileşme göstermemesi, popülasyonun erken yakınsadığına işaret etmektedir. BT ise en iyi çözüme ortalama ${SA["Ort. son iyileşme adımı"]}. sıcaklık adımında, yani soğuma sürecinin yaklaşık ilk dörtte birinde ulaşmıştır. Çalışma süreleri Held-Karp için ${tr(HK["Ort. çalışma süresi (sn)"], 2)} sn, GA için ${tr(GA["Ort. çalışma süresi (sn)"], 2)} sn ve BT için ${tr(SA["Ort. çalışma süresi (sn)"], 2)} sn'dir. Aynı deney kuş uçuşu uzaklıklarla tekrarlandığında da benzer bir tablo elde edilmiştir: optimum ${tr(data.air_exp.opt)} km (Held-Karp, ${tr(data.air_exp.hk_sec)} sn), BT 30/30 ve GA ${data.air_exp.ga_hits} koşuda optimuma ulaşmış, GA'nın ortalaması ${tr(data.air_exp.ga_mean)} km olmuştur.`));
add(FIGURE("Sekil_5_kosu_dagilimi.png", "GA ve BT'nin 30 bağımsız koşuda bulduğu rota uzunlukları (birbirine 1 km'den yakın sonuçlar aynı sütunda üst üste gösterilmiştir; içi boş noktalar optimumdan kısa farkla ayrılan çözümlerdir; kesikli çizgi Held-Karp optimumudur)", 340));

add(H2("3.3. Uzaklık modelinin ve amaç fonksiyonunun etkisi"));
add(P(`Tablo 5, farklı uzaklık modelleri ve amaçlarla elde edilen optimum rotaları karşılaştırmaktadır. Kuş uçuşu uzaklığa göre optimum olan rota karayolunda ${tr(MA.road)} km tutmakta ve karayolu optimumundan ${tr(data.air_route_extra_km)} km (%${airPct}) daha uzun, ${tr(data.air_route_extra_min, 1)} dk daha uzun sürmektedir. İki rota yalnızca uzunlukta değil, ziyaret sırasında da ayrışmaktadır: kuş uçuşu modeli batıda önce Mamure Kalesi'ne inerken karayolu modeli Kelenderis'ten başlamakta, iç kesimdeki Uzuncaburç'u da farklı bir noktada rotaya katmaktadır. Sürüş süresi en küçüklendiğinde ise ${tr(MT.time, 1)} dk süren ve mesafe optimumundan ${tr(data.time_saving_min, 1)} dk daha kısa, buna karşın ${tr(data.time_extra_km)} km daha uzun bir rota elde edilmektedir. Kuş uçuşu uzaklık, karayolu optimum rotasının uzunluğunu yaklaşık üçte bir oranında eksik tahmin etmektedir (${tr(MR.air)} km'ye karşı ${tr(MR.road)} km).`));
add(TABLE("Uzaklık modeli ve amaç fonksiyonuna göre optimum rotalar",
  ["Amaç", "Kuş uçuşu (km)", "Karayolu (km)", "Süre (dk)", "Ziyaret sırası"],
  data.models.map((m) => [m["Amaç"], tr(m.air), tr(m.road), tr(m.time, 1), m.order.join("–")]),
  [1500, 1000, 1000, 850, 4720], ["l", "r", "r", "r", "l"]));

add(H2("3.4. Held-Karp algoritmasının ölçeklenebilirliği"));
add(P("Held-Karp algoritmasının ara nokta sayısına göre çalışma süresi ve bellek gereksinimi rastgele asimetrik matrislerle ölçülmüştür (Tablo 6). Ara nokta sayısı 15'ten 20'ye çıktığında olası sıra sayısı yaklaşık 1,9 milyon kat artarken Held-Karp'ın süresi 0,19 sn'den 6,41 sn'ye, dinamik programlama tablosunun belleği ise yaklaşık 4 MB'tan 180 MB'a yükselmektedir. Bellek gereksinimi her ek noktada iki katından fazla arttığından yaklaşık 25 noktanın ötesinde yöntem kişisel bilgisayarlarda pratik olmaktan çıkmaktadır."));
add(TABLE("Held-Karp algoritmasının çalışma süresi ve bellek gereksinimi",
  ["Ara nokta (<i>m</i>)", "Toplam nokta (<i>n</i>)", "Olası sıra sayısı (<i>m</i>!)", "Süre (sn)", "Bellek (MB)"],
  [["10", "12", "3,63 × 10<sup>6</sup>", "0,01", "0,1"], ["12", "14", "4,79 × 10<sup>8</sup>", "0,02", "0,4"],
   ["14", "16", "8,72 × 10<sup>10</sup>", "0,09", "2,0"], ["15", "17", "1,31 × 10<sup>12</sup>", "0,19", "4,2"],
   ["16", "18", "2,09 × 10<sup>13</sup>", "0,36", "9,0"], ["18", "20", "6,40 × 10<sup>15</sup>", "1,50", "40,5"],
   ["20", "22", "2,43 × 10<sup>18</sup>", "6,41", "180,0"]],
  [1700, 1700, 2270, 1700, 1700], ["c", "c", "c", "r", "r"]));

// 4. TARTIŞMA
add(H1("4. Tartışma"));
add(P(`Bulgular, bu ölçekteki bir kültürel miras gezisi için kesin çözümün hem mümkün hem de en hızlı seçenek olduğunu göstermektedir. Held-Karp algoritması 17 noktalı problemi 0,2 saniyenin altında çözmekte ve metasezgisellerin değerlendirilmesi için kanıtlanmış bir referans sağlamaktadır. Kesin optimum bilinmeden yapılan karşılaştırmalarda bir metasezgiselin bulduğu en iyi çözümün optimum olup olmadığı anlaşılamaz; nitekim GA'nın bazı koşularda takıldığı ${tr(data.ga_closest)} km'lik rota optimumdan yalnızca %${tr(data.ga_closest_gap)} uzundur ve kesin çözüm olmadan ayırt edilmesi güçtür.`));
add(P(`BT'nin her koşuda optimuma ulaşması, parça ters çevirme komşuluğunun GSP'nin yapısıyla uyumlu olmasına ve soğuma çizelgesinin aramayı geniş bir alandan başlatıp kademeli olarak daraltmasına bağlanabilir. GA'da ise popülasyonun küçük (50 birey), mutasyon olasılığının düşük (500 nesilde beklenen yaklaşık 5 mutasyon) olması ve elitist yerleştirme, her yeni rotaya uygulanan 2-opt ile birleşince çeşitliliği hızla azaltmaktadır. En iyi çözümün ortalama ${GA["Ort. son iyileşme adımı"]}. nesilde bulunması bu erken yakınsamayı doğrulamaktadır. Mutasyon oranının artırılması, popülasyon çeşitliliğini koruyan yerleştirme stratejileri ya da Or-opt gibi ek yerel arama operatörleri GA'nın başarısını artırabilir. İki yöntemin arama bütçesinin aynı mertebede olduğu göz önüne alındığında, bu örnekte BT'nin daha güvenilir olduğu söylenebilir.`));
add(P(`Uzaklık modelinin seçimi sonucu doğrudan etkilemektedir. Kuş uçuşu uzaklıkla bulunan rota gerçekte %${airPct} daha uzundur ve farklı bir ziyaret sırası önermektedir. Dağlık iç kesimler ile kıyı arasında yolların dolambaçlı olması (karayolu/kuş uçuşu oranı ortalama ${tr(RT.mean)}) ve tek yönlü bağlantılar bu farkı büyütmektedir. Asimetrik matrisin kullanılması, Alahan Manastırı örneğinde görüldüğü gibi gidiş ve dönüşün farklı olduğu durumları da modele yansıtmaktadır. Mesafe ve süre amaçlarının farklı rotalar üretmesi ise ziyaretçinin önceliğine göre amaç fonksiyonunun seçilmesi gerektiğini göstermektedir.`));
add(P(`Çalışmanın bazı sınırlılıkları vardır. Optimum rotanın sürüş süresi yaklaşık 12 saattir; alanlarda geçirilecek süreler eklendiğinde gezi tek günde tamamlanamaz. Alanların ziyaret süreleri, açılış saatleri, ziyaretçi tercihleri ve günlük süre sınırı modele katılmamıştır. Bu kısıtlar, problemin zaman pencereli ve çok günlü yönlendirme problemi olarak ele alınmasını gerektirmektedir (Vansteenwegen vd., 2011; Gavalas vd., 2014). Ayrıca sürüş süreleri trafik ve mevsimsel koşulları yansıtmayan ortalama değerlerdir ve OpenStreetMap verisindeki eksiklikler (ör. bir kavşaktaki dönüş kısıtı) sonucu etkileyebilir.`));

// 5. SONUÇ
add(H1("5. Sonuç"));
add(P(`Bu çalışmada Mersin'deki 17 kültürel ve doğal miras alanı için en kısa gezi rotası, gerçek karayolu ağından elde edilen asimetrik mesafe ve süre matrisleriyle belirlenmiş; Held-Karp, genetik algoritma ve benzetilmiş tavlama yöntemleri karşılaştırılmıştır. Alahan Manastırı'ndan başlayıp Tarsus'ta biten optimum rota ${tr(OPT)} km ve yaklaşık ${tr(optTime, 1)} dk sürüş süresindedir. Held-Karp bu rotayı 0,2 saniyenin altında kesin olarak bulmuş, BT 30 koşunun tamamında optimuma ulaşmış, GA ise ${GA["Optimuma ulaşma"]} koşuda optimumu bulmuştur. Kuş uçuşu uzaklıkla planlanan rota karayolunda %${airPct} daha uzun olmuştur.`));
add(P("Elde edilen sonuçlar uygulama için şu önerileri desteklemektedir: (i) 20 – 25 noktaya kadar olan turist rotalarında Held-Karp gibi kesin yöntemler kullanılmalı, metasezgiseller daha büyük problemlere ayrılmalıdır; (ii) metasezgisellerin başarımı tek bir koşuyla değil, çok sayıda bağımsız koşu ve mümkünse kesin optimumla karşılaştırılarak raporlanmalıdır; (iii) rota planlamasında kuş uçuşu uzaklık yerine gerçek yol ağı uzaklıkları ve süreleri kullanılmalıdır. Geliştirilen yazılım, yerel yönetimler ve turizm paydaşları için farklı başlangıç ve bitiş noktalarıyla rota üretebilecek bir karar destek aracı olarak kullanılabilir. Gelecek çalışmalarda ziyaret süreleri, açılış saatleri ve günlük süre sınırı modele eklenerek çok günlü kişiselleştirilmiş rotalar üretilmesi ve yaklaşımın daha fazla alan içeren bölgesel ölçekli problemlere genişletilmesi planlanmaktadır."));

// BEYANLAR
add(H1("Beyanlar"));
add(P("<b>Yazar katkıları:</b> <ph>Her yazarın katkısı belirtilmeli (ör. kavramsallaştırma, yazılım, veri toplama, analiz, yazım)</ph>"));
add(P("<b>Çıkar çatışması:</b> Yazarlar arasında herhangi bir çıkar çatışması bulunmamaktadır."));
add(P("<b>Etik beyanı:</b> Çalışma insan veya hayvan katılımcı içermemektedir; yapılan çalışmada araştırma ve yayın etiğine uyulmuştur."));
add(P("<b>Finansman ve teşekkür:</b> <ph>Varsa destekleyen kurum ve teşekkürler</ph>"));
add(P("<b>Veri ve kod erişilebilirliği:</b> Konum verileri, karayolu matrisleri, yazılım ve deneyleri yeniden üretmeye yarayan komut dosyaları https://github.com/ramazanpolatsakarya/rota_optimizasyonu adresinde paylaşılmaktadır. Harita altlıkları © OpenStreetMap katkıcıları verisinden üretilmiştir.", { align: AlignmentType.LEFT }));
add(P("<b>Üretken yapay zekâ kullanımı:</b> <hl>Yazılımın geliştirilmesinde (kod düzeltmeleri, Held-Karp uygulaması, deney ve karayolu matrisi komut dosyaları), şekillerin üretilmesinde ve makale metninin revizyonunda Anthropic'in Claude adlı üretken yapay zekâ aracından yararlanılmıştır. Üretilen kod, sayısal sonuçlar ve metin yazarlar tarafından denetlenmiştir; içeriğin tüm sorumluluğu yazarlara aittir.</hl>"));

// KAYNAKLAR
add(H1("Kaynaklar"));
const REFS = [
  "Applegate, D. L., Bixby, R. E., Chvátal, V., & Cook, W. J. (2006). <i>The traveling salesman problem: A computational study</i>. Princeton University Press.",
  "Bellman, R. (1962). Dynamic programming treatment of the travelling salesman problem. <i>Journal of the ACM, 9</i>(1), 61–63. https://doi.org/10.1145/321105.321111",
  "Croes, G. A. (1958). A method for solving traveling-salesman problems. <i>Operations Research, 6</i>(6), 791–812. https://doi.org/10.1287/opre.6.6.791",
  "ÇEKÜL Vakfı. (2014). <i>Çukurova kültürel rota sistemi: Mekansal planlama rehberi</i> (Kültür Öncelikli Bölgesel Yol Haritaları). Tarihi Kentler Birliği.",
  "Derrac, J., García, S., Molina, D., & Herrera, F. (2011). A practical tutorial on the use of nonparametric statistical tests as a methodology for comparing evolutionary and swarm intelligence algorithms. <i>Swarm and Evolutionary Computation, 1</i>(1), 3–18. https://doi.org/10.1016/j.swevo.2011.02.002",
  "Garey, M. R., & Johnson, D. S. (1979). <i>Computers and intractability: A guide to the theory of NP-completeness</i>. W. H. Freeman.",
  "Gavalas, D., Konstantopoulos, C., Mastakas, K., & Pantziou, G. (2014). A survey on algorithmic approaches for solving tourist trip design problems. <i>Journal of Heuristics, 20</i>(3), 291–328. https://doi.org/10.1007/s10732-014-9242-5",
  "Goldberg, D. E. (1989). <i>Genetic algorithms in search, optimization, and machine learning</i>. Addison-Wesley.",
  "Gül, A., Akın, T., & Pekgöz, M. (2019). Ekoturizm etkinlikleri rotası yaklaşımı; Isparta İslamköy örneği. B. C. Çetinsöz (Ed.), <i>VIII. Ulusal IV. Uluslararası Doğu Akdeniz Turizm Sempozyumu (Kırsal Turizm) bildiriler kitabı</i> içinde (ss. 854–866). Mersin Üniversitesi Yayınları.",
  "Haklay, M., & Weber, P. (2008). OpenStreetMap: User-generated street maps. <i>IEEE Pervasive Computing, 7</i>(4), 12–18. https://doi.org/10.1109/MPRV.2008.80",
  "Held, M., & Karp, R. M. (1962). A dynamic programming approach to sequencing problems. <i>Journal of the Society for Industrial and Applied Mathematics, 10</i>(1), 196–210. https://doi.org/10.1137/0110015",
  "Holland, J. H. (1975). <i>Adaptation in natural and artificial systems</i>. University of Michigan Press.",
  "Karagül, K. (2019). Gezgin satıcı problemi için yeni bir çözüm yaklaşımı: TPORT. <i>Dokuz Eylül Üniversitesi Mühendislik Fakültesi Fen ve Mühendislik Dergisi, 21</i>(63), 819–832. https://doi.org/10.21205/deufmd.2019216312",
  "Kirkpatrick, S., Gelatt, C. D., & Vecchi, M. P. (1983). Optimization by simulated annealing. <i>Science, 220</i>(4598), 671–680. https://doi.org/10.1126/science.220.4598.671",
  "Kuzu, S., Önay, O., Şen, U., Tunçer, M., Yıldırım, B. F., & Keskintürk, T. (2014). Gezgin satıcı problemlerinin metasezgiseller ile çözümü. <i>İstanbul Üniversitesi İşletme Fakültesi Dergisi, 43</i>(1), 1–27.",
  "Larrañaga, P., Kuijpers, C. M. H., Murga, R. H., Inza, I., & Dizdarevic, S. (1999). Genetic algorithms for the travelling salesman problem: A review of representations and operators. <i>Artificial Intelligence Review, 13</i>(2), 129–170. https://doi.org/10.1023/A:1006529012972",
  "Luxen, D., & Vetter, C. (2011). Real-time routing with OpenStreetMap data. <i>Proceedings of the 19th ACM SIGSPATIAL International Conference on Advances in Geographic Information Systems</i> (pp. 513–516). ACM. https://doi.org/10.1145/2093973.2094062",
  "Metropolis, N., Rosenbluth, A. W., Rosenbluth, M. N., Teller, A. H., & Teller, E. (1953). Equation of state calculations by fast computing machines. <i>The Journal of Chemical Physics, 21</i>(6), 1087–1092. https://doi.org/10.1063/1.1699114",
  "Pulat, M., & Deveci Kocakoç, İ. (2017). Gezgin satıcı probleminin genetik algoritmalarla çözümünde başlangıç popülasyonun belirlenmesi. <i>Journal of Emerging Economies and Policy, 2</i>(1), 95–123.",
  "Souffriau, W., Vansteenwegen, P., Vertommen, J., Vanden Berghe, G., & Van Oudheusden, D. (2008). A personalized tourist trip design algorithm for mobile tourist guides. <i>Applied Artificial Intelligence, 22</i>(10), 964–985. https://doi.org/10.1080/08839510802379626",
  "Taşyürek, M., & Erat, M. (2022). Karınca koloni ve genetik algoritma yöntemleri kullanarak en iyi sayaç okuma güzergâhının tespit edilmesi. <i>Dicle Üniversitesi Mühendislik Fakültesi Mühendislik Dergisi, 13</i>(3), 405–412. https://doi.org/10.24012/dumf.1072010",
  "UNESCO World Heritage Centre. (t.y.). <i>Türkiye</i>. Erişim tarihi: 4 Aralık 2026, https://whc.unesco.org/en/statesparties/tr",
  "Üstündağ, K., & Özer, E. (2021). Kültürel mirasa katkı sağlayan kültür rotalarında yerelin katılımı ve sosyo-ekonomik kalkınması üzerine bir yaklaşım. <i>Planlama, 31</i>(3), 428–447. https://doi.org/10.14744/planlama.2021.90277",
  "Vansteenwegen, P., Souffriau, W., & Van Oudheusden, D. (2011). The orienteering problem: A survey. <i>European Journal of Operational Research, 209</i>(1), 1–10. https://doi.org/10.1016/j.ejor.2010.03.045",
  "Yılmaz Yalçıner, A. (2021). Tavlama benzetimi temelli yaklaşım ile kapasite kısıtlı araç rotalama optimizasyonu: Karadeniz Bölgesi örneği. <i>Avrupa Bilim ve Teknoloji Dergisi</i>, (22), 239–248. https://doi.org/10.31590/ejosat.851540",
];
REFS.forEach((r) => add(new Paragraph({ children: runs(r, { size: 20 }), alignment: AlignmentType.LEFT,
  indent: { left: 397, hanging: 397 }, spacing: { after: 80, line: 252 } })));

// ---------------------------------------------------------------- belge
const doc = new Document({
  creator: "Yazarlar", title: "Kültürel Miras Gezilerinde Rota Optimizasyonu",
  styles: {
    default: { document: { run: { font: FONT, size: 22 } } },
    paragraphStyles: [
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: 24, bold: true }, paragraph: { spacing: { before: 280, after: 140 }, keepNext: true, outlineLevel: 0 } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: 22, bold: true }, paragraph: { spacing: { before: 200, after: 100 }, keepNext: true, outlineLevel: 1 } },
      { id: "Heading3", name: "Heading 3", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: 22, bold: true, italics: true }, paragraph: { spacing: { before: 160, after: 80 }, keepNext: true, outlineLevel: 2 } },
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
