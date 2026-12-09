from setuptools import find_packages, setup

package_name = "rodl_launch"

setup(
    name=package_name,
    version="0.1.0",
    packages=find_packages(exclude=["test"]),
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/" + package_name]),
        ("share/" + package_name, ["package.xml"]),
        ("share/" + package_name + "/launch", ["launch/deploy.launch.py"]),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="none",
    maintainer_email="none@example.com",
    description="Launcher of a RODL bundle",
    license="Apache-2.0",
)
