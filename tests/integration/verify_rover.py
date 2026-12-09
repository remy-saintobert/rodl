"""BND-24 to BND-29. Drive a started mobile base through ROS only: drive.py sim|mock [--ros-args ...]. Exit status 1 when something is wrong.

Knows the rover of the examples: its controller `drive`, its wheel radius, the wall of its world.
"""
import math, sys, time
import rclpy
import tf2_ros
from geometry_msgs.msg import TwistStamped
from nav_msgs.msg import Odometry
from rclpy.node import Node
from rclpy.parameter import Parameter
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Imu, JointState, LaserScan

sim = sys.argv[1] == "sim"
RADIUS, WHEELS = 0.08, ("base_left_wheel_joint", "base_right_wheel_joint")
failures = []
rclpy.init(args=sys.argv)
node = Node("drive_check", parameter_overrides=[Parameter("use_sim_time", value=sim)])
state, last, count = {}, {}, {}
node.create_subscription(JointState, "joint_states", lambda m: state.update(zip(m.name, m.position)), 10)
tf = tf2_ros.Buffer()
listener = tf2_ros.TransformListener(tf, node)
pub = node.create_publisher(TwistStamped, "drive/cmd_vel", 10)


def check(ok, text):
    print("ok    " if ok else "FAILED", text)
    if not ok:
        failures.append(text)


def subscribe(topic, kind):
    def got(m):
        last[topic] = m
        count[topic] = count.get(topic, 0) + 1
    node.create_subscription(kind, topic, got, qos_profile_sensor_data if kind is not Odometry else 10)


def spin(seconds, vx=None, wz=0.0):
    end = time.time() + seconds
    while time.time() < end:
        if vx is not None:
            m = TwistStamped()
            m.header.stamp = node.get_clock().now().to_msg()
            m.twist.linear.x, m.twist.angular.z = vx, wz
            pub.publish(m)
        for _ in range(5):
            rclpy.spin_once(node, timeout_sec=0.01)


def odom():
    p = last["drive/odom"].pose.pose
    q = p.orientation
    return p.position.x, p.position.y, math.atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y**2 + q.z**2))


subscribe("drive/odom", Odometry)
if sim:
    subscribe("lidar/scan", LaserScan)
    subscribe("imu/imu", Imu)
spin(3)
check("drive/odom" in last, "odometry received")
if failures:
    sys.exit(1)
x0, y0, a0 = odom()
w0 = [state.get(j, 0.0) for j in WHEELS]
spin(3, 0.2)
spin(1.5, 0.0)
x1, y1, a1 = odom()
d = math.hypot(x1 - x0, y1 - y0)
check(0.5 < d < 0.7 and abs(a1 - a0) < 0.05, f"forward: {d:.3f} m, turned {a1 - a0:.3f} rad (0.2 m/s for 3 s)")
turned = [state.get(j, 0.0) - w for j, w in zip(WHEELS, w0)]
check(all(abs(t * RADIUS - d) < 0.03 for t in turned), f"wheels turned {[round(t, 2) for t in turned]} rad, {d / RADIUS:.2f} expected")
spin(2, 0.0, 0.5)
spin(1.5, 0.0)
x2, y2, a2 = odom()
check(0.8 < a2 - a1 < 1.2 and math.hypot(x2 - x1, y2 - y1) < 0.05, f"turn: {a2 - a1:.3f} rad, moved {math.hypot(x2 - x1, y2 - y1):.3f} m (0.5 rad/s for 2 s)")
try:
    t = tf.lookup_transform("odom", "base_footprint", rclpy.time.Time()).transform
    check(abs(t.translation.x - x2) < 0.02 and abs(t.translation.y - y2) < 0.02, f"TF odom -> base_footprint at ({t.translation.x:.3f}, {t.translation.y:.3f})")
except tf2_ros.TransformException as e:
    check(False, f"TF odom -> base_footprint: {e}")
for frame in ("base_chassis", "lidar_scan", "imu_body"):
    check(tf.can_transform("odom", frame, rclpy.time.Time()), f"TF odom -> {frame}")
if sim:
    count.clear()
    start = time.time()
    spin(3)
    seconds = time.time() - start
    for topic in ("lidar/scan", "imu/imu"):
        m = last.get(topic)
        check(m is not None and count.get(topic), f"{topic}: frame {m.header.frame_id if m else None}, {count.get(topic, 0) / seconds:.0f} Hz")
    if "lidar/scan" in last:
        m = last["lidar/scan"]
        print(f"       scan: {len(m.ranges)} rays, {m.angle_min:.3f} to {m.angle_max:.3f}, range {m.range_min} to {m.range_max}")
        check(m.header.frame_id == "lidar_scan", "scan frame_id is lidar_scan")
        x, y, a = odom()     # the ray along +x of the world meets the wall, whose face is at x = 2.95
        i = round((-a - m.angle_min) / m.angle_increment)
        expected = 2.95 - (x + 0.1 * math.cos(a))
        check(abs(m.ranges[i] - expected) < 0.05, f"wall at {m.ranges[i]:.3f} m along x, {expected:.3f} expected from odometry")
    if "imu/imu" in last:
        m = last["imu/imu"]
        a = m.linear_acceleration
        check(m.header.frame_id == "imu_body" and abs(a.z - 9.8) < 0.3 and abs(a.x) < 0.3 and abs(a.y) < 0.3,
              f"imu: frame {m.header.frame_id}, acceleration {a.x:.2f} {a.y:.2f} {a.z:.2f} (upright: 0 0 9.8)")
print("FAILURES:" if failures else "all ok", *failures)
sys.exit(bool(failures))
