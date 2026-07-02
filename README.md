# 🤖 Ground_robot — LLM-Driven Mission Planner for TurtleBot3

> A ROS 2 Humble system that converts natural-language prompts into structured
> mission plans via an LLM and executes them on a TurtleBot3 in Gazebo simulation.

![ROS 2 Humble](https://img.shields.io/badge/ROS%202-Humble-blue)
![Ubuntu 22.04](https://img.shields.io/badge/Ubuntu-22.04-orange)
![License: MIT](https://img.shields.io/badge/License-MIT-green)

---

## Table of Contents

1. [Overview](#overview)  
2. [Architecture](#architecture)  
3. [Prerequisites](#prerequisites)  
4. [Option A — Docker (Recommended)](#option-a--docker-recommended)  
5. [Option B — Native Install](#option-b--native-install)  
6. [Running the Demo](#running-the-demo)  
7. [Example Prompts](#example-prompts)  
8. [Project Structure](#project-structure)  
9. [Troubleshooting](#troubleshooting)  
10. [License](#license)  

---

## Overview

**Ground_robot** is an end-to-end pipeline that lets you tell a robot *what to
do* in plain English. An LLM (NVIDIA API — Qwen 3.5 122B) translates the
prompt into a JSON mission plan, a validator checks it against a schema, and an
executor drives a simulated TurtleBot3 through the waypoints using Nav2.

**Key capabilities:**

| Feature | Details |
|---|---|
| Natural-language → JSON | LLM converts free-form text to structured `goto/wait/rotate` actions |
| Schema validation | JSON Schema + safety rules (speed caps, action limit) |
| Autonomous execution | Nav2 `NavigateToPose` for `goto`, `cmd_vel` for `rotate`, timed waits |
| Interactive CLI | REPL-style terminal for sending prompts in real time |
| Retry & concurrency guards | Exponential back-off, threading lock against overlapping API calls |

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                         User (Terminal)                             │
│                      mission_cli.py                                │
│                   "patrol the perimeter"                           │
└──────────────────────────┬──────────────────────────────────────────┘
                           │  /plan_mission (ROS 2 Service)
                           ▼
┌─────────────────────────────────────────────────────────────────────┐
│                       llm_node.py                                  │
│    ┌────────────┐    ┌──────────────────────────┐                  │
│    │ System     │    │ NVIDIA API               │                  │
│    │ Prompt     │───▶│ Qwen 3.5-122B-A10B       │                  │
│    │ (schema +  │    │ /v1/chat/completions      │                  │
│    │  coords)   │    └──────────┬───────────────┘                  │
│    └────────────┘               │  JSON response                   │
│                                 ▼                                  │
│              Parse JSON  →  /raw_mission topic                     │
└──────────────────────────┬──────────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────────────┐
│                     validator_node.py                               │
│   mission_schema.json + safety rules (speed, action count)         │
│   Valid? ──▶ publish to /mission_proposal                          │
└──────────────────────────┬──────────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────────────┐
│                     executor_node.py                                │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐                         │
│  │  goto    │  │  rotate  │  │  wait    │                         │
│  │Nav2 Goal │  │ cmd_vel  │  │ sleep(n) │                         │
│  └──────────┘  └──────────┘  └──────────┘                         │
│                                                                     │
│                ┌───────────────────────┐                            │
│                │  Gazebo + TurtleBot3  │                            │
│                └───────────────────────┘                            │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Prerequisites

- **Docker** ≥ 20.10 (recommended) — OR —
- **Ubuntu 22.04** with ROS 2 Humble Desktop Full
- An **NVIDIA API key** (free tier at <https://build.nvidia.com>)
- A display for Gazebo/RViz (X11 forwarding for Docker)

---

## Option A — Docker (Recommended)

### 1. Clone the repository

```bash
git clone https://github.com/epic-Atharv/Ground_robot.git
cd Ground_robot
```

### 2. Set your API key

Edit the `.env` file in the project root:

```bash
# .env
NVIDIA_API_KEY=nvapi-YOUR_KEY_HERE
```

### 3. Build the Docker image

```bash
docker build -t ground_robot .
```

> ⏱️ First build takes ~15–20 minutes (downloads ROS 2 packages).

### 4. Run the container (with GUI support)

```bash
# Allow X11 display (run on host)
xhost +local:docker

# Run the container
docker run -it --rm \
    --env DISPLAY=$DISPLAY \
    --volume /tmp/.X11-unix:/tmp/.X11-unix \
    --device /dev/dri:/dev/dri \
    --net=host \
    --name ground_robot \
    ground_robot bash
```

### 5. Inside the container — launch the demo

```bash
# Option A: All-in-one script
./run_demo.sh

# Option B: Manual step-by-step (see "Running the Demo" section below)
```

---

## Option B — Native Install

### 1. Install ROS 2 Humble (Ubuntu 22.04)

Follow the official instructions: <https://docs.ros.org/en/humble/Installation.html>

```bash
sudo apt install ros-humble-desktop-full
```

### 2. Install dependencies

```bash
sudo apt install -y \
    ros-humble-gazebo-ros-pkgs \
    ros-humble-navigation2 \
    ros-humble-nav2-bringup \
    ros-humble-turtlebot3 \
    ros-humble-turtlebot3-msgs \
    ros-humble-turtlebot3-gazebo \
    ros-humble-turtlebot3-navigation2 \
    ros-humble-turtlebot3-simulations \
    python3-pip python3-colcon-common-extensions

pip3 install requests jsonschema
```

### 3. Clone and build

```bash
git clone https://github.com/epic-Atharv/Ground_robot.git
cd Ground_robot

# Set API key
echo "NVIDIA_API_KEY=nvapi-YOUR_KEY_HERE" > .env

# Build workspace
source /opt/ros/humble/setup.bash
colcon build --packages-select mission_planner --symlink-install
source install/setup.bash
```

### 4. Environment variables (add to `~/.bashrc`)

```bash
export TURTLEBOT3_MODEL=burger
export GAZEBO_MODEL_PATH=/opt/ros/humble/share/turtlebot3_gazebo/models:$GAZEBO_MODEL_PATH
export ROS_DOMAIN_ID=30
```

---

## Running the Demo

### Automated (one script)

```bash
./run_demo.sh
```

### Manual (step-by-step, 4 terminals)

**Terminal 1 — Gazebo simulation:**
```bash
source /opt/ros/humble/setup.bash
export TURTLEBOT3_MODEL=burger
ros2 launch turtlebot3_gazebo empty_world.launch.py
```

**Terminal 2 — Navigation2 stack:**
```bash
source /opt/ros/humble/setup.bash
source install/setup.bash
export TURTLEBOT3_MODEL=burger
ros2 launch turtlebot3_navigation2 navigation2.launch.py use_sim_time:=True \
    map:=/opt/ros/humble/share/turtlebot3_navigation2/map/map.yaml
```

**Terminal 3 — Mission planner nodes (LLM + Validator + Executor):**
```bash
source /opt/ros/humble/setup.bash
source install/setup.bash
ros2 launch mission_planner mission_planner.launch.py
```

**Terminal 4 — Interactive CLI:**
```bash
source /opt/ros/humble/setup.bash
source install/setup.bash
source .env   # Load API key
ros2 run mission_planner mission_cli.py
```

### Setting the initial pose (important!)

After launching Nav2, you must set the initial pose in RViz2:

1. Open RViz2 (it launches automatically with Nav2)
2. Click the **"2D Pose Estimate"** button in the toolbar
3. Click and drag on the map at the robot's current position

> ⚠️ **Without this step, Nav2 will reject all navigation goals.**

---

## Example Prompts

Once the CLI is running, try these prompts:

| Prompt | What happens |
|---|---|
| `patrol the perimeter once` | Robot visits (2,2) → (2,−2) → (−2,−2) → (−2,2) |
| `go to x=2 y=2 then wait 5 seconds and return` | Drives to (2,2), pauses, returns to origin |
| `navigate the inspection route at 0.3 m/s` | Follows (0,0) → (3,0) → (3,3) at 0.3 m/s |
| `rotate 90 degrees and wait 3 seconds` | Spins 90° CCW, pauses 3 s |
| `loop the perimeter 2 times` | Repeats the full perimeter patrol twice |

---

## Project Structure

```
Ground_robot/
├── Dockerfile              # Reproducible Docker build
├── .dockerignore
├── .env                    # NVIDIA API key (user must fill in)
├── entrypoint.sh           # Docker entrypoint
├── run_demo.sh             # One-command demo launcher
├── README.md               # This file
├── WRITEUP.md              # Technical write-up
└── src/
    ├── mission_planner/    # ★ Core package (our code)
    │   ├── CMakeLists.txt
    │   ├── package.xml
    │   ├── srv/
    │   │   └── PlanMission.srv       # ROS 2 service definition
    │   ├── schemas/
    │   │   └── mission_schema.json   # JSON Schema for validation
    │   ├── launch/
    │   │   └── mission_planner.launch.py
    │   └── src/
    │       ├── llm_node.py           # LLM ↔ NVIDIA API bridge
    │       ├── validator_node.py     # JSON Schema validator
    │       ├── executor_node.py      # Nav2 / cmd_vel executor
    │       └── mission_cli.py        # Interactive CLI
    ├── turtlebot3/             # TurtleBot3 packages (upstream)
    ├── turtlebot3_msgs/        # TurtleBot3 message definitions
    └── turtlebot3_simulations/ # Gazebo worlds & models
```

---

## Troubleshooting

| Problem | Solution |
|---|---|
| `NavigateToPose action server not available` | Nav2 is not running or not ready. Wait 15–20 s after launch, then set the initial pose in RViz. |
| `Goal rejected` | The initial pose hasn't been set in RViz. Click "2D Pose Estimate" and click on the map. |
| `LLM is busy` | A previous request is still in flight. Wait for it to finish (~30–90 s). |
| `NVIDIA API returned status 401` | Invalid API key. Check your `.env` file. |
| `Cannot connect to NVIDIA API` | No internet connection inside Docker. Use `--net=host` when running the container. |
| Gazebo doesn't open (Docker) | Run `xhost +local:docker` on the host before starting the container. |
| `colcon build` fails | Make sure you sourced `/opt/ros/humble/setup.bash` first. |

---

## License

This project is released under the **MIT License**. See [LICENSE](LICENSE) for details.
