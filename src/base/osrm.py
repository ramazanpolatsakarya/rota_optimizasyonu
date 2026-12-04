"""OSRM (Open Source Routing Machine) istemcisi: karayolu mesafe/süre matrisi ve rota geometrisi.

Koordinatlar her yerde (boylam, enlem) sırasıyla verilir; OSRM'in beklediği sıra budur.
Varsayılan sunucu herkese açık demo sunucusudur ve yalnızca hafif kullanım içindir.
"""

import json
import urllib.request

DEFAULT_SERVER = "https://router.project-osrm.org"
DEFAULT_PROFILE = "driving"
USER_AGENT = "rota-optimizasyonu"


class OSRMError(Exception):
    pass


def _get(url, timeout):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        result = json.load(r)
    if result.get("code") != "Ok":
        raise OSRMError(f"{result.get('code')}: {result.get('message', '')}")
    return result


def _coords(points):
    return ";".join(f"{lon:.6f},{lat:.6f}" for lon, lat in points)


def table(points, server=DEFAULT_SERVER, profile=DEFAULT_PROFILE, timeout=120):
    """Tüm nokta çiftleri için karayolu mesafesi (km) ve sürüş süresi (dk).

    Dönüş: (mesafe_km, sure_dk, baglanti). Matrisler liste listesidir; [i][j] i'den j'ye
    (asimetrik olabilir). baglanti, her noktanın bağlandığı yol noktasını (boylam, enlem),
    bağlanma uzaklığını (m) ve yol adını içerir.
    """
    url = f"{server.rstrip('/')}/table/v1/{profile}/{_coords(points)}?annotations=distance,duration"
    result = _get(url, timeout)
    if any(v is None for row in result["distances"] + result["durations"] for v in row):
        raise OSRMError("Bazı noktalar arasında karayolu bağlantısı bulunamadı.")
    distance_km = [[v / 1000 for v in row] for row in result["distances"]]
    duration_min = [[v / 60 for v in row] for row in result["durations"]]
    snaps = [{"location": tuple(w["location"]), "distance_m": w["distance"], "name": w.get("name", "")}
             for w in result["sources"]]
    return distance_km, duration_min, snaps


def route(points, server=DEFAULT_SERVER, profile=DEFAULT_PROFILE, timeout=60):
    """Noktaları verilen sırayla dolaşan karayolu rotası.

    Duraklarda geri dönüşe izin verilir (continue_straight=false); böylece etap mesafeleri
    tablo servisinin değerleriyle uyuşur. Dönüş sözlüğü:
        distance_km, duration_min  rota toplamı
        legs                       her etap için {distance_km, duration_min, geometry}
                                   geometry: [(enlem, boylam), ...] (folium sırası)
    """
    if len(points) < 2:
        raise ValueError("Rota için en az iki nokta gerekir.")
    url = (f"{server.rstrip('/')}/route/v1/{profile}/{_coords(points)}"
           "?overview=false&steps=true&geometries=geojson&continue_straight=false")
    best = _get(url, timeout)["routes"][0]

    legs = []
    for leg in best["legs"]:
        geometry = []
        for step in leg["steps"]:
            for lon, lat in step["geometry"]["coordinates"]:
                if not geometry or geometry[-1] != (lat, lon):
                    geometry.append((lat, lon))
        legs.append({"distance_km": leg["distance"] / 1000, "duration_min": leg["duration"] / 60,
                     "geometry": geometry})
    return {"distance_km": best["distance"] / 1000, "duration_min": best["duration"] / 60, "legs": legs}
