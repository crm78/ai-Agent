项目启动：
uvicorn app.main:app --reload  (正常启动)
uvicorn app.main:app --reload --timeout-graceful-shutdown 5  (设置超时时间，5秒内没有请求，就关闭uvicorn)


如果关闭uvicorn的时候卡住，使用
taskkill /F /IM python.exe  但是会关闭所有的python项目


激活虚拟环境：
venv\Scripts\activate


# 启动page.py
streamlit run page.py