"""The fields of a driver set and of what it holds, of a profile and of a deployment (DRV-1, DRV-3, DRV-4, DRV-10,
PRF-1, PRF-2, PRF-7, PRF-10, FMT-6, FMT-18, GZ-5, GZ-6).

Read by `check` and `check_required` of `rodl.description.fields`.
"""
from __future__ import annotations

from ..description.fields import FLAG, FREE, NAME, NUMBER, ORIGIN, TEXT, Choice, Named, Names, Thing

PROCESS = Thing("a process", {"name": TEXT, "parameters": FREE}, required=("name",), structure=("name",))
INTERFACES = Thing("a sensor or a GPIO", {"command": FREE, "state": FREE, "parameters": FREE})
HARDWARE = Thing("a hardware", {
    "plugin": TEXT, "type": Choice(("system", "sensor", "actuator")), "parameters": FREE, "joints": Names(),
    "sensors": Named(INTERFACES, keys="text"), "gpios": Named(INTERFACES, keys="text"),
}, required=("plugin",), structure=("plugin", "type"))
SENSOR = Thing("a sensor", {"type": TEXT, "at": NAME, "joint": NAME, "origin": ORIGIN, "topic": TEXT, "sdf": FREE},
               required=("type",), structure=("type", "at", "joint"))
PLUGIN = Thing("a plugin", {"filename": TEXT, "class": TEXT, "parameters": FREE}, required=("filename", "class"))
GAZEBO = Thing("a gazebo block", {"sensors": Named(SENSOR), "plugins": Named(PLUGIN)})
SIMULATOR = Thing("a simulator", {
    "engine": Choice(("gazebo",)), "step": NUMBER, "solver": TEXT, "fixed_base": FLAG, "plugins": Named(PLUGIN),
    "sdf": FREE,
}, required=("engine",))
BLOCKS = {"process": PROCESS, "ros2_control": Named(HARDWARE), "gazebo": GAZEBO}
DRIVER = Thing("a driver", BLOCKS, some=True)
CONTROLLER = Thing("a controller", {"type": TEXT, "parameters": FREE}, required=("type",))
DRIVER_SET = Thing("a driver set", {
    "description": TEXT, "component": TEXT, "parameters": FREE, "drivers": Named(DRIVER),
    "controllers": Named(CONTROLLER),
}, required=("component",))

CHOICE = Thing("a choice of driver", {"driver": TEXT, "parameters": FREE, **BLOCKS})
CONTROLLER_CHOICE = Thing("a choice of controller", {"controller": TEXT, "mount": TEXT, "type": TEXT,
                                                     "parameters": FREE})
CHOICES = {"drivers": Named(CHOICE, keys="path"), "controllers": Named(CONTROLLER_CHOICE)}
PROFILE = Thing("a profile", {
    "description": TEXT, "extends": TEXT, "assembly": TEXT, **CHOICES, "controller_manager": FREE,
    "simulator": SIMULATOR, "initial": FREE,
}, required=("assembly",))
DEPLOYMENT = Thing("a deployment", {"description": TEXT, "instance": TEXT, "profile": TEXT, **CHOICES},
                   required=("instance", "profile"))
