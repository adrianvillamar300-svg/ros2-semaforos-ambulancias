import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.conditions import IfCondition, UnlessCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    default_params = os.path.join(
        get_package_share_directory('traffic_control'), 'config', 'params.yaml')
    params_file = LaunchConfiguration('params_file')
    real_vision = LaunchConfiguration('real_vision')

    neighbors = {'INT_1': 'INT_2', 'INT_2': 'INT_3', 'INT_3': ''}
    nodes = [
        DeclareLaunchArgument('gui', default_value='true',
                              description='Abrir el visualizador 3D'),
        DeclareLaunchArgument('theme', default_value='night',
                              description='night o day'),
        DeclareLaunchArgument('params_file', default_value=default_params,
                              description='YAML con los parametros de todos los nodos'),
        DeclareLaunchArgument('metrics', default_value='true',
                              description='Lanzar el nodo de metricas de la ambulancia'),
        DeclareLaunchArgument('real_vision', default_value='false',
                              description='true: INT_1 cuenta vehiculos de un video con OpenCV'),
        DeclareLaunchArgument('video_path', default_value='',
                              description='Video para real_vision (vacio = camara 0)'),
    ]
    for i, (iid, neighbor) in enumerate(neighbors.items(), start=1):
        # el YAML va primero; lo que sigue (ids) tiene prioridad
        vision_params = [params_file, {'intersection_id': iid}]
        if i == 1:
            nodes.append(Node(
                package='traffic_control', executable='vision_node',
                name='vision_1', parameters=vision_params, output='screen',
                condition=UnlessCondition(real_vision)))
            nodes.append(Node(
                package='traffic_control', executable='opencv_vision_node',
                name='vision_1', output='screen', condition=IfCondition(real_vision),
                parameters=vision_params + [{'video_path': LaunchConfiguration('video_path')}]))
        else:
            nodes.append(Node(
                package='traffic_control', executable='vision_node',
                name=f'vision_{i}', parameters=vision_params, output='screen'))
        nodes.append(Node(
            package='traffic_control',
            executable='traffic_light_controller',
            name=f'controller_{i}',
            parameters=[params_file, {'intersection_id': iid, 'neighbor_id': neighbor}],
            output='screen'))
        nodes.append(Node(
            package='traffic_control',
            executable='emergency_action_server',
            name=f'emergency_{i}',
            parameters=[params_file, {'intersection_id': iid}],
            output='screen'))
    nodes.append(Node(
        package='traffic_control',
        executable='metrics_node',
        name='metrics_node',
        parameters=[params_file],
        condition=IfCondition(LaunchConfiguration('metrics')),
        output='screen'))
    nodes.append(Node(
        package='traffic_control',
        executable='corridor_visualizer',
        name='corridor_visualizer',
        parameters=[{'theme': LaunchConfiguration('theme')}],
        condition=IfCondition(LaunchConfiguration('gui')),
        output='screen'))
    return LaunchDescription(nodes)
