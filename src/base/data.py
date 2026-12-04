import os

import numpy as np
import pandas as pd
from haversine import haversine

# Excel dosyasında bu sayfalar varsa matrisler hesaplanmaz, buradan okunur
# (ör. karayolu_matrisi.py ile üretilen OSRM karayolu mesafe ve süreleri).
DISTANCE_SHEET = "Mesafe_km"
DURATION_SHEET = "Sure_dk"


class Data:
    dataset = None
    distance_matrix = None  # Get distances
    duration_matrix = None  # dakika; yalnızca dosyada süre sayfası varsa
    distance_source = None
    location_names = []

    def __init__(self, data_path):
        self.__sheets = {}
        self.__set_data(data_path)
        self.__set_distance_matrix()

    def __set_data(self, data_path):
        # Uzantı yolun sonundan alınır (klasör adlarındaki noktalar, ör. "gmail.com", karışmasın).
        extension = os.path.splitext(data_path)[1].lower()
        if extension in (".xlsx", ".xls"):
            print("reading excel file")
            # Konumlar her zaman ilk sayfadadır.
            self.__sheets = pd.read_excel(data_path, sheet_name=None)
            self.dataset = next(iter(self.__sheets.values()))
        elif extension == ".csv":
            print("reading csv file")
            self.dataset = pd.read_csv(data_path, delimiter=';' ,encoding='utf-8', decimal=',')


        print(self.dataset)

        self.location_names = self.dataset.Name.to_list()

    def __read_matrix(self, sheet_name):
        """Satır ve sütun başlıkları konum adları (Name) olan kare matris."""
        sheet = self.__sheets[sheet_name].set_index(self.__sheets[sheet_name].columns[0])
        names = [str(x) for x in self.location_names]
        if [str(x) for x in sheet.index] != names or [str(x) for x in sheet.columns] != names:
            raise ValueError(f"'{sheet_name}' sayfasının satır/sütun başlıkları konum sırasıyla aynı olmalıdır.")
        return sheet.to_numpy(dtype=float)

    def __set_distance_matrix(self):
        if DISTANCE_SHEET in self.__sheets:
            self.distance_matrix = self.__read_matrix(DISTANCE_SHEET)
            self.distance_source = "Karayolu (dosyadaki matris), km"
            if DURATION_SHEET in self.__sheets:
                self.duration_matrix = self.__read_matrix(DURATION_SHEET)
            return

        self.distance_source = "Haversine (kuş uçuşu), km"
        n = len(self.location_names)  # Number of locations
        self.distance_matrix = np.zeros((n, n))

        for i in range(0, n):
            for j in range(0, i):
                if i != j:
                    self.distance_matrix[i, j] = haversine(
                        (
                           float(self.dataset.loc[i, "Latitude"]),
                            float(self.dataset.loc[i, "Longitude"]),
                        ),
                        (
                           float( self.dataset.loc[j, "Latitude"]),
                         float(   self.dataset.loc[j, "Longitude"]),
                        ),
                    )
                    self.distance_matrix[j][i] = self.distance_matrix[i][j]
