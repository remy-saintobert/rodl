"""BND-24 to BND-29. Drive a started robot through ROS and check its joint, TF and sensor data.

This file knows the two robots of the examples; the launcher and the generator do not.
"""
import os
import sys, time
import numpy as np
import rclpy
import tf2_ros
from control_msgs.action import FollowJointTrajectory, ParallelGripperCommand
from rclpy.action import ActionClient
from rclpy.node import Node
from rclpy.parameter import Parameter
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import CameraInfo, Image, JointState
from trajectory_msgs.msg import JointTrajectoryPoint

UR = [f"arm_{j}_joint" for j in ("shoulder_pan", "shoulder_lift", "elbow", "wrist_1", "wrist_2", "wrist_3")]
KINDS = {  # controller, {joint: target}, sensors, gripper joint
    "cell": ("arm_trajectory", {"arm_shoulder": 0.4, "arm_elbow": 0.8},
             {"scene_camera/depth": Image, "scene_camera/camera_info": CameraInfo,
              "wrist_camera/depth": Image, "wrist_camera/camera_info": CameraInfo}, None),
    "rover_arm": ("arm_trajectory", {"arm_shoulder": 0.4, "arm_elbow": 0.8}, {}, None),   # the arm on the mobile base
    "ur": ("joint_trajectory_controller", dict(zip(UR, (0.5, -1.2, 1.0, -1.4, -1.5, 0.3))),
           {"wrist_camera/depth/image_rect_raw": Image, "wrist_camera/depth/camera_info": CameraInfo,
            "wrist_camera/color/image_raw": Image, "wrist_camera/color/camera_info": CameraInfo}, "gripper_robotiq_85_left_knuckle_joint"),
}
kind, sim = sys.argv[1], sys.argv[2] == "sim"
controller, target, sensors, finger = KINDS[kind]
failures = []
rclpy.init(args=sys.argv)
node = Node("verify", parameter_overrides=[Parameter("use_sim_time", value=sim)])
state, last, count = {}, {}, {}
node.create_subscription(JointState, "joint_states", lambda m: state.update(zip(m.name, m.position)), 10)
other = os.environ.get("RODL_OBSERVE_ROBOT")
observations = []
if other:
    def observe(message):
        joints = dict(zip(message.name, message.position))
        if all(joint in joints for joint in target):
            observations.append([joints[joint] for joint in target])
    node.create_subscription(JointState, f"{other}/joint_states", observe, 10)
tf = tf2_ros.Buffer()
listener = tf2_ros.TransformListener(tf, node)


def check(ok, text):
    print("ok    " if ok else "FAILED", text)
    if not ok:
        failures.append(text)


def subscribe(topic, kind_of):
    def got(m):
        last[topic] = m
        count[topic] = count.get(topic, 0) + 1
    node.create_subscription(kind_of, topic, got, qos_profile_sensor_data)


def spin(seconds):
    end = time.time() + seconds
    while time.time() < end:
        rclpy.spin_once(node, timeout_sec=0.05)


def act(kind_of, name, goal):
    """The result of an action that succeeded, else None."""
    client = ActionClient(node, kind_of, name)
    if not client.wait_for_server(timeout_sec=20):
        return None
    sent = client.send_goal_async(goal)
    rclpy.spin_until_future_complete(node, sent, timeout_sec=40)
    if not sent.result() or not sent.result().accepted:
        return None
    done = sent.result().get_result_async()
    rclpy.spin_until_future_complete(node, done, timeout_sec=40)
    return done.result().result if done.result() and done.result().status == 4 else None


if sim:
    for topic, kind_of in sensors.items():
        subscribe(topic, kind_of)
spin(3)
check(all(j in state for j in target), f"joint_states: {({j: round(state[j], 3) for j in target if j in state})}")
goal = FollowJointTrajectory.Goal()
goal.trajectory.joint_names = list(target)
point = JointTrajectoryPoint(positions=list(target.values()))
point.time_from_start.sec = 3
goal.trajectory.points = [point]
check(act(FollowJointTrajectory, f"{controller}/follow_joint_trajectory", goal), "trajectory")
spin(1)
error = max(abs(state.get(j, 9) - x) for j, x in target.items())
check(error < 1e-3, f"target reached, largest error {error:.1e} rad")
if other:
    check(len(observations) > 1 and np.max(np.ptp(observations, axis=0)) < 1e-3,
          f"{other} stayed at its initial position during the other robot's motion")
if finger:
    goal = ParallelGripperCommand.Goal()
    goal.command.name, goal.command.position = [finger], [0.5]
    result = act(ParallelGripperCommand, "robotiq_gripper_controller/gripper_cmd", goal)
    check(result and result.reached_goal, "gripper")
    spin(1.5)
    check(abs(state.get(finger, 9) - 0.5) < 0.01, f"finger at {state.get(finger)}")
if sim:
    count.clear()
    start = time.time()
    spin(5)
    seconds = time.time() - start
    for topic in sensors:
        m = last.get(topic)
        if m is None or not count.get(topic):
            check(False, f"{topic}: nothing received")
            continue
        known = tf.can_transform("arm_base_link", m.header.frame_id, rclpy.time.Time())
        text = f"{topic}: frame {m.header.frame_id}, {count[topic] / seconds:.0f} Hz"
        if isinstance(m, Image):
            text += f", {m.width}x{m.height} {m.encoding}"
            if m.encoding == "32FC1":
                depth = np.frombuffer(m.data, np.float32).reshape(m.height, m.width)
                text += f", centre {depth[m.height // 2, m.width // 2]:.4f} m"
        check(known, text)
    if kind == "cell" and "scene_camera/depth" in last:
        m = last["scene_camera/depth"]
        depth = np.frombuffer(m.data, np.float32).reshape(m.height, m.width)
        check(abs(depth[m.height // 2, m.width // 2] - 2.9375) < 0.01, "the wall is at 2.9375 m")
print("FAILURES:" if failures else "all ok", *failures)
sys.exit(bool(failures))
