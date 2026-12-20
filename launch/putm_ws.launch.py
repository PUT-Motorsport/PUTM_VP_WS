"""Cały stack. Usługa pmx_system uruchamia ten plik po starcie bolidu.

config/dv_test.yaml z `enable: true` włącza tryb DV (dv_test.launch.py zamiast kontrolera TV i Xsensa).
"""
from pathlib import Path

import yaml
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import PathJoinSubstitution
from launch_ros.substitutions import FindPackageShare

ROOT = Path(__file__).resolve().parent
DV_CONFIG = ROOT.parent / "config" / "dv_test.yaml"


def dv_enabled():
    if not DV_CONFIG.is_file():
        return False
    try:
        return yaml.safe_load(DV_CONFIG.read_text()).get("enable", False) is True
    except (yaml.YAMLError, AttributeError):
        return True  # zepsuty plik DV: nie włączaj po cichu kontrolera TV, błąd zgłosi dv_test.launch.py


def generate_launch_description():
    if dv_enabled():
        return LaunchDescription([
            IncludeLaunchDescription(PythonLaunchDescriptionSource(str(ROOT / "dv_test.launch.py"))),
            IncludeLaunchDescription(PythonLaunchDescriptionSource(PathJoinSubstitution(
                [FindPackageShare("putm_lap_timer"), "launch", "putm_lap_timer.launch.py"]))),
        ])

    packages_to_launch = [
        ("putm_vcl", None),
        ("putm_controller", None),
        ("putm_lap_timer", None),
        ("xsens_mti_ros2_driver", "xsens_mti_node.launch.py"),
    ]
    
    ld = LaunchDescription()
    
    for pkg, launch_file in packages_to_launch:
        actual_launch_file = launch_file if launch_file else f"{pkg}.launch.py"
        
        ld.add_action(
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(
                    PathJoinSubstitution([
                        FindPackageShare(pkg),
                        "launch",
                        actual_launch_file
                    ])
                )
            )
        )
        
    return ld
