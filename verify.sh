#!/usr/bin/env bash
# 一键验证脚本：启动压测流量，然后在 Grafana 上就能看到曲线变化
# 用法: bash verify.sh [请求数]  例如 bash verify.sh 200

COUNT=${1:-100}
BASE=${APP_URL:-http://localhost:5000}

echo "=== 1. 健康检查 ==="
curl -s "$BASE/health" && echo

echo "=== 2. 制造正常流量 ($COUNT 次) ==="
for i in $(seq 1 $COUNT); do
  curl -s -o /dev/null "$BASE/"
  curl -s -o /dev/null "$BASE/orders"
  curl -s -X POST -H 'Content-Type: application/json' \
    -d '{"item":"demo","amount":9.9}' -o /dev/null "$BASE/orders"
done
echo "完成"

echo "=== 3. 制造慢请求（10 次）==="
for i in $(seq 1 10); do
  curl -s -o /dev/null "$BASE/slow" &
done
wait

echo "=== 4. 制造错误（5 次，用于触发告警）==="
for i in $(seq 1 5); do
  curl -s -o /dev/null -w "%{http_code} " "$BASE/error"
done
echo

echo "=== 5. 查看当前指标 ==="
curl -s "$BASE/metrics" | grep -E '^(http_requests_total|orders_created_total|app_errors_total)' | head -20

echo ""
echo "现在打开 Grafana http://localhost:3000 (admin/admin123) 看面板变化"
echo "打开 Prometheus http://localhost:9090/alerts 看告警状态"
