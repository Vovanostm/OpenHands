#!/bin/bash
# OpenHands Instance 1: DeepSeek V3-2 Project
# Ports: Backend 3000, Frontend 3001

export RUNTIME=local
export LOCAL_WORKSPACE_BASE=~/learn/ai-tests/deepseek-v3-2
export INSTALL_DOCKER=0
export BACKEND_PORT=3000
export FRONTEND_PORT=3001
export BACKEND_HOST=127.0.0.1
export FRONTEND_HOST=127.0.0.1

echo "Starting OpenHands for DeepSeek V3-2 project..."
echo "Workspace: $LOCAL_WORKSPACE_BASE"
echo "Backend: http://$BACKEND_HOST:$BACKEND_PORT"
echo "Frontend: http://$FRONTEND_HOST:$FRONTEND_PORT"
echo "Logs: /tmp/openhands-deepseek.log"
echo ""

cd /Users/vovanostm/learn/OpenHands
make run &> /tmp/openhands-deepseek.log &

echo "Instance started! PID: $!"
echo "Use 'tail -f /tmp/openhands-deepseek.log' to monitor logs"
echo "Use 'kill $!' to stop this instance"
