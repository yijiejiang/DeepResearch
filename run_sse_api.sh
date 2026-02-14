# 创建会话
echo "Creating session..."
curl -X POST http://localhost:8086/apps/deep_research_agent/users/u_123/sessions/s_1234 \
  -H "Content-Type: application/json" \
  -d '{"key1": "value1", "key2": 42}'


echo -e "\nSession created. Now sending request to run_sse..."

curl -X POST http://localhost:8086/run_sse \
-H "Content-Type: application/json" \
-d '{
"appName": "deep_research_agent",
"userId": "u_123",
"sessionId": "s_1234",
"newMessage": {
    "role": "user",
    "parts": [{
    "text": "10+2 是多少？"
    }]
},
"streaming": true
}'

