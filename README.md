# Red de Control Semaforico Inteligente con Prioridad para Ambulancias

Proyecto 1 - Simulacion de Sistemas Roboticos (ESPOL).
Simulacion en ROS 2 de un corredor vial de 3 intersecciones que cuentan trafico,
negocian sus ciclos de semaforo y dan prioridad a ambulancias del ECU 911.

## Requisitos
- Ubuntu 24.04
- ROS 2 Jazzy (ros-jazzy-desktop)
- colcon (ros-dev-tools)

## Paquetes
- traffic_interfaces: mensaje VehicleCount, servicio NegotiateCycle, accion EmergencyPriority.
- traffic_control: nodos de vision, controlador de semaforo, servidor de accion y cliente ambulancia.

## Compilar
    git clone https://github.com/adrianvillamar300-svg/ros2-semaforos-ambulancias.git ~/traffic_ws
    cd ~/traffic_ws
    colcon build --symlink-install
    source install/setup.bash

## Ejecutar
Terminal 1 (corredor completo):

    ros2 launch traffic_control corridor.launch.py

Terminal 2 (ambulancia):

    ros2 run traffic_control ambulance_client

## Componentes ROS 2
| Concepto | Implementacion |
|---|---|
| Topicos | /vehicle_count (VehicleCount), /INT_X/priority_override |
| Servicios | /INT_X/negotiate_cycle (NegotiateCycle) |
| Parametros | medium_threshold, high_threshold, max_cycle_diff, max_duration |
| Acciones | /INT_X/emergency_priority (EmergencyPriority) con feedback |

## Parametros en vivo
    ros2 param set /vision_1 high_threshold 30
    ros2 param set /controller_2 max_cycle_diff 5
    ros2 param set /emergency_2 max_duration 90

## Integrantes
- Barcia Matías Fabricio Jacob
- Rodríguez Espinosa Débora Salomé
- Villamar Vitorino Adrián David

Grupo 3 - Simulación de Sistemas Robóticos, ESPOL.
