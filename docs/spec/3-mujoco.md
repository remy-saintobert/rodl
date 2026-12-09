# MuJoCo in RODL: proposal, not in version 1

Status: proposed, nothing was run; only compared with the MJCF schema of MuJoCo 3.3.0. Taken out of the [source format](1-source-format.md) (its section 6 applies, with `mjcf` in the place of `sdf`) until a generator writes it and MuJoCo runs it. Adding it changes no valid file.

The profile has `engine: mujoco`; the bundle holds `robot.xml`, the `model` of `simulator`. A driver has a fourth block, `mujoco`; a profile that chooses a driver with simulator blocks, but none for its own `engine`, is an error.

| `simulation.mujoco` of a component | Meaning |
| :--- | :--- |
| `links`, `joints` | map name → `mjcf` |
| `collisions`, `visuals` | map `<link>/<name>` → `mjcf` |
| `sections` | `asset`, `default`, `contact`, `equality`, `tendon`, `deformable`, `extension`, `custom` → `mjcf`, joined over the mounts |

| `mujoco` of a driver | Meaning |
| :--- | :--- |
| `cameras` | map name → `at`, `origin`, `mjcf` |
| `sensors` | map name → `type` (of MJCF), `at` or `joint` or neither, `origin`, `mjcf` |
| `actuators` | map name → `type`, `joint` or none, `mjcf` |
| `plugins` | map name → `plugin`, `parameters` |

- `simulator.mjcf` of a profile: `option`, `compiler`, `size`, `visual`, `statistic`.
- A frame used is a site, a link a body. The keyframe comes from `initial`.
- In `mjcf`, a scalar is an attribute, a list of numbers an attribute of numbers separated by spaces, a map a child element; `@key` is an attribute. It takes the references and expressions of free content.
- A camera looks along −z, y up: `rpy: ["${pi}", 0, 0]` from an optical frame.
- References: `geom1` `${collision:}`; `body1` `${link:}`; `joint1` `${joint:}`; `site` `at` or `${frame:}`; `actuator`, `tendon`, `camera` `${prefix:}`.
- The inside of `mjcf` is validated by the MuJoCo compiler, when installed.

```yaml
# a component
simulation:
  mujoco: {collisions: {palm/shell: {mjcf: {friction: [0.9, 0.005, 0.0001]}}}}

# a driver of a camera
mujoco:
  cameras:
    depth:
      at: optical
      origin: {rpy: ["${pi}", 0, 0]}
      mjcf: {output: depth, resolution: ["${width}", "${height}"], fovy: "${degrees(2 * atan(tan(component.fov / 2) * height / width))}"}

# a driver of an IMU: two sensors; of a force sensor
mujoco: {sensors: {gyro: {type: gyro, at: camera_imu_frame}, accel: {type: accelerometer, at: camera_imu_frame}}}
mujoco: {sensors: {force: {type: force, at: tool_side}, torque: {type: torque, at: tool_side}}}
```
