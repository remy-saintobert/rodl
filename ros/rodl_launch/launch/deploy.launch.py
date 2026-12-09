"""Start a robot from a bundle and a platform file."""
import dataclasses
import json
import os
import tempfile

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, GroupAction, IncludeLaunchDescription, OpaqueFunction, RegisterEventHandler
from launch.event_handlers import OnShutdown
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node, PushRosNamespace, SetRemap

from rodl_launch.plan import PlanError, plan, read_platform, write


def _start(context):
    value = {k: LaunchConfiguration(k).perform(context)
             for k in ("bundle", "deployment", "platform", "inactive", "gui", "dry_run", "namespace")}
    inactive = tuple(n for n in value["inactive"].split(",") if n)
    work = tempfile.TemporaryDirectory(prefix="rodl_launch_")
    try:
        pl = plan(value["bundle"], value["deployment"], read_platform(value["platform"]),
                  work.name, inactive, value["gui"] == "true", namespace=value["namespace"])
    except PlanError as e:
        work.cleanup()
        raise RuntimeError(str(e)) from e
    if value["dry_run"] == "true":
        print(json.dumps(dataclasses.asdict(pl), indent=2))
        work.cleanup()
        return []
    write(pl)
    actions = []
    tf = [("/tf", "tf"), ("/tf_static", "tf_static")]
    for p in pl.processes:
        if p.launch:
            path = os.path.join(get_package_share_directory(p.package), "launch", p.executable)
            include = IncludeLaunchDescription(
                PythonLaunchDescriptionSource(path), launch_arguments=[a.split(":=", 1) for a in p.arguments])
            if p.namespace:
                include = GroupAction([PushRosNamespace(p.namespace), *(SetRemap(a, b) for a, b in tf), include])
            actions.append(include)
        elif p.package:
            extra = {"name": p.node} if p.node else {}
            if p.namespace:
                extra.update(namespace=p.namespace, remappings=tf)
            actions.append(Node(package=p.package, executable=p.executable, arguments=p.arguments,
                                parameters=p.parameters, output="screen", **extra))
        else:
            extra = {}
            if p.name == "simulator":
                configured = [os.environ.get(key) for key in ("GZ_SIM_SYSTEM_PLUGIN_PATH", "LD_LIBRARY_PATH")]
                extra["additional_env"] = {"GZ_SIM_SYSTEM_PLUGIN_PATH": os.pathsep.join(filter(None, configured))}
            actions.append(ExecuteProcess(cmd=[p.executable, *p.arguments], output="screen", **extra))
    cleanup = OpaqueFunction(function=lambda context: work.cleanup())
    actions.append(RegisterEventHandler(OnShutdown(on_shutdown=[cleanup])))
    return actions


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument("bundle"),
        DeclareLaunchArgument("deployment"),
        DeclareLaunchArgument("platform"),
        DeclareLaunchArgument("inactive", default_value=""),
        DeclareLaunchArgument("gui", default_value="false"),
        DeclareLaunchArgument("dry_run", default_value="false"),
        DeclareLaunchArgument("namespace", default_value=""),
        OpaqueFunction(function=_start),
    ])
