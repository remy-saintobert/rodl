"""The generated ament package, including path resolution at configuration (BND-21 to BND-23, BND-31)."""
from collections.abc import Iterable


def package_files(name: str, packages: Iterable[str] = ()) -> dict[str, bytes]:
    """`package.xml` and `CMakeLists.txt`; `packages` are the ROS packages whose files the bundle refers to."""
    packages = sorted(packages)
    depends = "".join(f"  <depend>{p}</depend>\n" for p in packages)
    package = f"""<?xml version="1.0"?>
<package format="3">
  <name>{name}</name>
  <version>0.0.0</version>
  <description>Generated robot description bundle</description>
  <maintainer email="unspecified@example.invalid">Unspecified</maintainer>
  <license>Unspecified</license>
  <buildtool_depend>ament_cmake</buildtool_depend>
{depends}  <export><build_type>ament_cmake</build_type></export>
</package>
"""
    found = "".join(_FIND.replace("@DEPENDENCY@", p) for p in packages)
    cmake = _CMAKE.replace("@PACKAGE@", name).replace("@PACKAGES@\n", found)
    return {"package.xml": package.encode(), "CMakeLists.txt": cmake.encode()}


_FIND = """ament_index_has_resource(prefix packages @DEPENDENCY@)
if(NOT prefix)
  message(FATAL_ERROR "package '@DEPENDENCY@' is required by this bundle: install it and source its setup.bash")
endif()
list(APPEND uris "package://@DEPENDENCY@/")
list(APPEND shares "${prefix}/share/@DEPENDENCY@/")
"""


_CMAKE = """cmake_minimum_required(VERSION 3.17)
project(@PACKAGE@ NONE)
find_package(ament_cmake REQUIRED)

install(FILES manifest.yaml DESTINATION share/${PROJECT_NAME})
foreach(dir meshes files instances)
  if(IS_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}/${dir}")
    install(DIRECTORY "${dir}" DESTINATION share/${PROJECT_NAME})
  endif()
endforeach()

set(uris "package://${PROJECT_NAME}/")
set(shares "${CMAKE_INSTALL_PREFIX}/share/${PROJECT_NAME}/")
@PACKAGES@
file(GLOB_RECURSE paths CONFIGURE_DEPENDS RELATIVE "${CMAKE_CURRENT_SOURCE_DIR}" deployments/*)
foreach(path IN LISTS paths)
  set(source "${CMAKE_CURRENT_SOURCE_DIR}/${path}")
  set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${source}")
  file(READ "${source}" content)
  if(path MATCHES "[.]urdf$")
    set(result "")
    string(FIND "${content}" "<ros2_control " start)
    while(NOT start EQUAL -1)
      string(SUBSTRING "${content}" 0 ${start} head)
      string(SUBSTRING "${content}" ${start} -1 tail)
      string(FIND "${tail}" "</ros2_control>" end)
      math(EXPR end "${end} + 15")
      string(SUBSTRING "${tail}" 0 ${end} block)
      string(SUBSTRING "${tail}" ${end} -1 content)
      foreach(uri share IN ZIP_LISTS uris shares)
        string(REPLACE "${uri}" "${share}" block "${block}")
      endforeach()
      string(APPEND result "${head}${block}")
      string(FIND "${content}" "<ros2_control " start)
    endwhile()
    set(content "${result}${content}")
  else()
    foreach(uri share IN ZIP_LISTS uris shares)
      string(REPLACE "${uri}" "${share}" content "${content}")
    endforeach()
  endif()
  get_filename_component(dir "${path}" DIRECTORY)
  set(resolved "${CMAKE_CURRENT_BINARY_DIR}/resolved/${path}")
  file(WRITE "${resolved}" "${content}")
  install(FILES "${resolved}" DESTINATION "share/${PROJECT_NAME}/${dir}")
endforeach()
ament_package()
"""
