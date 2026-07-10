# OpenHands Parallel Instances Setup

## Successfully Running!

Two OpenHands instances are now running in parallel:

### Instance 1: DeepSeek V3-2
- **Project Directory**: `~/learn/ai-tests/deepseek-v3-2`
- **Backend URL**: http://127.0.0.1:3000
- **Frontend URL**: http://127.0.0.1:3001
- **Log File**: `/tmp/openhands-deepseek.log`
- **Recommended Model**: `deepseek-v3-2` (internal model)

### Instance 2: GLM-4.7
- **Project Directory**: `~/learn/ai-tests/glm-4-7`
- **Backend URL**: http://127.0.0.1:3010
- **Frontend URL**: http://127.0.0.1:3011
- **Log File**: `/tmp/openhands-glm.log`
- **Recommended Model**: `glm-4-7` or `openhands/glm-4.7`

## How to Use

### 1. Access the UIs
- Open **DeepSeek instance** in your browser: http://127.0.0.1:3001
- Open **GLM instance** in a new tab: http://127.0.0.1:3011

### 2. Configure Models
For each instance:
1. Click the user avatar in the sidebar
2. Select "LLM" to configure model settings
3. For DeepSeek instance: Select `deepseek-v3-2` model
4. For GLM instance: Select `glm-4-7` or `openhands/glm-4.7` model
5. Enter your API key if needed

### 3. Start Working
- Each instance works independently in its own project directory
- Create new conversations using the "+" button
- Both instances can run tasks simultaneously

## Managing Instances

### Check Status
```bash
# View DeepSeek logs
tail -f /tmp/openhands-deepseek.log

# View GLM logs
tail -f /tmp/openhands-glm.log

# Check running processes
ps aux | grep uvicorn | grep -E "(3000|3010)"
```

### Stop Instances
```bash
# Stop DeepSeek instance (port 3000)
pkill -f "uvicorn.*3000"

# Stop GLM instance (port 3010)
pkill -f "uvicorn.*3010"

# Stop all OpenHands instances
pkill -f "uvicorn.*openhands"
```

### Restart Using Scripts
```bash
# Restart DeepSeek instance
./start-deepseek-instance.sh

# Restart GLM instance
./start-glm-instance.sh
```

## Troubleshooting

### Port Conflicts
If you get "address already in use" errors:
```bash
# Kill processes on specific ports
lsof -ti:3000,3001,3010,3011 | xargs kill -9

# Wait a few seconds, then restart
sleep 3
./start-deepseek-instance.sh
sleep 10
./start-glm-instance.sh
```

### Check Connectivity
```bash
# Test backend APIs
curl http://127.0.0.1:3000/api/options/models
curl http://127.0.0.1:3010/api/options/models

# Test frontends
curl http://127.0.0.1:3001/
curl http://127.0.0.1:3011/
```

### View Full Logs
```bash
# Full DeepSeek logs
less /tmp/openhands-deepseek.log

# Full GLM logs
less /tmp/openhands-glm.log
```

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                     Your Development Machine                     │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  ┌───────────────────────────────┬──────────────────────────┐  │
│  │   DeepSeek Instance           │   GLM Instance           │  │
│  │   Ports: 3000/3001            │   Ports: 3010/3011       │  │
│  ├───────────────────────────────┼──────────────────────────┤  │
│  │   Backend: uvicorn :3000      │   Backend: uvicorn :3010 │  │
│  │   Frontend: vite :3001        │   Frontend: vite :3011   │  │
│  │   Workspace:                  │   Workspace:             │  │
│  │   ~/learn/ai-tests/           │   ~/learn/ai-tests/      │  │
│  │   deepseek-v3-2               │   glm-4-7                │  │
│  │   Runtime: local              │   Runtime: local         │  │
│  └───────────────────────────────┴──────────────────────────┘  │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

## Benefits of This Setup

1. ✅ **Isolated Projects**: Each instance works in its own directory
2. ✅ **Different Models**: Test different LLM models simultaneously
3. ✅ **Parallel Development**: Work on multiple projects at once
4. ✅ **Easy Switching**: Just switch browser tabs
5. ✅ **Independent Logs**: Separate log files for debugging

## Notes

- Both instances use `RUNTIME=local`, so they work directly with your local files
- Be careful when running agents - they can modify files in the workspace directories
- Each instance maintains its own conversation history
- You can add more instances by using different port numbers (e.g., 3020/3021, 3030/3031)

## Next Steps

1. Open both URLs in your browser
2. Configure API keys and models in each instance
3. Start conversations and test your projects
4. Use the conversation panel to manage multiple projects within each instance

Enjoy parallel development with OpenHands! 🙌
