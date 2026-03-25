FROM mcr.microsoft.com/playwright/python:v1.50.0-noble

WORKDIR /app

# 安裝 Playwright 套件
RUN pip install playwright
 
# 安裝 Chromium 及其系統依賴
RUN playwright install --with-deps chromium

# 只需要 playwright，已內建於 base image
COPY stock_monitor.py .

CMD ["python", "-u", "stock_monitor.py"]