#!/usr/bin/env python3
"""
Executor Node for Mission Planning
Subscribes to /mission_proposal and executes actions deterministically.

Uses a MultiThreadedExecutor so the action-client callbacks (goal response,
result) are processed even while the mission thread is running.
"""

import json
import math
import time
import threading
import rclpy
from rclpy.node import Node
from rclpy.callback_groups import ReentrantCallbackGroup
from rclpy.executors import MultiThreadedExecutor
from rclpy.action import ActionClient
from std_msgs.msg import String
from geometry_msgs.msg import Twist
from nav2_msgs.action import NavigateToPose

class ExecutorNode(Node):
    def __init__(self):
        super().__init__('executor_node')

        # Reentrant group lets the action-client result callback fire
        # even while the mission thread is blocking inside execute_goto.
        self.cb_group = ReentrantCallbackGroup()
        
        self.subscription = self.create_subscription(
            String,
            'mission_proposal',
            self.mission_callback,
            10,
            callback_group=self.cb_group)
            
        self.cmd_vel_pub = self.create_publisher(Twist, 'cmd_vel', 10)
        self.nav_to_pose_client = ActionClient(
            self, NavigateToPose, 'navigate_to_pose',
            callback_group=self.cb_group)
        
        self.executing = False
        self.mission_thread = None
        self.get_logger().info('Executor Node started')

    def mission_callback(self, msg):
        if self.executing:
            self.get_logger().warn('Already executing a mission. Ignoring new proposal.')
            return
            
        try:
            mission = json.loads(msg.data)
            actions = mission.get('actions', [])
            speed = mission.get('speed_mps', 0.25)
            
            if not actions:
                self.get_logger().warn('No actions in mission.')
                return
                
            self.get_logger().info(f"Starting mission with {len(actions)} actions.")
            
            # Start mission in a separate thread to not block the ROS spinner
            self.mission_thread = threading.Thread(target=self.execute_mission, args=(actions, speed))
            self.mission_thread.start()
            
        except Exception as e:
            self.get_logger().error(f'Error parsing mission: {e}')
            
    def execute_mission(self, actions, speed):
        self.executing = True
        
        for i, action in enumerate(actions):
            if not rclpy.ok():
                break
                
            self.get_logger().info(f"Executing action {i+1}/{len(actions)}: {action}")
            action_type = action.get('type')
            
            if action_type == 'goto':
                self.execute_goto(action['x'], action['y'])
            elif action_type == 'rotate':
                self.execute_rotate(action['yaw_deg'], speed)
            elif action_type == 'wait':
                self.execute_wait(action['duration_s'])
            else:
                self.get_logger().error(f"Unknown action type: {action_type}")
                
        self.get_logger().info('Mission completed.')
        self.executing = False
        
    def execute_goto(self, x, y):
        self.get_logger().info(f"Going to ({x}, {y})")
        if not self.nav_to_pose_client.wait_for_server(timeout_sec=10.0):
            self.get_logger().error(
                'NavigateToPose action server not available! '
                'Is Nav2 launched? Skipping this goal.')
            return

        max_retries = 3
        for attempt in range(1, max_retries + 1):
            goal_msg = NavigateToPose.Goal()
            goal_msg.pose.header.frame_id = 'map'
            goal_msg.pose.header.stamp = self.get_clock().now().to_msg()
            goal_msg.pose.pose.position.x = float(x)
            goal_msg.pose.pose.position.y = float(y)
            goal_msg.pose.pose.orientation.w = 1.0  # Default orientation

            send_goal_future = self.nav_to_pose_client.send_goal_async(goal_msg)
            while not send_goal_future.done():
                time.sleep(0.1)

            goal_handle = send_goal_future.result()
            if goal_handle.accepted:
                self.get_logger().info(
                    f'Goal accepted — navigating to ({x}, {y})')
                result_future = goal_handle.get_result_async()
                while not result_future.done():
                    time.sleep(0.1)
                self.get_logger().info(f'Reached ({x}, {y})')
                return

            # Goal was rejected
            if attempt < max_retries:
                self.get_logger().warn(
                    f'Goal to ({x}, {y}) rejected (attempt {attempt}/{max_retries}). '
                    f'Nav2 may not be ready — is the initial pose set in RViz? '
                    f'Retrying in 5s…')
                time.sleep(5.0)
            else:
                self.get_logger().error(
                    f'Goal to ({x}, {y}) rejected after {max_retries} attempts. '
                    f'Make sure: 1) Nav2 is launched, 2) Initial pose is set in RViz '
                    f'(2D Pose Estimate button), 3) Costmaps are initialized. Skipping.')
        
    def execute_rotate(self, yaw_deg, speed):
        self.get_logger().info(f"Rotating {yaw_deg} degrees")
        twist = Twist()
        angular_speed = 0.5 # rad/s
        radians = math.radians(abs(yaw_deg))
        duration = radians / angular_speed
        
        twist.angular.z = angular_speed if yaw_deg > 0 else -angular_speed
        
        start_time = time.time()
        while time.time() - start_time < duration:
            self.cmd_vel_pub.publish(twist)
            time.sleep(0.1)
            
        # Stop
        self.cmd_vel_pub.publish(Twist())
        
    def execute_wait(self, duration_s):
        self.get_logger().info(f"Waiting for {duration_s} seconds")
        time.sleep(duration_s)

def main(args=None):
    rclpy.init(args=args)
    node = ExecutorNode()

    # MultiThreadedExecutor ensures the action-client result/feedback
    # callbacks are serviced even while the mission thread polls futures.
    executor = MultiThreadedExecutor(num_threads=4)
    executor.add_node(node)
    
    try:
        executor.spin()
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()

if __name__ == '__main__':
    main()
