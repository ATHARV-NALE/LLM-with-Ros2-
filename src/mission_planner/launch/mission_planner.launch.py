import os
from launch import LaunchDescription
from launch_ros.actions import Node

def generate_launch_description():
    return LaunchDescription([
        Node(
            package='mission_planner',
            executable='llm_node.py',
            name='llm_node',
            output='screen',
            parameters=[{'use_sim_time': True}]
        ),
        Node(
            package='mission_planner',
            executable='validator_node.py',
            name='validator_node',
            output='screen',
            parameters=[{'use_sim_time': True}]
        ),
        Node(
            package='mission_planner',
            executable='executor_node.py',
            name='executor_node',
            output='screen',
            parameters=[{'use_sim_time': True}]
        )
    ])
