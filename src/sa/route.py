import random


class RouteSA():
    """Benzetilmiş tavlamada tek bir çözüm (rota).

    sequence: başlangıç ve bitiş noktaları hariç, ziyaret sırasına göre
    noktaların 1 tabanlı numaraları. start, stop ve distance_matrix 0 tabanlıdır.
    """

    def __init__(self, distance_matrix, route_size=None, start=0, stop=1, sequence=None):
        self.distance_matrix = distance_matrix
        self.start = start
        self.stop = stop

        # Verilen rota her zaman önceliklidir; verilmemişse rastgele rota üretilir.
        if sequence is not None:
            self.sequence = list(sequence)
        elif route_size:
            self.create_random_sequence(route_size)
        else:
            raise ValueError("route_size veya sequence verilmelidir.")

        self.total_distance = self.get_distance()

    def get_distance(self, sequence=None):
        """Başlangıç -> sequence -> bitiş yolunun toplam uzunluğu."""
        if sequence is None:
            sequence = self.sequence
        d = self.distance_matrix

        if not sequence:
            return d[self.start][self.stop]

        total_distance = d[self.start][sequence[0] - 1]
        for i in range(len(sequence) - 1):
            total_distance += d[sequence[i] - 1][sequence[i + 1] - 1]
        total_distance += d[sequence[-1] - 1][self.stop]
        return total_distance

    def reversal_delta(self, i, j):
        """sequence[i..j] ters çevrilirse toplam mesafedeki değişim.

        Yalnızca iki ucun bağlantısı değişir; bu yüzden O(1) hesaplanır.
        Simetrik mesafe matrisi (d[a][b] == d[b][a]) varsayar.
        """
        d = self.distance_matrix
        seq = self.sequence
        a = self.start if i == 0 else seq[i - 1] - 1
        b = seq[i] - 1
        c = seq[j] - 1
        e = self.stop if j == len(seq) - 1 else seq[j + 1] - 1
        return d[a][c] + d[b][e] - d[a][b] - d[c][e]

    def reverse(self, i, j):
        """sequence[i..j] parçasını yerinde ters çevirir (2-opt hamlesi)."""
        self.sequence[i:j + 1] = self.sequence[i:j + 1][::-1]

    def create_random_sequence(self, route_size):
        self.sequence = list(range(1, route_size + 1))
        self.sequence = [city for city in self.sequence if city != (self.start + 1) and city != (self.stop + 1)]
        random.shuffle(self.sequence)
