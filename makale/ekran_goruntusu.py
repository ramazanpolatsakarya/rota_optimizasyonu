"""Şekil 3: uygulamayı ekransız açar, Held-Karp'ı çalıştırır ve pencerenin görüntüsünü kaydeder.

Kullanım (proje kökünden):
    python makale/ekran_goruntusu.py --cikti "../Ön Çalışma-2 şekiller/Sekil_3_yazilim_arayuzu.png"

Haritadaki yol geometrisi OSRM'den, altlık OpenStreetMap'ten alındığı için internet bağlantısı gerekir.
"""
import argparse
import os
import sys
import time

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ.setdefault("QT_QPA_FONTDIR", "C:/Windows/Fonts")
os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = "--no-sandbox --disable-gpu"
# Görüntü iki kat piksel yoğunluğuyla alınır (2560×1440): 16 cm genişlikte yaklaşık 400 dpi
os.environ["QT_SCALE_FACTOR"] = "2"

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(HERE)
SRC = os.path.join(PROJECT, "src")


def main():
    ap = argparse.ArgumentParser(description="Yazılım arayüzünün ekran görüntüsünü (Şekil 3) üretir.")
    ap.add_argument("--veri", default=os.path.join(PROJECT, "Kitap1_karayolu.xlsx"))
    ap.add_argument("--cikti", default=os.path.join(HERE, "cikti", "sekiller", "Sekil_3_yazilim_arayuzu.png"))
    ap.add_argument("--bekle", type=float, default=12, help="Harita karoları için beklenecek süre (sn)")
    args = ap.parse_args()
    out = os.path.abspath(args.cikti)
    xlsx = os.path.abspath(args.veri)
    os.makedirs(os.path.dirname(out), exist_ok=True)

    sys.path.insert(0, SRC)
    os.chdir(SRC)
    sys.stdout.reconfigure(encoding="utf-8")
    # main.py'yi uygulama döngüsü başlamadan önceki kısmıyla yükle
    code = open(os.path.join(SRC, "main.py"), encoding="utf-8").read()
    ns = {"__name__": "ekran_goruntusu"}
    exec(compile(code[:code.rindex("app = QApplication(sys.argv)")], "main.py", "exec"), ns)

    from PyQt6.QtGui import QFont
    from PyQt6.QtWidgets import QApplication
    app = QApplication(sys.argv)
    app.setFont(QFont("Segoe UI", 10))
    ns["show_alert"] = lambda t: print("Uyarı:", t)
    w = ns["MainWindow"]()
    # Pencere dar tutulur: basılı şekilde arayüz yazıları okunabilir büyüklükte kalsın
    w.resize(1280, 720)
    w.show()
    w.fileName = xlsx
    w.tsp = ns["BaseTSP"](data_path=xlsx)
    w.import_data_thread()
    w.draw_locations()

    def wait(cond, limit):
        t0 = time.time()
        while not cond() and time.time() - t0 < limit:
            app.processEvents()
            time.sleep(0.05)

    w.tabWidget_3.setCurrentIndex(2)  # Held-Karp sekmesi
    w.btn_start_hk.click()
    wait(lambda: w.lbl_distance_value.text() != "" and w.btn_start_hk.isEnabled(), 60)
    wait(lambda: False, args.bekle)
    print("Held-Karp:", w.lbl_distance_value.text(), "| Karayolu:", w.lbl_road_value.text())
    w.grab().save(out)
    print("Şekil:", out)
    sys.stdout.flush()
    os._exit(0)


if __name__ == "__main__":
    main()
