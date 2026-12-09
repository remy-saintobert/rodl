"""Camera interface over a camera of Gazebo: the bridge, the service added."""
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, OpaqueFunction
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def start(context):
    mount, parameters, time = (LaunchConfiguration(k).perform(context) for k in ("mount", "parameters", "use_sim_time"))
    name = mount.replace("/", "_")
    return [
        Node(package="ros_gz_bridge", executable="parameter_bridge", name=name, output="screen",
             parameters=[parameters, {"use_sim_time": time == "true"}]),
        Node(package="test_adapters", executable="enable", name=name + "_enable", output="screen",
             remappings=[("set_enabled", f"{mount}/set_enabled")])]


def generate_launch_description():
    return LaunchDescription([DeclareLaunchArgument("mount"), DeclareLaunchArgument("parameters"),
                              DeclareLaunchArgument("use_sim_time"),
                              OpaqueFunction(function=start)])
