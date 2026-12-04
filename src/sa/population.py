import math
import random

import numpy as np

from sa.route import RouteSA


class PopulationSA():
    """Benzetilmiş tavlama (Kirkpatrick, Gelatt ve Vecchi, 1983).

    - Başlangıç çözümü: rastgele bir rota.
    - Komşu çözüm: rastgele seçilen bir rota parçasının ters çevrilmesi (2-opt hamlesi).
    - Kabul: daha kısa rota her zaman, daha uzun rota exp(-Δ/T) olasılıkla kabul edilir.
    - İç döngü: her sıcaklıkta inner_iter komşu denenir.
    - Dış döngü: T = alpha * T; T <= T_min olunca durur. max_generation verilirse
      sıcaklık adımı sayısı ayrıca bununla sınırlanır (soğuma erken kesilebilir).

    current_generation, tamamlanan sıcaklık adımı sayısıdır. best_found_at, en iyi
    rotanın bulunduğu sıcaklık adımıdır (0: başlangıç rotası).
    """

    def __init__(
        self,
        route_size,
        distance_matrix,
        start,
        stop,
        T=1000.0,
        T_min=0.00001,
        alpha=0.995,
        inner_iter=100,
        max_generation=None,
    ):
        if not 0 < alpha < 1:
            raise ValueError("alpha 0 ile 1 arasında olmalıdır.")
        if T <= 0 or T_min <= 0:
            raise ValueError("T ve T_min pozitif olmalıdır.")

        self.max_generation = max_generation
        self.route_size = route_size
        self.distance_matrix = distance_matrix
        self.start = start
        self.stop = stop
        self.T = T
        self.T_min = T_min
        self.alpha = alpha
        self.inner_iter = inner_iter
        self.final_T = T

        # O(1) komşu hesabı yalnızca simetrik matriste geçerlidir (ör. kuş uçuşu).
        # Karayolu gibi asimetrik bir matriste rota uzunluğu baştan hesaplanır.
        self.symmetric = bool(np.allclose(distance_matrix, np.transpose(distance_matrix)))

        self.current_route = RouteSA(
            distance_matrix=distance_matrix, route_size=route_size, start=start, stop=stop
        )
        self.best_route = RouteSA(
            distance_matrix=distance_matrix, start=start, stop=stop, sequence=self.current_route.sequence
        )
        self.best_distance = self.best_route.total_distance
        self.current_generation = 0
        self.best_found_at = 0

    def simulated_annealing(self):
        current = self.current_route
        best_sequence = list(current.sequence)
        best_distance = current.total_distance
        n = len(current.sequence)
        T = self.T

        while n >= 2 and T > self.T_min and (
            self.max_generation is None or self.current_generation < self.max_generation
        ):
            for _ in range(self.inner_iter):
                i, j = sorted(random.sample(range(n), 2))

                if self.symmetric:
                    delta = current.reversal_delta(i, j)
                else:
                    seq = current.sequence
                    candidate = seq[:i] + seq[i:j + 1][::-1] + seq[j + 1:]
                    delta = current.get_distance(candidate) - current.total_distance

                if delta < 0 or random.random() < math.exp(-delta / T):
                    current.reverse(i, j)
                    current.total_distance += delta

                    if current.total_distance < best_distance:
                        best_sequence = list(current.sequence)
                        best_distance = current.total_distance
                        self.best_found_at = self.current_generation + 1

            T *= self.alpha
            self.current_generation += 1

        self.final_T = T
        # Biriken kayan nokta hatası olmasın diye en iyi rota baştan hesaplanır.
        self.best_route = RouteSA(
            distance_matrix=self.distance_matrix, start=self.start, stop=self.stop, sequence=best_sequence
        )
        self.best_distance = self.best_route.total_distance
        return self.best_route, self.best_distance
