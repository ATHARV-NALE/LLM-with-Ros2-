cmake_minimum_required(VERSION 3.8)
project(mission_planner)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

# Find ROS2 packages
find_package(ament_cmake REQUIRED)
find_package(rosidl_default_generators REQUIRED)
find_package(builtin_interfaces REQUIRED)

# 1. Generate the custom service (PlanMission.srv)
rosidl_generate_interfaces(${PROJECT_NAME}
  "srv/PlanMission.srv"
  DEPENDENCIES builtin_interfaces
)

# 2. Install the Python node executable
# We use RENAME so the user can run: ros2 run mission_planner llm_node
install(PROGRAMS
  src/llm_node.py
  src/validator_node.py
  src/executor_node.py
  src/mission_cli.py
  DESTINATION lib/${PROJECT_NAME}
)

# 3. Install the schemas folder so the node can read mission_schema.json
install(DIRECTORY
  schemas
  DESTINATION share/${PROJECT_NAME}
)

# 4. Install launch files
install(DIRECTORY
  launch
  DESTINATION share/${PROJECT_NAME}
)

ament_package()