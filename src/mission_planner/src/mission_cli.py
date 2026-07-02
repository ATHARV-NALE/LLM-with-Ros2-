#!/usr/bin/env python3
"""
Mission CLI — Interactive terminal for sending prompts to the LLM mission planner.
Type a prompt, hit Enter, and the robot moves.
"""

import rclpy
from rclpy.node import Node
from mission_planner.srv import PlanMission


def main(args=None):
    rclpy.init(args=args)
    node = Node('mission_cli')
    client = node.create_client(PlanMission, 'plan_mission')

    print('\n╔══════════════════════════════════════════════════╗')
    print('║       🤖  Mission Planner CLI  🤖                ║')
    print('║  Type a prompt and press Enter to send mission   ║')
    print('║  Type "quit" or "exit" to stop                   ║')
    print('╚══════════════════════════════════════════════════╝\n')

    print('⏳ Waiting for /plan_mission service...')
    client.wait_for_service()
    print('✅ Connected!\n')

    try:
        while True:
            try:
                prompt = input('🗣️  Enter mission prompt: ').strip()
            except EOFError:
                break

            if not prompt:
                continue
            if prompt.lower() in ('quit', 'exit', 'q'):
                break

            # Send request
            request = PlanMission.Request()
            request.prompt = prompt

            print('⏳ Sending to LLM...')
            future = client.call_async(request)
            rclpy.spin_until_future_complete(node, future, timeout_sec=120.0)

            if future.result() is None:
                print('❌ Service call timed out or failed.\n')
                continue

            response = future.result()
            if response.success:
                print(f'✅ Mission planned! (model: {response.model_used})')
                print(f'📋 {response.mission_json}\n')
            else:
                print(f'❌ Error: {response.error}\n')

    except KeyboardInterrupt:
        print('\n👋 Bye!')
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
