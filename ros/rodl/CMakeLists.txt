cmake_minimum_required(VERSION 3.16)
project(rodl NONE)

find_package(ament_cmake REQUIRED)
find_package(ament_cmake_python REQUIRED)

# The repository root is the Python project (pyproject.toml); colcon installs the same sources.
set(ROOT "${CMAKE_CURRENT_SOURCE_DIR}/../..")
ament_python_install_package(${PROJECT_NAME} PACKAGE_DIR "${ROOT}/src/${PROJECT_NAME}")
install(PROGRAMS "${ROOT}/scripts/rodl" DESTINATION lib/${PROJECT_NAME})

if(BUILD_TESTING)
  find_package(ament_cmake_pytest REQUIRED)
  ament_add_pytest_test(unit "${ROOT}/tests/unit" TIMEOUT 180)
endif()

ament_package()
