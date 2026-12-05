# Makale: veri, şekiller ve belge

Bu klasör, makaledeki sayıları, şekilleri ve Word belgesini ("Ön Çalışma-2.docx") depodaki verilerden yeniden üretir.
Komutlar proje kökünden çalıştırılır.

## Adımlar

1. **Karayolu matrisi** (yalnızca konumlar değiştiyse; OSRM'e bağlanır):

   ```
   python src/karayolu_matrisi.py
   ```

   Çıktı `Kitap1_karayolu.xlsx`. OSRM verisi zamanla güncellendiği için matris bir kez üretilip saklanır.

2. **Koşu istatistikleri** (karayolu ve karşılaştırma için kuş uçuşu):

   ```
   python src/benchmark.py --veri Kitap1_karayolu.xlsx --cikti istatistik_karayolu.xlsx
   python src/benchmark.py --veri Kitap1.xlsx --cikti istatistik_kusucusu.xlsx
   ```

3. **Ek analizler** (birkaç dakika sürer; süre ölçümü için makinede başka yük olmamalı):

   ```
   python makale/ek_analizler.py
   ```

   Çıktı `makale/ek_analizler.json`. İçinde iki analiz var: 17 alanın tüm 272 başlangıç–bitiş çifti için kuş uçuşu ve karayolu optimumlarının karşılaştırması (Bölüm 3.3, Şekil 5) ve Held-Karp ölçeklenebilirliği (Tablo 6).

4. **Metindeki sayılar**: `python makale/veri.py` dosyası `makale/data.json`'ı üretir. Bu dosya `ek_analizler.json`'ın özetini de içerir. Ayrıca koşu özeti, yöntemlerin optimuma ulaşma sayıları ve optimumu buldukları adım, optimum güzergâh, rota karşılaştırmaları, K1 dönüş kısıtı duyarlılığı, asimetri ve dolambaç oranları bulunur. GA ve BT sonuçları birbirinden farklıysa Mann–Whitney testi de hesaplanır.

5. **Şekiller 1, 2, 4 ve 5**:

   ```
   python makale/sekiller.py --cikti "../Ön Çalışma-2 şekiller"
   ```

6. **Şekil 3**: Ekran görüntüsü uygulama ekransız çalıştırılarak alınır ve internet bağlantısı gerektirir.

   ```
   python makale/ekran_goruntusu.py --cikti "../Ön Çalışma-2 şekiller/Sekil_3_yazilim_arayuzu.png"
   ```

7. **Word belgesi**: İlk kullanımda bağımlılıkları kurmak için `cd makale && npm install` çalıştırılır.

   ```
   node makale/belge.js "../Ön Çalışma-2 şekiller" "../Ön Çalışma-2.docx"
   ```

Argüman verilmezse çıktılar `makale/cikti/` klasörüne yazılır. Bu klasör git'e eklenmez.

## Dosyalar

| Dosya | İçerik |
|---|---|
| `ek_analizler.py` | Tüm (s, t) çiftleri ve Held-Karp ölçeklenebilirliği; `ek_analizler.json`'ı üretir |
| `ek_analizler.json` | Bu iki analizin sonuçları (çift başına ayrıntı dahil) |
| `veri.py` | `data.json`'ı üretir |
| `data.json` | Makale metnindeki tüm sayılar |
| `sekiller.py` | Akış şemaları, çalışma alanı ve rota haritaları, tüm çiftlerin dağılımı |
| `optimum_rota.json` | Optimum rotanın OSRM yol geometrisi. Ziyaret sırası değişince yeniden alınır |
| `ekran_goruntusu.py` | Yazılım arayüzünün görüntüsü (Şekil 3) |
| `belge.js` | Word belgesi (docx). Metin bu dosyada, sayılar `data.json`'dan gelir |

## Gereksinimler

- **Python paketleri:** pandas, numpy, scipy, matplotlib, pillow, openpyxl. Şekil 3 için ayrıca PyQt6, PyQt6-WebEngine ve folium.
- **Node.js:** docx ve jszip, `package.json`'daki sürümlerle.
- **Yazı tipleri:** Şekillerde Arial, belgede Times New Roman.
- **Harita altlığı:** © OpenStreetMap katkıcıları. Karolar `makale/.onbellek/` klasöründe saklanır.

## Notlar

- Metinde sayıya dayanmayan anlatımlar `belge.js`'te elle yazılmıştır. Rota sırası değişirse bunların gözden geçirilmesi gerekir: Bölüm 3.1'deki rota anlatımı ve eşit uzunluktaki ikinci optimum ile Bölüm 3.3'teki ziyaret sırası karşılaştırması.
- Metnin bir bölümü belirli sonuçlara göre yazılmıştır. `belge.js` bu sonuçlar artık geçerli değilse hata vererek durur; o durumda metnin yeniden yazılması gerekir. Denetlenen sonuçlar:
  - GA ve BT her koşuda optimuma ulaşıyor.
  - Eşit uzunlukta iki optimum rota var.
  - Hiçbir (s, t) çiftinde kuş uçuşu ve karayolu optimumu aynı değil.
  - K1 duyarlılığında ziyaret sırası değişmiyor.
  - Alahan–Tarsus farkı dağılımın orta kesiminde.
- Sarı vurgulu `[...]` alanlar yazarların dolduracağı yer tutuculardır. Köşeli parantezsiz sarı vurgulu metin (`<hl>`), yazarların onaylaması gereken taslaktır.
