import requests
resp = requests.post("http://127.0.0.1:8000/chat", json={"query": "减肥期间可以吃哪些水果？"})
print(resp.status_code, resp.json())