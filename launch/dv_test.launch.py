"""Testy DV na prostych: CAN/falowniki + VectorNav + węzły DV + nagrywanie. Bez skrętu (kierownicę trzyma kierowca).

ros2 launch launch/dv_test.launch.py [trajectory:=straight10] [max_torque:=30] [v_max:=3.0]
Normalnie uruchamia go launch/putm_ws.launch.py (usługa), gdy w yamlu jest enable: true.
Domyślne wartości: config/dv_test.yaml. hardware:=false pomija CAN i VectorNav (próba na sztucznym bolidzie).
"""
import os
import subprocess
from datetime import datetime
from pathlib import Path

import yaml
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, IncludeLaunchDescription, LogInfo, OpaqueFunction
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import Node

CONFIG = Path(__file__).resolve().parents[1] / "config" / "dv_test.yaml"
ARGS = ("trajectory", "max_torque", "v_max", "use_steering_sensor", "record", "hardware")
TOPICS = ["/dv/state", "/dv/debug", "/dv/odometry", "/dv/accel", "/dv/trajectory", "/vectornav/imu",
          "/putm_vcl/setpoints", "/putm_vcl/frontbox_driver_input", "/putm_vcl/steering_wheel", "/putm_vcl/rtd"]
TOPICS += [f"/putm_vcl/amk/{a}/{s}/{k}" for a in ("front", "rear") for s in ("left", "right")
           for k in ("actual_values1", "actual_values2", "setpoints")]


def include(package, name):
    path = os.path.join(get_package_share_directory(package), "launch", name)
    return IncludeLaunchDescription(PythonLaunchDescriptionSource(path))


def start(context):
    cfg = {"hardware": True, **yaml.safe_load(CONFIG.read_text())}
    for name in ARGS:
        value = context.launch_configurations.get(name, "")
        if value:
            cfg[name] = yaml.safe_load(value)

    trajectory, max_torque, v_max = str(cfg["trajectory"]), float(cfg["max_torque"]), float(cfg["v_max"])
    share = Path(get_package_share_directory("putm_controller"))
    allowed = sorted(p.stem for p in (share / "trajectories").glob("straight*.csv"))
    if trajectory not in allowed:
        raise RuntimeError(f"Nieznana trajektoria '{trajectory}'. Dostępne: {', '.join(allowed)}")
    if not 10 <= max_torque <= 107.8:
        raise RuntimeError(f"max_torque={max_torque} poza zakresem 10..107.8 Nm")
    if not 0 < v_max <= 5:
        raise RuntimeError(f"v_max={v_max} poza zakresem (0, 5] m/s")
    # drugi kontroler albo stary dv_trajectory (inna długość!) z poprzedniego uruchomienia
    if subprocess.run(["pgrep", "-f", "lib/putm_controller/(controller|dv_controller|dv_trajectory)"],
                      stdout=subprocess.DEVNULL).returncode == 0:
        raise RuntimeError("Działa już węzeł kontrolera lub trajektorii. Zamknij go (pgrep -af putm_controller).")

    sign = 1.0 if cfg["use_steering_sensor"] else 0.0
    parameters = {
        "dv_odometry": {"steer_sensor_sign": sign, "no_vectornav": False},
        "dv_trajectory": {"trajectory": trajectory, "v_max": v_max, "max_torque": max_torque},
        "dv_controller": {"enable_steering": False, "max_torque": max_torque, "steer_sensor_sign": sign},
    }
    actions = [LogInfo(msg=f"DV test: {trajectory}, {max_torque} Nm, {v_max} m/s, czujnik skrętu: {bool(sign)}")]
    if cfg["hardware"]:
        actions += [include("putm_vcl", "putm_vcl.launch.py"), include("vectornav", "vectornav.launch.py")]
    actions += [Node(package="putm_controller", executable=name, name=name, parameters=[params], output="screen")
                for name, params in parameters.items()]
    if cfg["record"]:
        out = Path.home() / "dv_logs" / f"{datetime.now():%m%d_%H%M%S}_{trajectory}_{max_torque:g}Nm_{v_max:g}ms"
        out.parent.mkdir(exist_ok=True)
        actions.append(ExecuteProcess(cmd=["ros2", "bag", "record", "-o", str(out), *TOPICS], output="log"))
    return actions


def setup(context):
    # usługa restartuje launch po błędzie w pętli, więc przy złych ustawieniach zostaje CAN bez kontrolera
    try:
        return start(context)
    except Exception as error:
        hardware = context.launch_configurations.get("hardware", "true") != "false"
        return [LogInfo(msg=f"DV NIE WYSTARTOWAŁ: {error}")] + (
            [include("putm_vcl", "putm_vcl.launch.py")] if hardware else [])


def generate_launch_description():
    return LaunchDescription([DeclareLaunchArgument(n, default_value="") for n in ARGS]
                             + [OpaqueFunction(function=setup)])
