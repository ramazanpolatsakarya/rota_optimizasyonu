import random


class RouteGA():
    sequence = []
    total_distance = -1
    distance_matrix = None
    local_search = True
    # Değerlendirme sayaçları (benchmark'ta yöntemlerin bütçesini karşılaştırmak için):
    # oluşturulan rota sayısı ve uygulanan 2-opt turu sayısı. Her tur m(m-1)/2 hamle dener.
    created = 0
    passes_2opt = 0

    def __init__(self, distance_matrix, route_size=None, start = 0,stop = 1, sequence=None, symmetric=True,
                 local_search=True):
        self.distance_matrix = distance_matrix
        self.start = start
        self.stop = stop
        # Asimetrik matriste (ör. karayolu) parça ters çevrilince iç kenarların yönü de değişir.
        self.symmetric = symmetric
        # False: yeni rotalara 2-opt uygulanmaz (yerel aramanın katkısını ölçmek için)
        self.local_search = local_search
        RouteGA.created += 1

        if route_size:
            self.create_random_sequence(route_size)
        elif sequence:
            self.sequence = sequence
        else:
            exit

        if self.local_search:
            self.apply_2opt()

        self.total_distance = self.get_distance()

    def get_distance(self):

        total_distance = 0
        sequence = self.sequence
        total_distance += self.distance_matrix[self.start][sequence[0]-1]
        
        for i in range(0, len(sequence) - 1):
            total_distance += self.distance_matrix[sequence[i] - 1][sequence[i + 1] - 1]
        # total_distance += self.distance_matrix[0][sequence[-1] - 1]
        total_distance += self.distance_matrix[sequence[-1] - 1][self.stop]
        return total_distance
    


    def extended_path(self):
        """Başlangıç ve bitişi de içeren yol, 0 tabanlı matris indeksleriyle."""
        return [self.start] + [city - 1 for city in self.sequence] + [self.stop]

    def apply_2opt(self):
        """Bir tur 2-opt (ilk iyileştirme): rotayı kısaltan ters çevirme bulunduğu anda uygulanır.

        Hamleler başlangıç ve bitişi de içeren yol p üzerinde tanımlıdır; p[i+1..j-1]
        (en az iki ara nokta) ters çevrilir. Başlangıç ve bitiş sabit kaldığından ilk ve son
        ara nokta dahil m(m-1)/2 hamle değerlendirilir (m = ara nokta sayısı).
        """
        RouteGA.passes_2opt += 1
        if not self.symmetric:
            self.apply_2opt_asymmetric()
            return

        d = self.distance_matrix
        p = self.extended_path()
        n = len(p)

        for i in range(0, n - 2):
            for j in range(i + 3, n):
                current_connection = d[p[i]][p[i + 1]] + d[p[j - 1]][p[j]]
                reversed_connection = d[p[i]][p[j - 1]] + d[p[i + 1]][p[j]]
                if reversed_connection < current_connection:
                    p[i + 1 : j] = p[j - 1 : i : -1]

        self.sequence = [city + 1 for city in p[1:-1]]
        self.total_distance = self.get_distance()

    def apply_2opt_asymmetric(self):
        """apply_2opt ile aynı hamleler; fark ters çevrilen parçanın iç kenarlarını da sayar.

        p[i+1..j-1] ters çevrilir. İleri ve geri yön kenar toplamları önek
        dizilerinde tutulduğu için her aday O(1) değerlendirilir.
        """
        d = self.distance_matrix
        p = self.extended_path()
        n = len(p)

        def prefixes(s):
            fwd, bwd = [0.0], [0.0]
            for t in range(len(s) - 1):
                fwd.append(fwd[-1] + d[s[t]][s[t + 1]])
                bwd.append(bwd[-1] + d[s[t + 1]][s[t]])
            return fwd, bwd

        fwd, bwd = prefixes(p)
        for i in range(0, n - 2):
            for j in range(i + 3, n):
                a, b, c, e = p[i], p[i + 1], p[j - 1], p[j]
                old = d[a][b] + (fwd[j - 1] - fwd[i + 1]) + d[c][e]
                new = d[a][c] + (bwd[j - 1] - bwd[i + 1]) + d[b][e]
                if new < old:
                    p[i + 1 : j] = p[j - 1 : i : -1]
                    fwd, bwd = prefixes(p)

        self.sequence = [city + 1 for city in p[1:-1]]
        self.total_distance = self.get_distance()

    def crossover(route1, route2, distance_matrix,start,stop):
        sequence1 = route1.sequence
        sequence2 = route2.sequence
        sequence_length = len(sequence1)

        # selected_number = random.randint(1, sequence_length)  # Starting point
        selected_number = random.choice(sequence1)  # Starting point

        sequence1_index = sequence1.index(selected_number)
        sequence2_index = sequence2.index(selected_number)

        # Continue adding numbers until False
        sequence1_flag = True
        sequence2_flag = True

        # Empty route
        new_sequence = [0] * sequence_length

        new_sequence[0] = selected_number

        cursor_forward = 1
        cursor_backward = sequence_length - 1

        while sequence1_flag == True or sequence2_flag == True:
            if sequence1_flag == True:
                # Take the index to the beginning point if it is at the finish
                if sequence1_index == sequence_length - 1:
                    sequence1_index = 0
                else:
                    sequence1_index += 1

                # Is next value added? Then change flag to False
                # Else add next value to list
                if sequence1[sequence1_index] in new_sequence:
                    sequence1_flag = False
                else:
                    new_sequence[cursor_forward] = sequence1[sequence1_index]
                    cursor_forward += 1
            if sequence2_flag == True:
                # Take the index to the finish point if it is at the beginning
                if sequence2_index == 0:
                    sequence2_index = sequence_length - 1
                else:
                    sequence2_index -= 1

                # Is the next value added before? If yes, change the flag to False
                # Else add the next value to the list
                if sequence2[sequence2_index] in new_sequence:
                    sequence2_flag = False
                else:
                    new_sequence[cursor_backward] = sequence2[sequence2_index]
                    cursor_backward -= 1

        remaining_numbers = [x for x in sequence1 if x not in new_sequence]
        random.shuffle(remaining_numbers)

        for i in range(len(remaining_numbers)):
            new_sequence[cursor_forward] = remaining_numbers[i]
            cursor_forward += 1

        return RouteGA(distance_matrix=distance_matrix, sequence=new_sequence, start=start, stop=stop,
                       symmetric=route1.symmetric, local_search=route1.local_search)

    def mutation(sequence):
        size = len(sequence)
        selected_number = random.choice(sequence)
        random_index = random.randint(0, size - 1)
        new_sequence = list(sequence)
        new_sequence.remove(selected_number)
        new_sequence.insert(random_index, selected_number)
        return new_sequence

    def create_random_sequence(self, route_size):
        self.sequence = list(range(1, route_size + 1))
        self.sequence = [city for city in self.sequence if city != (self.start + 1) and city != (self.stop + 1)]
        random.shuffle(self.sequence)