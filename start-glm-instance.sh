#!/bin/bash
# OpenHands Instance 2: GLM-4.7 Project
# Ports: Backend 3010, Frontend 3011

export RUNTIME=local
export LOCAL_WORKSPACE_BASE=~/learn/ai-tests/glm-4-7
export INSTALL_DOCKER=0
export BACKEND_PORT=3010
export FRONTEND_PORT=3011
export BACKEND_HOST=127.0.0.1
export FRONTEND_HOST=127.0.0.1

echo "Starting OpenHands for GLM-4.7 project..."
echo "Workspace: $LOCAL_WORKSPACE_BASE"
echo "Backend: http://$BACKEND_HOST:$BACKEND_PORT"
echo "Frontend: http://$FRONTEND_HOST:$FRONTEND_PORT"
echo "Logs: /tmp/openhands-glm.log"
echo ""

cd /Users/vovanostm/learn/OpenHands
make run BACKEND_PORT=$BACKEND_PORT FRONTEND_PORT=$FRONTEND_PORT &> /tmp/openhands-glm.log &

echo "Instance started! PID: $!"
echo "Use 'tail -f /tmp/openhands-glm.log' to monitor logs"
echo "Use 'kill $!' to stop this instance"
