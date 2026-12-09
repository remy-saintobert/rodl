# Migration of the RealSense D435i

First run of the skill `migrate-robot`, 2026-12-04. The migrating agent could not write this file; its report is saved here by the caller. Reviewed with `review-migration` and fixed the same day: the colour profile made to agree with its field of view, comments and report corrected, extracts and comparison run again.

## The user's answers

Given by the caller of the migration: the ways to run are real hardware and Gazebo; the vendor's names are kept (the driver stamps its data with them); the process of the real driver is named `realsense2_camera`.

## Sources

- `realsense2_description` 4.59.1 (Jazzy): `urdf/test_d435i_camera.urdf.xacro` (one argument, `use_nominal_extrinsics`, default false): `source.urdf` (defaults: `camera_bottom_screw_frame` and `camera_link` only), `source_nominal.urdf` (`use_nominal_extrinsics:=true`: twelve frames more); `_d435i.urdf.xacro`, `_d435.urdf.xacro`, `_d435i_imu_modules.urdf.xacro`, `_usb_plug.urdf.xacro`, `_materials.urdf.xacro`, `launch/view_model.launch.py`. A wrapper of the work folder, `plug.urdf.xacro` (`source_plug.urdf`), calls the macro with `add_plug="true"`, which the top-level file does not declare.
- `realsense2_camera` 4.59.1: `launch/rs_launch.py` (parameters and defaults), `config/global_settings.yaml`. Read and not used: `rs_multi_camera_launch.py`, `rs_multi_camera_launch_sync.py` (several cameras: one mount each), `rs_intra_process_demo_launch.py` (a demo).
- Extracts, with `--root camera_bottom_screw_frame` (the vendor's `base_link` is its test file's): `extract.yaml`, `extract_nominal.yaml`, `extract_plug.yaml`.

## Result

- `registry/realsense.rodl.yaml`: component `realsense_d435i@1.0.0` (`root: camera_bottom_screw_frame`, a frame on `camera_link` at the negated origin of the source's `camera_link_joint`; the vendor's `base_link` and `camera_joint` are those of its test file, the cut; the twelve nominal frames); driver set `realsense2_camera@4.59.1`: parameters `serial_no`, depth and color width, height and rate; `real`, the process `realsense2_camera` (`camera_name: camera`, `tf_prefix: ${prefix:}`, `publish_tf: false`, the stream profiles from the set parameters); `gazebo`, a depth and a color sensor at the optical frames, and a `gz_bridge` process.
- No name changed. `rodl check`: no error; one warning, `sdf.not-validated` (no SDFormat in the image): the Gazebo SDF was not validated.

## Last comparison

`compare_urdf.py`, `names.yaml` empty, `--package-path out`, against `instances/realsense_check.urdf`:

- `source_nominal.urdf`: only `info:` lines (the vendor's `base_link` and `camera_joint`, the frames' fixed joints named by RODL); exit 0.
- `source.urdf` (no argument): the twelve nominal frames (`camera_depth_frame` ... `camera_gyro_optical_frame`) only in the generated URDF: the component holds them, the default expansion leaves them to the driver (choice 1). Exit 1 for these lines only.
- `source_plug.urdf`: `camera_usb_plug_link` only in the source: the plug, not migrated. Exit 1 for this line only.

## Choices to review

1. The nominal frames are in the component and the real driver does not publish TF (`publish_tf: false`): one publisher per frame; the real camera then uses the nominal extrinsics, not its calibrated ones.
2. One set for the real and the Gazebo drivers: no file gives the Gazebo driver, so it goes into the set whose parameters it shares, the resolution and rate (DRV-11), as the skill says.
3. Stream profiles 848×480 at 30 fps (depth) and 1280×720 at 30 fps (colour): no file gives them (`rs_launch.py`: `0,0,0`, the device's default). Both are 16:9, the aspect of the datasheet's fields of view.
4. Fields of view `${radians(87)}` (depth) and `${radians(69)}` (colour), for 16:9 profiles; depth clip 0.28 m (the minimum depth at 1280×720; less at 848×480, so the simulated camera sees less near) to 10 m: from the datasheet, component parameters.
5. The Gazebo topics are relative to the mount (`camera/depth/...`); the real driver's are `/camera/camera/...`.
6. The `gz_bridge` process follows `examples/registry`; no source holds it.
7. The real gyro and accelerometer use the vendor launch defaults (`enable_gyro: false`, `enable_accel: false`) and can be enabled in a profile. Infrared, point cloud and filters keep the driver's defaults. The Gazebo driver supplies colour and depth.
8. The simulated depth image is `32FC1` in metres; the real camera's is `16UC1` in millimetres: a consumer of both converts.
9. `usb_port_id` and `device_type` (`rs_launch.py`, default `''`) choose the device like `serial_no`; left at their defaults, not set parameters: a deployment adds them to the process if it needs them.

## Not migrated, reported

- `add_plug`: the USB plug link and joint, an accessory that could be a component of its own.
- `use_mesh:=false` (a box visual).
- `camera_imu_optical_frame`, published by the driver with `unite_imu_method`, in no vendor URDF.
- Not verified: how the driver binary builds the frame names it stamps its data with, read as `<tf_prefix><camera_name>_<stream>_frame`.
