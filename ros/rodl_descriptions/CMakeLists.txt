cmake_minimum_required(VERSION 3.8)
project(rodl_descriptions NONE)

find_package(ament_cmake REQUIRED)

# A registry read by `rodl --ament` (FMT-9): the share folder of a package that registers the resource rodl.
install(DIRECTORY registry/ DESTINATION share/${PROJECT_NAME})
ament_index_register_resource(rodl)

ament_package()
