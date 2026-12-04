"""Konum dosyasından OSRM ile karayolu mesafe (km) ve süre (dk) matrisi üretir.

Kullanım (proje kökünden):
    python src/karayolu_matrisi.py
    python src/karayolu_matrisi.py --veri Kitap1.xlsx --cikti Kitap1_karayolu.xlsx

Çıktı Excel'i doğrudan uygulamada ve benchmark.py'de veri dosyası olarak kullanılır:
    Konumlar   Girdi dosyasındaki konumlar (ilk sayfa olmalı)
    Mesafe_km  i. satırdan j. sütuna karayolu mesafesi (asimetrik olabilir)
    Sure_dk    i. satırdan j. sütuna sürüş süresi
    Baglanti   Her konumun bağlandığı yol noktası ve uzaklığı (m)
    Bilgi      Kaynak, sunucu, profil ve tarih

OSRM verisi (OpenStreetMap) zamanla güncellendiği için matris bir kez üretilip saklanmalı;
sonuçlar bu dosyadan yeniden üretilir. Herkese açık demo sunucusu yalnızca hafif kullanım içindir.
"""

import argparse
import os
import sys
from datetime import datetime, timezone

import pandas as pd

from base import osrm

PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def parse_args():
    p = argparse.ArgumentParser(description="OSRM ile karayolu mesafe ve süre matrisi üretir.")
    p.add_argument("--veri", default=os.path.join(PROJECT_DIR, "Kitap1.xlsx"),
                   help="Konum dosyası (.xlsx; Name, Latitude, Longitude sütunları)")
    p.add_argument("--cikti", default=os.path.join(PROJECT_DIR, "Kitap1_karayolu.xlsx"), help="Çıktı Excel yolu")
    p.add_argument("--sunucu", default=osrm.DEFAULT_SERVER, help="OSRM sunucusu")
    p.add_argument("--profil", default=osrm.DEFAULT_PROFILE, help="OSRM profili")
    return p.parse_args()


def main():
    args = parse_args()
    locations = pd.read_excel(args.veri)
    names = locations["Name"].astype(str).tolist()
    points = list(zip(locations["Longitude"], locations["Latitude"]))

    try:
        distances, durations, snaps = osrm.table(points, server=args.sunucu, profile=args.profil)
    except (osrm.OSRMError, OSError) as ex:
        sys.exit(f"OSRM hatası: {ex}")

    distance_km = pd.DataFrame(distances, index=names, columns=names).round(3)
    duration_min = pd.DataFrame(durations, index=names, columns=names).round(2)
    distance_km.index.name = duration_min.index.name = "Nereden \\ Nereye"

    snaps = pd.DataFrame({
        "Kod": names,
        "Bağlanma uzaklığı (m)": [round(w["distance_m"], 1) for w in snaps],
        "Yol adı": [w["name"] for w in snaps],
        "Yol noktası boylam": [w["location"][0] for w in snaps],
        "Yol noktası enlem": [w["location"][1] for w in snaps],
    })
    info = pd.DataFrame([
        ("Kaynak", "OSRM (Open Source Routing Machine), OpenStreetMap verisi"),
        ("Sunucu", args.sunucu),
        ("Profil", args.profil),
        ("Tarih (UTC)", datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")),
        ("Girdi", os.path.abspath(args.veri)),
        ("Not", "Matris asimetrik olabilir: tek yönlü yollar ve dönüş kısıtları gidiş ve dönüşü farklılaştırır."),
    ], columns=["Alan", "Değer"])

    with pd.ExcelWriter(args.cikti, engine="openpyxl") as writer:
        locations.to_excel(writer, sheet_name="Konumlar", index=False)
        distance_km.to_excel(writer, sheet_name="Mesafe_km")
        duration_min.to_excel(writer, sheet_name="Sure_dk")
        snaps.to_excel(writer, sheet_name="Baglanti", index=False)
        info.to_excel(writer, sheet_name="Bilgi", index=False)

    asym = (distance_km - distance_km.T).abs().to_numpy()
    print(f"{len(names)} konum, en uzak bağlanma {snaps['Bağlanma uzaklığı (m)'].max():.0f} m, "
          f"en büyük gidiş-dönüş farkı {asym.max():.2f} km")
    print(f"Çıktı: {args.cikti}")


if __name__ == "__main__":
    main()
