from base.data import Data
from base import osrm


import folium
import numpy as np
from PyQt6.QtCore import QObject, pyqtSignal as Signal

ROUTE_COLOR = "#257de0"


class BaseTSP(QObject):
    data = None
    route_size = -1
    road_route = None  # son çizilen rotanın OSRM bilgisi (km, dk, etaplar); alınamadıysa None

    def __init__(self,data_path):
        super().__init__()

        self.data = Data(data_path)
        self.route_size = len(self.data.dataset)

    def _label(self, i):
        """0 tabanlı konum için kısa kod ve (varsa) açık ad."""
        row = self.data.dataset.iloc[i]
        code = str(row["Name"])
        place = str(row["Yer"]).strip() if "Yer" in self.data.dataset and str(row["Yer"]).strip() else ""
        return code, place

    def _new_map(self):
        lat_mean = np.mean(self.data.dataset["Latitude"])
        lon_mean = np.mean(self.data.dataset["Longitude"])
        m = folium.Map(location=(lat_mean, lon_mean), tiles="OpenStreetMap")
        sw = self.data.dataset[["Latitude", "Longitude"]].min().values.tolist()
        ne = self.data.dataset[["Latitude", "Longitude"]].max().values.tolist()
        m.fit_bounds([sw, ne])
        return m

    def draw_locations(self):
        m = self._new_map()

        # Draw locations
        for i in range(len(self.data.dataset)):
            lat = self.data.dataset.at[i, "Latitude"]
            lon = self.data.dataset.at[i, "Longitude"]
            code, place = self._label(i)
            folium.CircleMarker(
                [lat, lon],
                radius=5,
                popup=f"<b>{code}</b> {place}<br />lat:{lat}<br />lon:{lon}",
                tooltip=f"{code} {place}",
                fill=True,
                fill_opacity=0.9,
                color="purple",
            ).add_to(m)

        return m

    def draw_route(self, sequence):
        """sequence: başlangıç ve bitiş dahil, ziyaret sırasına göre 1 tabanlı konum numaraları.

        Etaplar OSRM'den alınan karayolu geometrisiyle çizilir ve her etabın km/dk bilgisi
        gösterilir. OSRM'e ulaşılamazsa noktalar düz çizgiyle birleştirilir.
        """
        m = self._new_map()
        idx = [i - 1 for i in sequence]
        latlon = [(float(self.data.dataset.at[i, "Latitude"]), float(self.data.dataset.at[i, "Longitude"]))
                  for i in idx]

        self.road_route = None
        try:
            self.road_route = osrm.route([(lon, lat) for lat, lon in latlon])
        except Exception as ex:  # ağ hatası, zaman aşımı, OSRM hatası
            print("OSRM rotası alınamadı, düz çizgi çiziliyor:", ex)

        for j in range(len(idx) - 1):
            a, b = self._label(idx[j])[0], self._label(idx[j + 1])[0]
            if self.road_route:
                leg = self.road_route["legs"][j]
                points = leg["geometry"]
                tip = f"{j + 1}. {a} → {b}: {leg['distance_km']:.2f} km, {leg['duration_min']:.0f} min"
            else:
                points = [latlon[j], latlon[j + 1]]
                tip = f"{j + 1}. {a} → {b} (düz çizgi)"
            folium.PolyLine(points, color=ROUTE_COLOR, weight=4, opacity=0.85, tooltip=tip).add_to(m)

        for order, (i, (lat, lon)) in enumerate(zip(idx, latlon), start=1):
            code, place = self._label(i)
            note = ""
            if order == 1:
                note = " (başlangıç)"
            elif order == len(idx):
                note = " (bitiş)"
            icon = folium.DivIcon(
                icon_size=(24, 24), icon_anchor=(12, 12),
                html=(f'<div style="width:22px;height:22px;border-radius:11px;background:{ROUTE_COLOR};'
                      'border:2px solid white;color:white;font:bold 11px sans-serif;'
                      f'display:flex;align-items:center;justify-content:center;">{order}</div>'))
            folium.Marker([lat, lon], icon=icon, tooltip=f"{order}. {code} {place}{note}",
                          popup=f"<b>{order}. {code}</b> {place}{note}").add_to(m)

        if self.road_route:
            total = (f"Karayolu: {self.road_route['distance_km']:.2f} km, "
                     f"{self.road_route['duration_min']:.0f} min (OSRM)")
        else:
            total = "Karayolu geometrisi alınamadı; noktalar düz çizgiyle birleştirildi."
        m.get_root().html.add_child(folium.Element(
            '<div style="position:fixed;bottom:24px;left:12px;z-index:9999;background:white;'
            f'padding:4px 8px;border-radius:4px;font:12px sans-serif;box-shadow:0 0 4px #888;">{total}</div>'))

        return m
