# Noti Boy
## Product Stock Monitor
### Configuration
```properties
# Product URL
PRODUCT_URL="https://ec.elifemall.com.tw/products/2154913"

# Check frequncy(seconds)
CHECK_INTERVAL_SECONDS=1

# LINE Messaging API Token
LINE_CHANNEL_ACCESS_TOKEN=""

# User ID
LINE_USER_ID=""   # e.g. "U1234567890abcdef..."
```

### Docker Compose
```bash
# buid and run
docker compose up -d

# view log
docker compose logs -f

# stop the monitor
docker compose down

# rebuid if code is modified
docker compose up -d --build
```