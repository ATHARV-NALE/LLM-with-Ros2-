#!/bin/bash
# =============================================================================
#  run_demo.sh — One-script demo launcher
#  Launches Gazebo + Nav2 + Mission Planner + CLI in sequence
#  Usage: ./run_demo.sh [--headless]
# =============================================================================
set -e

# Colors
GREEN='\033[0;32m'
CYAN='\033[0;36m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo -e "${CYAN}"
echo "╔══════════════════════════════════════════════════════════════╗"
echo "║   🤖  Ground_robot — LLM Mission Planner Demo Launcher     ║"
echo "╚══════════════════════════════════════════════════════════════╝"
echo -e "${NC}"

# Ensure environment is set up
source /opt/ros/humble/setup.bash 2>/dev/null || true
source /ros2_ws/install/setup.bash 2>/dev/null || \
    source "$(dirname "$0")/install/setup.bash" 2>/dev/null || true

# Load .env file
if [ -f "$(dirname "$0")/.env" ]; then
    set -a
    source "$(dirname "$0")/.env"
    set +a
elif [ -f /ros2_ws/.env ]; then
    set -a
    source /ros2_ws/.env
    set +a
fi

export TURTLEBOT3_MODEL=${TURTLEBOT3_MODEL:-burger}
export GAZEBO_MODEL_PATH=/opt/ros/humble/share/turtlebot3_gazebo/models:${GAZEBO_MODEL_PATH:-}

# ---------- Step 1: Launch Gazebo Simulation ---------------------------------
echo -e "${GREEN}[1/4] Launching Gazebo TurtleBot3 empty world...${NC}"
ros2 launch turtlebot3_gazebo empty_world.launch.py &
GAZEBO_PID=$!
sleep 10  # Wait for Gazebo to initialise

# ---------- Step 2: Launch Navigation2 (Nav2) --------------------------------
echo -e "${GREEN}[2/4] Launching Nav2 (navigation stack)...${NC}"
ros2 launch turtlebot3_navigation2 navigation2.launch.py use_sim_time:=True map:=/opt/ros/humble/share/turtlebot3_navigation2/map/map.yaml &
NAV2_PID=$!
sleep 15  # Wait for Nav2 to come up

# ---------- Step 3: Launch Mission Planner Nodes ------------------------------
echo -e "${GREEN}[3/4] Launching mission planner nodes (LLM + Validator + Executor)...${NC}"
ros2 launch mission_planner mission_planner.launch.py &
PLANNER_PID=$!
sleep 5

# ---------- Step 4: Launch the Mission CLI ------------------------------------
echo -e "${GREEN}[4/4] Starting Mission CLI...${NC}"
echo -e "${YELLOW}"
echo "══════════════════════════════════════════════════════════════"
echo "  The CLI is now ready.  Try one of these example prompts:"
echo ""
echo "  • \"patrol the perimeter once\"" 
echo "  • \"go to x=2.0 y=2.0 then wait 5 seconds and return\"" 
echo "  • \"navigate the inspection route at 0.3 m/s\""
echo "══════════════════════════════════════════════════════════════"
echo -e "${NC}"

ros2 run mission_planner mission_cli.py

# Cleanup on exit
echo -e "\n${CYAN}Shutting down...${NC}"
kill $PLANNER_PID 2>/dev/null
kill $NAV2_PID 2>/dev/null
kill $GAZEBO_PID 2>/dev/null
wait
echo -e "${GREEN}Done.${NC}"
