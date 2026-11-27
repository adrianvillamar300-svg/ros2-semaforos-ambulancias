from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    neighbors = {'INT_1': 'INT_2', 'INT_2': 'INT_3', 'INT_3': ''}
    nodes = [
        DeclareLaunchArgument('gui', default_value='true',
                              description='Abrir el visualizador 3D'),
        DeclareLaunchArgument('theme', default_value='night',
                              description='night o day'),
    ]
    for i, (iid, neighbor) in enumerate(neighbors.items(), start=1):
        nodes.append(Node(
            package='traffic_control',
            executable='vision_node',
            name=f'vision_{i}',
            parameters=[{'intersection_id': iid}],
            output='screen'))
        nodes.append(Node(
            package='traffic_control',
            executable='traffic_light_controller',
            name=f'controller_{i}',
            parameters=[{'intersection_id': iid, 'neighbor_id': neighbor}],
            output='screen'))
        nodes.append(Node(
            package='traffic_control',
            executable='emergency_action_server',
            name=f'emergency_{i}',
            parameters=[{'intersection_id': iid}],
            output='screen'))
    nodes.append(Node(
        package='traffic_control',
        executable='corridor_visualizer',
        name='corridor_visualizer',
        parameters=[{'theme': LaunchConfiguration('theme')}],
        condition=IfCondition(LaunchConfiguration('gui')),
        output='screen'))
    return LaunchDescription(nodes)
