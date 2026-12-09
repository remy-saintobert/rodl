import rclpy
from rclpy.node import Node
from sensor_msgs.msg import CameraInfo, Image
from std_srvs.srv import SetBool


class FakeCamera(Node):
    """A vendor driver: its own topic names, its own parameters, no service."""

    def __init__(self):
        super().__init__("camera")
        for name, default in (("serial", ""), ("frame_id", "x"), ("width", 1), ("height", 1), ("config", "")):
            self.declare_parameter(name, default)
        if path := self.get_parameter("config").value:
            self.get_logger().info(f"config {path}: {open(path).read().strip()}")
        self.image = self.create_publisher(Image, "~/depth/image_rect_raw", 5)
        self.info = self.create_publisher(CameraInfo, "~/depth/camera_info", 5)
        self.create_timer(0.1, self.tick)

    def tick(self):
        v = {n: self.get_parameter(n).value for n in ("frame_id", "width", "height")}
        for pub, msg in ((self.image, Image()), (self.info, CameraInfo())):
            msg.header.stamp = self.get_clock().now().to_msg()
            msg.header.frame_id = v["frame_id"]
            msg.width, msg.height = v["width"], v["height"]
            if isinstance(msg, Image):
                msg.encoding, msg.step = "32FC1", 4 * msg.width
                msg.data = bytes(msg.step * msg.height)
            pub.publish(msg)


class Enable(Node):
    """The service no camera has."""

    def __init__(self):
        super().__init__("enable")
        self.create_service(SetBool, "set_enabled", self.call)

    def call(self, request, response):
        response.success, response.message = True, f"{self.get_name()} {request.data}"
        return response


def _run(cls):
    rclpy.init()
    rclpy.spin(cls())


def fake_camera():
    _run(FakeCamera)


def enable():
    _run(Enable)
