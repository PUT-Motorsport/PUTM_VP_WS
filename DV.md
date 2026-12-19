# Branch DV: obecnie jazda tylko po trajektorii

Bez lidaru i kamer. Pozycja wyłącznie z odometrii (IMU VectorNav `/vectornav/imu` + prędkości kół)

## Uruchomienie
```bash
./setup.sh          # menu "Driverless (DV)": Enable DV, trajektoria, maks. prędkość i moment, kierownica
colcon build        # acados z /home/putm/acados albo $ACADOS_INSTALL_DIR
ros2 launch launch/putm_ws.launch.py
```
Po zmianie samego Kconfig wystarczy restart launch (bez budowania).

Węzły w trybie DV: `dv_odometry`, `dv_trajectory`, `dv_controller` (zamiast `controller`).

## Bez VectorNava (`DV_NO_VECTORNAV`)
Kurs z czujnika kierownicy i prędkości kół, więc działa tylko bez poślizgu i podsterowności: małe momenty (30 Nm) i 3 m/s.
Wartości `default` z Kconfig nie nadpisują już zapisanych w `.config`: prędkość i moment sprawdź w menu.
Kalibracja przed jazdą: `DV_STEER_ZERO` (odczyt przy kołach na wprost), potem `DV_STEER_GAIN_E3` skrętem o znanym kącie.
Czujnik kierownicy musi działać, także na prostej. Skręty wymagają włączonej kierownicy i przełożenia ODrive.

## ODrive po USB
Węzeł `dv_odrive` (ASCII protocol, firmware 0.5.6) startuje tylko przy włączonej kierownicy. Port i oś w Kconfig
(stabilna ścieżka: `/dev/serial/by-id/...`, użytkownik usługi musi być w grupie `dialout`).
Silnik musi być wcześniej skalibrowany w ODrive; ustaw tam `trap_traj` (prędkość, przyspieszenie) i limit prądu.
Brak komend przez 0,2 s albo zamknięcie węzła: IDLE. Jeśli padnie sam `dv_odrive`, oś zostaje w closed loop.

## Obsługa
1. RTD jak zwykle. Bolid stoi, pedał puszczony: `IDLE -> ARMED`. Na `ARMED` postój uśrednia bias żyroskopu, więc poczekaj kilka sekund.
2. Pedał > 50%: `ACTIVE`, NMPC jedzie. Trajektoria zaczyna się w miejscu i kierunku, w którym stoi bolid.
3. Pedał < 30%: momenty 0, ODrive IDLE. To jedyny programowy warunek przerwania (brak wiadomości o pedale liczy się jak puszczony).
   Hamulec i błąd toru niczego nie przerywają. Kill switch działa sprzętowo.
4. Po mecie `FINISHED` (momenty 0, bez hamulca: hamuje kierowca). Puść pedał i zatrzymaj bolid, żeby uzbroić ponownie.

Powód braku uzbrojenia jest w logu (`Nie uzbrajam: ...`). Stan: `dv/state`, diagnostyka 10 Hz: `dv/debug`
(vx vy r X Y yaw s0 e_n delta delta_cmd tau_fl fr rl rr status czas_ms).

## Przed pierwszą jazdą (koła w górze)
- Znak czujnika kierownicy: skręt w lewo ma dawać dodatnie `delta` w `dv/debug` (`DV_STEER_SENSOR_INVERT`).
- ODrive: ustaw `DV_ODRIVE_GEAR_X1000` (0 = nie uzbraja) i kierunek (`DV_ODRIVE_INVERT`). Prędkość i prąd ogranicz w samym ODrive.
- Bez kierownicy (`DV_ENABLE_STEERING=n`) da się przejąć tylko proste; kierownicę trzyma kierowca.
- Czas solvera: kolumna `czas_ms` w `dv/debug`.

## Na bolid
Branche `dv` istnieją tylko lokalnie. Usługa `pmx_system.service` startuje `/home/putm/putm_ws`, więc trzeba tam przełączyć się na `dv`
(repo główne, `putm_controller`, `putm_sim_gen`, `putm_vcl` z biblioteką CAN `7dcf7d7`, `putm_recorder`).

## Pochodzenie
- Solver: `src/putm_controller/src/putm_sim_gen/dv_nmpc`, generowany z `DV_NMPC.m` (`generate_dv_nmpc_solver.m`).
- Trajektorie: `src/putm_controller/trajectories`, eksport `trk_*.mat` z symulacji CarMakera.
- Mapa kierownicy: `src/putm_controller/config/dv_steering_table.csv` (pomiar z bolidu).
