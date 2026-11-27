cmake_minimum_required(VERSION 3.8)
project(traffic_interfaces)

find_package(ament_cmake REQUIRED)
find_package(rosidl_default_generators REQUIRED)

rosidl_generate_interfaces(${PROJECT_NAME}
  "msg/VehicleCount.msg"
  "msg/LightState.msg"
  "srv/NegotiateCycle.srv"
  "action/EmergencyPriority.action"
)

ament_package()
