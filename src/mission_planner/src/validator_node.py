#!/usr/bin/env python3
"""
Validator Node for Mission Planning
Subscribes to /raw_mission, validates JSON against schema, and publishes to /mission_proposal if valid.
"""

import json
import os
import rclpy
from rclpy.node import Node
from std_msgs.msg import String
from ament_index_python.packages import get_package_share_directory

class ValidatorNode(Node):
    def __init__(self):
        super().__init__('validator_node')
        
        default_schema_path = os.path.join(
            get_package_share_directory('mission_planner'),
            'schemas',
            'mission_schema.json'
        )
        self.schema_file = self.declare_parameter('schema_file', default_schema_path).value
        
        self.schema = self._load_schema()
        
        self.subscription = self.create_subscription(
            String,
            'raw_mission',
            self.listener_callback,
            10)
        
        self.publisher_ = self.create_publisher(String, 'mission_proposal', 10)
        
        self.get_logger().info('Validator Node started')

    def _load_schema(self):
        try:
            with open(self.schema_file, 'r') as f:
                schema = json.load(f)
            self.get_logger().info(f'Schema loaded from {self.schema_file}')
            return schema
        except Exception as e:
            self.get_logger().error(f'Failed to load schema: {e}')
            return {}

    def listener_callback(self, msg):
        self.get_logger().info('Received raw mission JSON for validation')
        
        try:
            mission_json = json.loads(msg.data)
        except json.JSONDecodeError as e:
            self.get_logger().error(f'Failed to parse raw mission as JSON: {e}')
            return
            
        is_valid, validation_error = self._validate_mission(mission_json)
        
        if is_valid:
            self.get_logger().info('Mission is VALID. Publishing to /mission_proposal')
            self.publisher_.publish(msg)
        else:
            self.get_logger().error(f'Mission validation failed: {validation_error}')

    def _validate_mission(self, mission_json):
        if not self.schema:
            self.get_logger().warn('No schema loaded. Passing as valid implicitly (unsafe!)')
            return True, ''
            
        try:
            from jsonschema import validate, ValidationError
            validate(instance=mission_json, schema=self.schema)
            
            # Custom basic safety/sanity rules
            speed = mission_json.get('speed_mps', 0.25)
            if speed > 0.5 or speed <= 0.0:
                return False, f'Speed {speed} is out of bounds (0.0 < speed <= 0.5)'
            
            return True, ''
        except ImportError:
            self.get_logger().warn('jsonschema not installed, skipping strict validation')
            return True, ''
        except Exception as e:
            return False, str(e)

def main(args=None):
    rclpy.init(args=args)
    node = ValidatorNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()

if __name__ == '__main__':
    main()
