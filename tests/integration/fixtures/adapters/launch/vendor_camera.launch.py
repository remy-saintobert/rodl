"""Camera interface over the vendor's driver: its topics renamed, the service added."""
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, OpaqueFunction
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def start(context):
    mount, parameters = (LaunchConfiguration(k).perform(context) for k in ("mount", "parameters"))
    return [
        Node(package="test_adapters", executable="fake_camera", name=mount.replace("/", "_"), parameters=[parameters],
             output="screen", remappings=[("~/depth/image_rect_raw", f"{mount}/depth"),
                                          ("~/depth/camera_info", f"{mount}/camera_info")]),
        Node(package="test_adapters", executable="enable", name=mount.replace("/", "_") + "_enable", output="screen",
             remappings=[("set_enabled", f"{mount}/set_enabled")])]


def generate_launch_description():
    return LaunchDescription([DeclareLaunchArgument("mount"), DeclareLaunchArgument("parameters"),
                              OpaqueFunction(function=start)])
