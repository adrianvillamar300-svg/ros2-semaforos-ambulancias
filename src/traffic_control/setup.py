from glob import glob
import os

from setuptools import find_packages, setup

package_name = 'traffic_control'

setup(
    name=package_name,
    version='0.3.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'launch'), glob('launch/*.launch.py')),
        (os.path.join('share', package_name, 'config'), glob('config/*.yaml')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Grupo 3',
    maintainer_email='grupo3@todo.todo',
    description='Control semaforico inteligente con prioridad para ambulancias',
    license='Apache-2.0',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'vision_node = traffic_control.vision_node:main',
            'traffic_light_controller = traffic_control.traffic_light_controller:main',
            'emergency_action_server = traffic_control.emergency_action_server:main',
            'ambulance_client = traffic_control.ambulance_client:main',
            'corridor_visualizer = traffic_control.corridor_visualizer:main',
            'metrics_node = traffic_control.metrics_node:main',
            'opencv_vision_node = traffic_control.opencv_vision_node:main',
        ],
    },
)
