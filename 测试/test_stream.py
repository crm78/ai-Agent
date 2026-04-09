import requests
import json

url = "http://127.0.0.1:8000/chat/stream"
payload = {"query": "我叫什么名字？", "thread_id": "user1"}

response = requests.post(url, json=payload, stream=True)
# 不设置超时，让脚本一直等待直到数据到达
response.raise_for_status()

print("开始接收：")
for line in response.iter_lines():
    if line:
        line = line.decode('utf-8')
        if line.startswith('data: '):
            data = json.loads(line[6:])
            if 'token' in data:
                print(data['token'], end='', flush=True)
            elif 'done' in data:
                print("\n[完成]")
                break
            elif 'error' in data:
                print(f"\n错误: {data['error']}")
                break