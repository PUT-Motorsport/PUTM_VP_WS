# Testy DV: proste, różne momenty

Bolid sam zadaje momenty na 4 koła na prostej 5 / 10 / 15 / 20 / 25 m. **Kierownicę trzyma kierowca** (ODrive nieużywany).
Odometria: VectorNav + prędkości kół. Startuje sam z całym stackiem, ustawienia w `config/dv_test.yaml`.
`./setup.sh`, `.config` i `vehicle.yaml` nie są do tego potrzebne.

**Nic z tego nie było jeszcze budowane ani uruchamiane na bolidzie.** Zacznij od kroków 1–2 i zostaw czas na budowanie.

## 0. Bezpieczeństwo

- **Przy `enable: true` po każdym włączeniu bolidu pedał gazu steruje DV, a nie normalną jazdą.**
- Przejęcie: pedał gazu **> 50%** i trzymać. Puszczenie (< 30%) = momenty 0. To jedyne przerwanie poza kill switchem.
- **Hamulec nie przerywa DV.** Najpierw puść gaz, potem hamuj.
- Na końcu bolid hamuje rekuperacją. Przy pełnej baterii może nie hamować: bądź gotów na hamulec.
- Po `FINISHED` puszczenie i ponowne wciśnięcie gazu rusza **całą długość od nowa z miejsca, w którym stoisz**.
- Wolne miejsce: długość trajektorii + co najmniej 10 m.
- W trybie DV nie ma normalnej jazdy pedałem: po przejeździe bolid trzeba cofnąć ręcznie.

## 1. Wdrożenie (jednorazowo)

DV uruchamia usługa `pmx_system` razem z całym stackiem, z katalogu `~/putm_ws`. Bolid nie ma internetu, więc kopia
z laptopa. Najpierw kopia zapasowa na bolidzie (w `~/putm_ws` były niezacommitowane zmiany):

```bash
ssh putm@putm.local 'cp -a ~/putm_ws ~/putm_ws_backup'
rsync -a --exclude /build --exclude /install --exclude /log --exclude .git --exclude '.config*' \
  --exclude /config/vehicle.yaml --exclude /src/vectornav --exclude 'src/Xsens_MTi_ROS_Driver_and_Ntrip_Client' \
  ~/putm/putm_ws_dv/ putm@putm.local:~/putm_ws/
```

VectorNav i `vehicle.yaml` zostają z bolidu. `amk_node` przychodzi z laptopa (bez obejścia jednego koła, muszą działać
**wszystkie cztery falowniki**).

## 2. Budowanie (jednorazowo)

```bash
ssh putm@putm.local
sudo systemctl stop pmx_system
cd ~/putm_ws && source /opt/ros/humble/setup.bash && colcon build
```

Musi skończyć się bez `Failed`. Solver wygenerowano na laptopie, a zgodność z acados na bolidzie nie jest sprawdzona.
Jeśli budowa się nie uda, przywróć starą: `mv ~/putm_ws ~/putm_ws_dv_failed && mv ~/putm_ws_backup ~/putm_ws`.

Potem `sudo systemctl start pmx_system` albo restart bolidu.

## 3. Normalne użycie

Włączasz bolid i DV startuje samo. Nic nie uruchamiasz.

## 4. Zmiana trajektorii i momentu

Edytuj `~/putm_ws/config/dv_test.yaml`, potem **wyłącz i włącz bolid** (albo `sudo systemctl restart pmx_system`).

| Pole | Wartości | Domyślnie |
| --- | --- | --- |
| `enable` | `true` (DV) / `false` (normalny kontroler TV) | `true` |
| `trajectory` | `straight5`, `straight10`, `straight15`, `straight20`, `straight25` | `straight5` |
| `max_torque` | 10–107.8 Nm na koło | 20 |
| `v_max` | do 5 m/s | 3 |
| `use_steering_sensor` | `false` / `true` | `false` |
| `record` | `true` / `false` | `true` |

`max_torque` to **limit**, nie stały moment. Ogranicza też planowane przyspieszenie i hamowanie
(ok. 0,058 m/s² na każdy 1 Nm, najwyżej 5,8). Na krótkiej prostej i przy małym `v_max` wysoki limit nie musi zostać osiągnięty.

## 5. Podgląd

```bash
journalctl -u pmx_system -f | grep -E "DV|ARMED|ACTIVE|FINISHED|uzbrajam|Trajektoria"
```

Po starcie ma być linia `DV test: ...` z wybraną trajektorią. `DV NIE WYSTARTOWAŁ: ...` oznacza błąd w yamlu
(działa wtedy tylko CAN, bez kontrolera). Do poleceń `ros2` w sesji SSH:
`source /opt/ros/humble/setup.bash && source ~/putm_ws/install/setup.bash`.

## 6. Kontrole przed pierwszą jazdą (bez RTD)

W sesji SSH (oba `source` z punktu 5; `ls /dev/ttyUSB*` musi pokazać VectorNav, `ip -br link | grep can` magistrale UP):

```bash
ros2 topic hz /vectornav/imu                 # rzędu 100 Hz; poniżej 50 Hz nie jedź
ros2 topic echo /dv/odometry --field twist.twist.linear.x   # popchnij do przodu: dodatnie
ros2 topic echo /dv/accel --field vector.x                  # przy ruszaniu do przodu: dodatnie
ros2 topic echo /dv/odometry --field twist.twist.angular.z  # pchaj po łuku w LEWO: dodatnie
ros2 topic echo /putm_vcl/frontbox_driver_input --field pedal_position  # > 225 to przejęcie, < 135 puszczenie
```

**Zły znak którejkolwiek z pierwszych trzech wartości = nie jedź.** Przy złym znaku obrotu rozdział momentów
będzie pogłębiał skręt zamiast go korygować.

## 7. Koła w powietrzu (obowiązkowo)

W yamlu `straight5`, `max_torque: 10`, restart. RTD jak zwykle, poczekaj na `IDLE -> ARMED`, wciśnij gaz > 50%.

- **Wszystkie 4 koła muszą kręcić się do przodu.** Branch DV ma inny znak momentu lewego przedniego koła niż `dev`.
- Puszczenie gazu: koła tracą moment.
- To pierwsze uruchomienie solvera na bolidzie. Sprawdź `ros2 topic echo /dv/debug`: element o indeksie 14 (status)
  ma być 0, o indeksie 15 (czas w ms) wyraźnie poniżej 100. Status stale różny od 0 = nie jedź.

## 8. Przejazd

1. Bolid stoi w miejscu startu, koła na wprost, nieruchomo co najmniej 5 s (zerowanie żyroskopu).
2. RTD, pedał puszczony. W logu `IDLE -> ARMED (gotowy, pedał puszczony)`.
3. Wciśnij gaz > 50% i trzymaj, kierownica na wprost: `ARMED -> ACTIVE`.
4. Po `FINISHED` puść gaz, zahamuj, jeśli trzeba.
5. Cofnij bolid i powtórz od punktu 1. Restart potrzebny tylko po zmianie yamla.

Kolejność: zacznij od `straight5` przy 20 Nm; potem dłuższe przy 20 Nm; dopiero potem większy moment (30, 50, ...),
znów zaczynając od krótkich. Każdy wariant 2–3 razy.

**Po pierwszym przejeździe po ziemi**, zanim podniesiesz moment, sprawdź w nagraniu, czy przy skręcaniu bolidu
w lewo (`angular.z` > 0) prawe koła dostają mniejszy moment niż lewe (korekta przeciwdziała). Jeśli większy, nie jedź dalej.

Orientacyjnie z symulacji (uproszczony model, nie bolid):

| Przejazd | Czas | Maks. prędkość | Uwagi |
| --- | ---: | ---: | --- |
| 5 m, 20 Nm, 3 m/s | 4 s | 2,1 m/s | |
| 10 m, 20 Nm, 3 m/s | 6 s | 3 m/s | |
| 25 m, 20 Nm, 3 m/s | 11 s | 3 m/s | stanął ok. 0,6 m za metą |
| 10 m, 107.8 Nm, 5 m/s | 3,5 s | 5 m/s | moment do ok. 90 Nm |

## 9. Gdy nie rusza

| Komunikat / objaw | Przyczyna |
| --- | --- |
| `Nie uzbrajam: brak odometrii` | VectorNav (`/dev/ttyUSB*`, hz) albo brak danych z kół (falowniki, CAN) |
| `Nie uzbrajam: brak sygnału pedału` | CAN / frontbox |
| `Nie uzbrajam: bolid się porusza` | stań |
| nic po wciśnięciu gazu | nie było `ARMED` przed wciśnięciem: puść i poczekaj |
| `ACTIVE`, ale koła stoją | brak RTD. **Puść gaz przed włączeniem RTD** |
| `DV NIE WYSTARTOWAŁ` | treść komunikatu: błąd w `dv_test.yaml` albo brak zbudowanego pakietu |
| `Działa już węzeł kontrolera` | `pkill -INT -f lib/putm_controller/dv_` |
| `dv_nmpc status 4` | pojedyncze: bez znaczenia; ciągłe: puść gaz |

## 10. Po testach

W `dv_test.yaml` ustaw `enable: false` i zrestartuj bolid: wraca normalny kontroler TV z Xsensem. Stary stan w całości
przywraca kopia `~/putm_ws_backup` (i ponowne `colcon build`).

Nagrywanie trwa od startu do wyłączenia, więc pilnuj miejsca na dysku (`df -h ~`). Po odcięciu zasilania nagranie może
wymagać `ros2 bag reindex <katalog>`. Kopiowanie na laptopa:

```bash
scp -r putm@putm.local:~/dv_logs ~/putm/dv_logs
```
