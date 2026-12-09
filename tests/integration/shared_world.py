"""BND-26 to BND-29. Start two independently namespaced plans in one Gazebo world."""
import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from contextlib import ExitStack
from pathlib import Path

from rodl_launch.plan import plan, read_platform, write

bundle, platform_file = sys.argv[1:]
platform = read_platform(platform_file)
first = None
commands = {}
for i, namespace in enumerate(("/r1", "/r2")):
    context = {**platform, "pose": [0, i * 3, 0, 0, 0, 0]}
    work = Path.cwd() / namespace[1:]
    current = plan(bundle, "cell_07_gazebo", context, work, namespace=namespace)
    write(current)
    world_file = work / "world.sdf"
    world = ET.parse(world_file)
    include = world.find("world/include")
    ET.SubElement(include, "name").text = namespace[1:]
    if first is None:
        first = world
    else:
        first.find("world").append(include)
    for proc in current.processes:
        if proc.name in ("clock", "simulator"):
            if i == 0:
                commands[proc.name] = (["ros2", "run", proc.package, proc.executable, *proc.arguments]
                                       if proc.package else [proc.executable, *proc.arguments])
            continue
        command = ["ros2", "run", proc.package, proc.executable, *proc.arguments, "--ros-args",
                   "-r", f"__ns:={proc.namespace}", "-r", "/tf:=tf", "-r", "/tf_static:=tf_static"]
        if proc.node:
            command.extend(["-r", f"__node:={proc.node}"])
        for params in proc.parameters:
            command.extend(["--params-file", params])
        commands[f"{namespace[1:]}_{proc.name.replace('/', '_')}"] = command

first.write(Path.cwd() / "r1/world.sdf")
with ExitStack() as stack:
    for label, command in commands.items():
        log = stack.enter_context(open(label + ".log", "w"))
        proc = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT,
                                env={**os.environ, "GZ_SIM_SYSTEM_PLUGIN_PATH": os.environ.get("LD_LIBRARY_PATH", "")})
    sys.exit(proc.wait())
