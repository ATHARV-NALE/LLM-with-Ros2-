# =============================================================================
#  Ground_robot — LLM-Driven Mission Planner for TurtleBot3
#  Dockerfile  |  Ubuntu 22.04 + ROS 2 Humble + Gazebo Classic 11 + Nav2
# =============================================================================
FROM osrf/ros:humble-desktop-full

LABEL maintainer="epic-Atharv"
LABEL description="LLM-driven TurtleBot3 mission planner – ROS 2 Humble simulation"

# Avoid interactive prompts during build
ENV DEBIAN_FRONTEND=noninteractive

# ---------- 1. System dependencies -------------------------------------------
RUN apt-get update && apt-get install -y --no-install-recommends \
    python3-pip \
    python3-colcon-common-extensions \
    python3-rosdep \
    ros-humble-gazebo-ros-pkgs \
    ros-humble-gazebo-ros2-control \
    ros-humble-navigation2 \
    ros-humble-nav2-bringup \
    ros-humble-turtlebot3 \
    ros-humble-turtlebot3-msgs \
    ros-humble-turtlebot3-gazebo \
    ros-humble-turtlebot3-navigation2 \
    ros-humble-turtlebot3-simulations \
    ros-humble-turtlebot3-teleop \
    ros-humble-rviz2 \
    ros-humble-xacro \
    ros-humble-joint-state-publisher \
    ros-humble-robot-state-publisher \
    gazebo \
    xterm \
    mesa-utils \
    libgl1-mesa-dri \
    libgl1-mesa-glx \
    x11-utils \
    curl \
    git \
    vim \
    && rm -rf /var/lib/apt/lists/*

# ---------- 2. Python dependencies -------------------------------------------
RUN pip3 install --no-cache-dir \
    requests \
    jsonschema

# ---------- 3. TurtleBot3 environment ----------------------------------------
ENV TURTLEBOT3_MODEL=burger
ENV GAZEBO_MODEL_PATH=/opt/ros/humble/share/turtlebot3_gazebo/models:${GAZEBO_MODEL_PATH}
ENV ROS_DOMAIN_ID=30

# ---------- 4. Copy workspace & build ----------------------------------------
WORKDIR /ros2_ws
COPY src/ /ros2_ws/src/

# Build the workspace (only the mission_planner package; TB3 pkgs come from apt)
RUN /bin/bash -c "source /opt/ros/humble/setup.bash && \
    cd /ros2_ws && \
    colcon build --packages-select mission_planner --symlink-install"

# ---------- 5. Copy .env (API key) and entrypoint ----------------------------
COPY .env /ros2_ws/.env
COPY entrypoint.sh /ros2_ws/entrypoint.sh
RUN chmod +x /ros2_ws/entrypoint.sh

# ---------- 6. Set up shell environment --------------------------------------
RUN echo 'source /opt/ros/humble/setup.bash' >> /root/.bashrc && \
    echo 'source /ros2_ws/install/setup.bash' >> /root/.bashrc && \
    echo 'export TURTLEBOT3_MODEL=burger' >> /root/.bashrc && \
    echo 'export GAZEBO_MODEL_PATH=/opt/ros/humble/share/turtlebot3_gazebo/models:${GAZEBO_MODEL_PATH}' >> /root/.bashrc && \
    echo 'export ROS_DOMAIN_ID=30' >> /root/.bashrc

ENTRYPOINT ["/ros2_ws/entrypoint.sh"]
CMD ["bash"]
