# Makale: veri, şekiller ve belge

Bu klasör, makaledeki sayıları, şekilleri ve Word belgesini ("Ön Çalışma-2.docx") depodaki verilerden yeniden üretir.
Belge Politeknik Dergisi yazım kurallarına göre hazırlanır:
- ilk sayfada Özet Sayfası,
- 200 kelimeyi aşmayan Türkçe ve İngilizce öz, 5 anahtar kelime,
- İngilizcesi parantez içinde başlıklar ve çizelge/şekil başlıkları,
- numaralı atıflar [1],
- Times New Roman 12 punto: öz, altyazılar, kaynakça ve yazar bilgileri dahil. Çizelge içi 10 punto; derginin kuralında çizelge içi punto belirtilmemiştir ve 12 puntoyla belge 20 sayfa sınırını aşar. Özet Sayfası, derginin şablonundaki gibi 10 punto italiktir.
- şekil altyazısı şeklin altında, çizelge altyazısı çizelgenin üstünde; kaynakçada italik yok (derginin örneği ve yayımlanmış makaleleri gibi),
- derginin beyan başlıkları,
- en fazla 20 sayfa; `belge.js` sayfa sayısını denetlemez, Word'de bakılmalıdır.

Şekiller belgedeki basılı genişlikleriyle çizilir (tam genişlik 16 cm, Şekil 5 9 cm) ve yazıları Times New Roman'dır; böylece şekil içindeki yazılar basılı sayfada çoğunlukla 8–9 puntodur (en küçükleri harita işaretlerindeki 6,5 puntoluk sıra numaraları ve 7 puntoluk altlık notu). Çizelge ve şekiller ilk anıldıkları yerin yakınına, sayfa sonlarında büyük boşluk bırakmayacak sırayla yerleştirilmiştir; 12 satırdan uzun çizelgeler sayfa arasında bölünebilir ve başlık satırı yinelenir.
Komutlar proje kökünden çalıştırılır.

## Adımlar

1. **Karayolu matrisi** (yalnızca konumlar değiştiyse; OSRM'e bağlanır):

   ```
   python src/karayolu_matrisi.py
   ```

   Çıktı `Kitap1_karayolu.xlsx`. OSRM verisi zamanla güncellendiği için matris bir kez üretilip saklanır.

2. **Koşu istatistikleri** (karayolu ve karşılaştırma için kuş uçuşu). GA, BT ve Held-Karp'ın yanı sıra karşılaştırma yöntemleri de çalışır: 2-opt'suz GA (GA ile aynı 500 nesil), eşit bütçeli 2-opt'suz GA (2-opt'lu GA kadar aday çözüm değerlendirecek nesil sayısıyla; mutasyon olasılığı 0,01 ve 1) ve çok başlangıçlı 2-opt. Bütçe, değerlendirilen aday çözüm sayısıdır: oluşturulan her rota ve 2-opt'un denediği her hamle bir aday sayılır. Eşit bütçeli koşular her biri birkaç saniye sürdüğünden bir dosya yaklaşık 7 dakika sürer (`--esit-butce-atla` ile atlanabilir, ama makale bu sonuçları kullanır). Süre ölçümü için makinede başka yük olmamalıdır:

   ```
   python src/benchmark.py --veri Kitap1_karayolu.xlsx --cikti istatistik_karayolu.xlsx
   python src/benchmark.py --veri Kitap1.xlsx --cikti istatistik_kusucusu.xlsx
   ```

3. **Ek analizler** (birkaç dakika sürer; süre ölçümü için makinede başka yük olmamalı):

   ```
   python makale/ek_analizler.py
   ```

   Çıktı `makale/ek_analizler.json`. İçinde iki analiz var: 17 alanın tüm 272 başlangıç–bitiş çifti için kuş uçuşu ve karayolu optimumlarının karşılaştırması (Bölüm 3.3, Şekil 5) ve Held-Karp ölçeklenebilirliği (Çizelge 6).

   OSRM'e bağlanan iki analiz bir kez çalıştırılır ve sonuçları saklanır. Yeniden çalıştırılırsa sonuçlar demo sunucusunun o günkü verisine göre değişebilir:

   ```
   python makale/k17_duyarlilik.py
   python makale/osrm_guncellik.py
   ```

   - `k17_duyarlilik.json`: Göksu Deltası'nın (K17) temsil noktası deltadaki iki kuş gözlem kulesine taşındığında optimumun nasıl değiştiği (Bölüm 2.1 ve 4).
   - `osrm_guncellik.json`: Saklanan matrislerin OSRM'nin bugünkü verisiyle karşılaştırması (Bölüm 2.2). Yazılımın "Karayolu" satırı rotayı OSRM'den anlık sorguladığından Şekil 3'teki değer saklanan matrisle bulunan optimumdan bu fark kadar ayrılır (Bölüm 2.7).

4. **Metindeki sayılar**: `python makale/veri.py` dosyası `makale/data.json`'ı üretir. Bu dosya `ek_analizler.json`'ın özetini, `k17_duyarlilik.json` ve `osrm_guncellik.json`'ı da içerir. Ayrıca koşu özeti, yöntemlerin optimuma ulaşma sayıları ve optimumu buldukları adım, optimum güzergâh, rota karşılaştırmaları, K1 dönüş kısıtı duyarlılığı, asimetri ve dolambaç oranları bulunur. GA ve BT sonuçları birbirinden farklıysa Mann–Whitney testi de hesaplanır.

5. **Şekiller 1, 2, 4 ve 5**:

   ```
   python makale/sekiller.py --cikti "../Ön Çalışma-2 şekiller"
   ```

6. **Şekil 3**: Ekran görüntüsü uygulama ekransız çalıştırılarak, iki kat piksel yoğunluğuyla (2560×1440) alınır ve internet bağlantısı gerektirir.

   ```
   python makale/ekran_goruntusu.py --cikti "../Ön Çalışma-2 şekiller/Sekil_3_yazilim_arayuzu.png"
   ```

7. **Word belgesi**: İlk kullanımda bağımlılıkları kurmak için `cd makale && npm install` çalıştırılır.

   ```
   node makale/belge.js "../Ön Çalışma-2 şekiller" "../Ön Çalışma-2.docx"
   ```

8. **Kaynakça dosyaları ve atıf denetimi** (belge üretildikten sonra):

   ```
   python makale/kaynakca.py --belge "../Ön Çalışma-2.docx"
   ```

   Bu adım `kaynaklar.bib`, `kaynaklar.ris` ve `atif_listesi.md` dosyalarını üretir. Numaralı atıflar, `belge.js`'in yazdığı `makale/cikti/atif_sirasi.json` ile kaynaklara eşlenir. Bu dosya en son üretilen belgeye aittir; denetlenecek belge `belge.js` ile aynı çıktı yoluna yeniden üretilmiş olmalıdır. Metinde geçip kaynakçada olmayan ya da kaynakçada olup metinde geçmeyen kaynak varsa hata verir.

Argüman verilmezse çıktılar `makale/cikti/` klasörüne yazılır. Bu klasör git'e eklenmez.

## Dosyalar

| Dosya | İçerik |
|---|---|
| `ek_analizler.py` | Tüm (s, t) çiftleri ve Held-Karp ölçeklenebilirliği; `ek_analizler.json`'ı üretir |
| `ek_analizler.json` | Bu iki analizin sonuçları (çift başına ayrıntı dahil) |
| `k17_duyarlilik.py`, `.json` | Göksu Deltası (K17) temsil noktasının duyarlılığı (OSRM'e bağlanır) |
| `osrm_guncellik.py`, `.json` | Saklanan matrislerin bugünkü OSRM verisiyle karşılaştırması (OSRM'e bağlanır) |
| `veri.py` | `data.json`'ı üretir |
| `data.json` | Makale metnindeki tüm sayılar |
| `sekiller.py` | Akış şemaları, çalışma alanı ve rota haritaları, tüm çiftlerin dağılımı |
| `optimum_rota.json` | Optimum rotanın OSRM yol geometrisi. Ziyaret sırası değişince yeniden alınır |
| `ekran_goruntusu.py` | Yazılım arayüzünün görüntüsü (Şekil 3) |
| `belge.js` | Word belgesi (docx). Metin bu dosyada, sayılar `data.json`'dan gelir |
| `kaynaklar.json` | Tüm kaynaklar; kaynakçanın tek kaynağı. Yeni kaynak buraya eklenir |
| `kaynakca.js` | `kaynaklar.json`'u APA 7 (Türkçe) kaynakçaya çevirir; `belge.js` kullanır |
| `kaynakca.py` | Mendeley dosyalarını ve atıf listesini üretir, atıfları denetler |
| `kaynaklar.bib`, `kaynaklar.ris` | Mendeley'e aktarılacak kaynak dosyaları (üretilir) |
| `atif_listesi.md` | Metindeki her atıfın bölümü, paragrafı ve kaynak anahtarı (üretilir) |

## Mendeley ile çalışma

1. **Kütüphaneye aktarma:** Mendeley Reference Manager'da `+ Add new` > `Import library` seçilir ve `kaynaklar.bib` (ya da `kaynaklar.ris`) yüklenir. Kaynakların ayrı bir koleksiyonda toplanması önerilir. Aktarımdan sonra Mendeley'in yinelenen kayıtlar uyarısına bakılmalıdır.
2. **Kaynak eklemek ya da düzeltmek:** Mendeley'de değil `kaynaklar.json`'da yapılır. Ardından belge ve `kaynakca.py` yeniden çalıştırılır ve güncel dosya Mendeley'e tekrar aktarılır. Böylece belgedeki kaynakça ile Mendeley kütüphanesi aynı kalır.
3. **Word'de canlı atıflar:** Metin son hâlini aldıktan sonra Word'de Mendeley Cite ile eklenir. Politeknik Dergisi metinde geçiş sırasına göre numaralı atıf ([1]) istediğinden Mendeley Cite'ta numaralı bir stil seçilmelidir. Mendeley'in ürettiği kaynakça, derginin kaynak biçimiyle karşılaştırılmalıdır (`kaynakca.js`'teki `renderPoliteknik`). Bunun için `atif_listesi.md`'deki sıra izlenir: her düz metin atıf silinir ve aynı kaynak Mendeley Cite'tan eklenir. En sonda Mendeley Cite ile kaynakça eklenir ve `belge.js`'in ürettiği düz kaynakça silinir.
4. **Uyarı:** Mendeley atıfları eklendikten sonra belge `belge.js` ile yeniden üretilirse bu atıflar kaybolur. Bu yüzden metin ve sayılardaki değişiklikler bu adımdan önce bitirilmelidir.

## Gereksinimler

- **Python paketleri:** pandas, numpy, scipy, matplotlib, pillow, openpyxl. Şekil 3 için ayrıca PyQt6, PyQt6-WebEngine ve folium.
- **Node.js:** docx ve jszip, `package.json`'daki sürümlerle.
- **Yazı tipleri:** Belgede ve şekillerde Times New Roman (Şekil 3 yazılımın kendi arayüz yazı tipini gösterir).
- **Harita altlığı:** © OpenStreetMap katkıcıları. Karolar `makale/.onbellek/` klasöründe saklanır.

## Notlar

- Metinde sayıya dayanmayan anlatımlar `belge.js`'te elle yazılmıştır. Rota sırası değişirse bunların gözden geçirilmesi gerekir: Bölüm 3.1'deki rota anlatımı ve eşit uzunluktaki ikinci optimum ile Bölüm 3.3'teki ziyaret sırası karşılaştırması.
- Metnin bir bölümü belirli sonuçlara göre yazılmıştır. `belge.js` bu sonuçlar artık geçerli değilse hata vererek durur; o durumda metnin yeniden yazılması gerekir. Denetlenen sonuçlar:
  - GA ve BT her koşuda optimuma ulaşıyor.
  - Eşit uzunlukta iki optimum rota var.
  - Hiçbir (s, t) çiftinde kuş uçuşu ve karayolu optimumu aynı değil.
  - K1 duyarlılığında ziyaret sırası değişmiyor.
  - Alahan–Tarsus farkı dağılımın orta kesiminde.
  - 2-opt'suz GA aynı nesil sayısında hiçbir koşuda, eşit bütçe ve mutasyon olasılığı 1 ile her koşuda; çok başlangıçlı 2-opt her koşuda optimuma ulaşıyor (karayolu ve kuş uçuşu).
  - 2-opt'suz GA'nın bütçesi 2-opt'lu GA'nınkinin yaklaşık yüzde biri; çok başlangıçlı 2-opt'unki %10'undan az.
  - K17 temsil noktası iki gözlem kulesine taşındığında mesafe ve süre optimumlarının ziyaret sırası değişmiyor.
  - Bugünkü OSRM verisiyle mesafe optimumunun sırası ve süre optimumunun değeri aynı kalıyor; değişen etaplar yalnızca kısalmış.
- Sarı vurgulu `[...]` alanlar yazarların dolduracağı yer tutuculardır. Köşeli parantezsiz sarı vurgulu metin (`<hl>`), yazarların onaylaması gereken taslaktır.
