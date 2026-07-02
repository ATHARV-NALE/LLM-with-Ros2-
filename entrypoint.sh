#!/bin/bash
# =============================================================================
#  Entrypoint for Ground_robot Docker container
#  Sources ROS 2 Humble + workspace overlay and loads API key from .env
# =============================================================================
set -e

# Source ROS 2 base install
source /opt/ros/humble/setup.bash

# Source workspace overlay
if [ -f /ros2_ws/install/setup.bash ]; then
    source /ros2_ws/install/setup.bash
fi

# Export environment variables from .env file if it exists
if [ -f /ros2_ws/.env ]; then
    set -a
    source /ros2_ws/.env
    set +a
fi

# TurtleBot3 environment
export TURTLEBOT3_MODEL=${TURTLEBOT3_MODEL:-burger}
export GAZEBO_MODEL_PATH=/opt/ros/humble/share/turtlebot3_gazebo/models:${GAZEBO_MODEL_PATH:-}
export ROS_DOMAIN_ID=${ROS_DOMAIN_ID:-30}

exec "$@"
