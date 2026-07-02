#!/usr/bin/env python3
"""
LLM Node for Mission Planning
Converts natural language prompts to structured mission JSON using NVIDIA API.

Uses a MultiThreadedExecutor + ReentrantCallbackGroup so the blocking HTTP call
to the LLM does NOT freeze the ROS event loop. A threading lock prevents
concurrent API calls and returns a clean "busy" error instead of hanging.
"""

import json
import os
import sys
import threading
import requests
from typing import Dict, Tuple

import rclpy
from rclpy.node import Node
from rclpy.callback_groups import ReentrantCallbackGroup
from rclpy.executors import MultiThreadedExecutor
from std_msgs.msg import String
from mission_planner.srv import PlanMission


class LLMNode(Node):
    def __init__(self):
        super().__init__('llm_node')
        
        # Configuration — prefer env var, fall back to ROS parameter
        env_key = os.environ.get('NVIDIA_API_KEY', '')
        self.nvidia_api_key = self.declare_parameter('nvidia_api_key', env_key).value

        # Use a reentrant callback group so the service can run on a
        # background thread while the executor keeps processing other work.
        self.cb_group = ReentrantCallbackGroup()

        # Lock to prevent overlapping LLM API calls
        self._llm_lock = threading.Lock()

        # Create service (assigned to the reentrant callback group)
        self.srv = self.create_service(
            PlanMission,
            'plan_mission',
            self.plan_mission_callback,
            callback_group=self.cb_group
        )
        
        # Create publisher for raw mission JSON
        self.raw_mission_pub = self.create_publisher(String, 'raw_mission', 10)
        
        self.get_logger().info('LLM Node started with NVIDIA provider')
    
    def plan_mission_callback(self, request, response):
        """Service callback for /plan_mission"""
        prompt = request.prompt
        self.get_logger().info(f'Received prompt: {prompt}')

        # Try to acquire the lock without blocking.  If another request is
        # already in-flight, return a clean "busy" error immediately instead
        # of queuing up and eventually timing out.
        if not self._llm_lock.acquire(blocking=False):
            response.success = False
            response.error = 'LLM is busy processing another request. Please wait and try again.'
            response.mission_json = ""
            response.model_used = ""
            self.get_logger().warn('Rejected prompt — LLM is already busy')
            return response

        try:
            # Call LLM (this may take tens of seconds)
            mission_json, model_used, error = self._call_llm(prompt)
        finally:
            self._llm_lock.release()
        
        if error:
            response.success = False
            response.error = error
            response.mission_json = ""
            response.model_used = model_used
            self.get_logger().error(f'LLM call failed: {error}')
            return response
        
        # Publish raw JSON
        mission_str = json.dumps(mission_json)
        msg = String()
        msg.data = mission_str
        self.raw_mission_pub.publish(msg)
        
        # Success (validation happens in validator_node)
        response.success = True
        response.error = ""
        response.mission_json = mission_str
        response.model_used = model_used
        self.get_logger().info(f'Raw mission plan generated and published to /raw_mission using {model_used}')
        
        return response
    
    def _call_llm(self, prompt: str) -> Tuple[Dict, str, str]:
        """Call the LLM with retry logic for transient failures."""
        import time
        max_retries = 3
        for attempt in range(1, max_retries + 1):
            try:
                result, model, error = self._call_nvidia(prompt)
                if not error:
                    return result, model, error
                # Retry on transient errors (500, empty response, timeout)
                if attempt < max_retries:
                    wait = 5 * attempt  # 5s, 10s backoff
                    self.get_logger().warn(
                        f'Attempt {attempt}/{max_retries} failed: {error}. '
                        f'Retrying in {wait}s…')
                    time.sleep(wait)
                    continue
                return result, model, error
            except Exception as e:
                if attempt < max_retries:
                    wait = 5 * attempt
                    self.get_logger().warn(
                        f'Attempt {attempt}/{max_retries} failed: {e}. '
                        f'Retrying in {wait}s…')
                    time.sleep(wait)
                    continue
                return {}, '', str(e)
        return {}, '', 'All retry attempts failed.'
    
    def _call_nvidia(self, prompt: str) -> Tuple[Dict, str, str]:
        """Call NVIDIA API"""
        if not self.nvidia_api_key:
            return {}, '', 'NVIDIA API key not provided.'
        
        system_prompt = """You are a robot mission planner. Your task is to convert natural language 
instructions into a structured JSON mission plan for a TurtleBot3 robot.

Output ONLY valid JSON, no markdown, no explanation. The JSON must have this structure:
{
  "mission_id": "unique_identifier",
  "robot": "turtlebot3_burger" or "turtlebot3_waffle",
  "speed_mps": 0.1 to 0.5,
  "return_to_start": true or false,
  "actions": [
    {"type": "goto", "x": number, "y": number, "label": "optional_label"},
    {"type": "wait", "duration_s": number},
    {"type": "rotate", "yaw_deg": -360 to 360}
  ]
}

CRITICAL:
If the user asks to "loop" a path N times, you MUST output the explicit sequence of 'goto' actions for that entire path repeated N times in the JSON. Do NOT output a "loop" command. The executor only understands sequential goto/wait/rotate.

Known Locations / Paths (use these exact coordinates):
- "start": x: 0.0, y: 0.0
- "perimeter": sequence of [x: 2.0, y: 2.0], [x: 2.0, y: -2.0], [x: -2.0, y: -2.0], [x: -2.0, y: 2.0]
- "inspection_route": sequence of [x: 0.0, y: 0.0], [x: 3.0, y: 0.0], [x: 3.0, y: 3.0]

Safety Rule:
Never generate more than 20 actions in a single mission array. If the user asks for a large number of repetitions or steps, cap the total number of actions at 20 to prevent overflow.

Default speed: 0.25 m/s. Default robot: turtlebot3_burger."""
        
        invoke_url = "https://integrate.api.nvidia.com/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.nvidia_api_key}",
            "Accept": "application/json"
        }
        
        payload = {
            "model": "qwen/qwen3.5-122b-a10b",
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt}
            ],
            "max_tokens": 1024,
            "temperature": 0.6,
            "top_p": 0.7
        }
        
        try:
            self.get_logger().info('Sending request to NVIDIA API (timeout=90s)…')
            response = requests.post(invoke_url, headers=headers, json=payload, timeout=90)
            
            if response.status_code != 200:
                return {}, 'qwen/qwen3.5-122b-a10b', f'NVIDIA API returned status {response.status_code}: {response.text}'
            
            result = response.json()
            message = result['choices'][0].get('message', {})
            response_text = message.get('content') or ''
            response_text = response_text.strip()
            
            if not response_text:
                return {}, 'qwen/qwen3.5-122b-a10b', 'LLM returned an empty response.'
            
            # Parse JSON from response, removing potential markdown wrappers
            if response_text.startswith('```json'):
                response_text = response_text.replace('```json', '', 1)
            if response_text.endswith('```'):
                response_text = response_text[::-1].replace('```', '', 1)[::-1]
            response_text = response_text.strip()
            
            mission_json = json.loads(response_text)
            
            return mission_json, 'qwen/qwen3.5-122b-a10b', ''
            
        except requests.exceptions.ConnectionError:
            return {}, '', 'Cannot connect to NVIDIA API.'
        except requests.exceptions.Timeout:
            return {}, 'qwen/qwen3.5-122b-a10b', 'NVIDIA API request timed out (90s).'
        except json.JSONDecodeError as e:
            return {}, 'qwen/qwen3.5-122b-a10b', f'LLM response is not valid JSON: {e}'
        except Exception as e:
            return {}, 'qwen/qwen3.5-122b-a10b', str(e)




def main(args=None):
    rclpy.init(args=args)
    node = LLMNode()
    
    # Use a MultiThreadedExecutor so the service callback can block on the
    # HTTP request without freezing the entire ROS event loop.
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
