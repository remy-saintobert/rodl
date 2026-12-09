from glob import glob
from setuptools import setup

n = "test_adapters"
setup(name=n, version="0.0.0", packages=[n], data_files=[
    ("share/ament_index/resource_index/packages", ["resource/" + n]), ("share/" + n, ["package.xml"]),
    ("share/" + n + "/launch", glob("launch/*.launch.py"))],
    entry_points={"console_scripts": ["fake_camera = test_adapters.nodes:fake_camera", "enable = test_adapters.nodes:enable"]})
