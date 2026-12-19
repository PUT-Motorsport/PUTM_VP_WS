# Testy DV: proste, różne momenty

Bolid sam zadaje momenty na 4 koła na prostej 5 / 10 / 15 / 20 / 25 m. **Kierownicę trzyma kierowca** (ODrive nieużywany).
Odometria: VectorNav + prędkości kół. Uruchomienie: `launch/dv_test.launch.py`, ustawienia w `config/dv_test.yaml`.
`./setup.sh`, `.config` i `vehicle.yaml` nie są do tego potrzebne.

**Nic z tego nie było jeszcze budowane ani uruchamiane na bolidzie.** Kroki 1–3 zrób dzień wcześniej.

## 0. Bezpieczeństwo

- Przejęcie: pedał gazu **> 50%** i trzymać. Puszczenie (< 30%) = momenty 0. To jedyne przerwanie poza kill switchem.
- **Hamulec nie przerywa DV.** Najpierw puść gaz, potem hamuj.
- Na końcu bolid hamuje rekuperacją. Przy pełnej baterii może nie hamować: bądź gotów na hamulec.
- Po `FINISHED` puszczenie i ponowne wciśnięcie gazu rusza **całą długość od nowa z miejsca, w którym stoisz**.
- Wolne miejsce: długość trajektorii + co najmniej 10 m.
- W trybie DV nie ma normalnej jazdy pedałem: po przejeździe bolid trzeba cofnąć ręcznie.

## 1. Przeniesienie kodu na bolid

Bolid nie ma internetu, więc kopia z laptopa do **osobnego** katalogu (`~/putm_ws` zostaje bez zmian):

```bash
rsync -a --exclude build --exclude install --exclude log --exclude .git \
  --exclude '.config.old' --exclude 'src/Xsens_MTi_ROS_Driver_and_Ntrip_Client' \
  ~/putm/putm_ws_dv/ putm@putm.local:~/putm_ws_dv/
```

## 2. Sprawdź lokalne zmiany na bolidzie

W `~/putm_ws` były niezacommitowane zmiany. Obejrzyj je i przenieś do `~/putm_ws_dv` to, co potrzebne do jazdy
(CAN, falowniki, VectorNav):

```bash
ssh putm@putm.local
cd ~/putm_ws && git status && git diff
git -C src/putm_vcl diff
git -C src/vectornav diff
```

Konfigurację VectorNava weź tę z bolidu (port i pola, o których wiadomo, że tam działają):

```bash
cp ~/putm_ws/src/vectornav/vectornav/config/vectornav.yaml ~/putm_ws_dv/src/vectornav/vectornav/config/
```

## 3. Budowanie

```bash
cd ~/putm_ws_dv
source /opt/ros/humble/setup.bash
export ACADOS_INSTALL_DIR=/home/putm/acados
colcon build --packages-up-to putm_vcl putm_controller vectornav
```

Musi skończyć się bez `Failed`. Solver wygenerowano na laptopie, a zgodność z wersją acados na bolidzie nie jest sprawdzona.
Jeśli budowa się nie uda, zapisz błąd i nie jedź; normalny system w `~/putm_ws` działa jak dotąd.
Bez `--symlink-install`.

## 4. Start dnia (po każdym włączeniu bolidu)

Usługa uruchamia normalny kontroler, który publikuje te same setpointy, więc trzeba ją zatrzymać
(launch odmówi startu, jeśli działa):

```bash
sudo systemctl stop pmx_system.service
tmux new -s dv                      # zerwane Wi-Fi nie zabije testu; powrót: tmux attach -t dv
cd ~/putm_ws_dv
source /opt/ros/humble/setup.bash && source install/setup.bash
export LD_LIBRARY_PATH=/home/putm/acados/lib:$LD_LIBRARY_PATH
ls /dev/ttyUSB*                     # VectorNav; przy ostatnim sprawdzeniu portu nie było
```

## 5. Wybór trajektorii i momentu

W pliku `config/dv_test.yaml` (działa od następnego uruchomienia, bez budowania) albo przy uruchomieniu:

```bash
ros2 launch launch/dv_test.launch.py
ros2 launch launch/dv_test.launch.py trajectory:=straight15 max_torque:=30 v_max:=3
```

| Parametr | Wartości | Domyślnie |
| --- | --- | --- |
| `trajectory` | `straight5`, `straight10`, `straight15`, `straight20`, `straight25` | `straight5` |
| `max_torque` | 10–107.8 Nm na koło | 20 |
| `v_max` | do 5 m/s | 3 |
| `use_steering_sensor` | `false` / `true` | `false` |
| `record` | `true` / `false` | `true` |

`max_torque` to **limit**, nie stały moment. Ogranicza też planowane przyspieszenie i hamowanie
(ok. 0,058 m/s² na każdy 1 Nm, najwyżej 5,8). Na krótkiej prostej i przy małym `v_max` wysoki limit nie musi zostać osiągnięty.

## 6. Kontrole przed pierwszą jazdą (bez RTD)

Uruchom launch, w drugim oknie tmux (`Ctrl+B`, `C`; potem oba `source` jak wyżej):

```bash
ros2 topic hz /vectornav/imu                 # ma płynąć, rzędu 100 Hz
ros2 topic echo /dv/odometry --field twist.twist.linear.x   # popchnij do przodu: dodatnie
ros2 topic echo /dv/accel --field vector.x                  # przy ruszaniu do przodu: dodatnie
ros2 topic echo /dv/odometry --field twist.twist.angular.z  # pchaj po łuku w LEWO: dodatnie
ros2 topic echo /putm_vcl/frontbox_driver_input --field pedal_position  # > 225 to przejęcie, < 135 puszczenie
```

**Zły znak którejkolwiek z pierwszych trzech wartości = nie jedź.** Przy złym znaku obrotu rozdział momentów
będzie pogłębiał skręt zamiast go korygować.

## 7. Koła w powietrzu (obowiązkowo)

`straight5`, `max_torque:=10`. RTD jak zwykle, poczekaj na `IDLE -> ARMED`, wciśnij gaz > 50%.

- **Wszystkie 4 koła muszą kręcić się do przodu.** Branch DV ma inny znak momentu lewego przedniego koła niż `dev`.
- Puszczenie gazu: koła tracą moment.

## 8. Przejazd

1. Bolid stoi w miejscu startu, koła na wprost, nieruchomo co najmniej 5 s (zerowanie żyroskopu).
2. RTD, pedał puszczony.
3. Uruchom launch. Czekaj na `IDLE -> ARMED (gotowy, pedał puszczony)`.
4. Wciśnij gaz > 50% i trzymaj. Kierownica na wprost. Komunikat `ARMED -> ACTIVE`.
5. Po `FINISHED` puść gaz, zahamuj, jeśli trzeba.
6. `Ctrl+C`, cofnij bolid. Następny przejazd od punktu 1.

Kolejność: zacznij od `straight5` przy 20 Nm; potem dłuższe przy 20 Nm; dopiero potem większy moment (30, 50, ...),
znów zaczynając od krótkich. Każdy wariant 2–3 razy.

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
| `pmx_system.service działa` | punkt 4 |
| `Działa już węzeł kontrolera` | `pgrep -af putm_controller`, zamknij stare uruchomienie |
| `dv_nmpc status 4` | pojedyncze: bez znaczenia; ciągłe: puść gaz |

## 10. Po testach

```bash
sudo systemctl start pmx_system.service      # powrót do normalnego systemu
```

Nagrania są w `~/dv_logs/<data>_<trajektoria>_<moment>_<prędkość>`; na laptopa:

```bash
scp -r putm@putm.local:~/dv_logs ~/putm/dv_logs
```
