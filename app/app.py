"""
订单服务 demo —— 故意做成"有指标、有慢接口、有错误"的样子，
这样 Prometheus 才有东西可抓，Grafana 才有图可画，告警才有东西可报。
"""
import os
import time
import random
from flask import Flask, jsonify, request
from prometheus_client import (
    Counter, Histogram, Gauge, generate_latest, CONTENT_TYPE_LATEST
)

app = Flask(__name__)

# ============ Prometheus 指标定义 ============
# Counter: 只增不减，适合计数（请求数、错误数、订单数）
REQUESTS_TOTAL = Counter(
    "http_requests_total",
    "Total HTTP requests",
    ["method", "endpoint", "status"],
)
ERRORS_TOTAL = Counter(
    "app_errors_total",
    "Total application errors",
    ["endpoint"],
)
ORDERS_TOTAL = Counter(
    "orders_created_total",
    "Total orders created successfully",
)

# Histogram: 分布统计，适合延迟、响应大小（会自动生成 _bucket/_sum/_count）
REQUEST_LATENCY = Histogram(
    "http_request_duration_seconds",
    "HTTP request latency in seconds",
    ["endpoint"],
    buckets=(0.01, 0.05, 0.1, 0.3, 0.5, 1.0, 2.0),
)

# Gauge: 可增可减，适合当前状态（在途请求、队列长度、温度）
IN_FLIGHT = Gauge("http_requests_in_flight", "Requests currently in flight")
APP_INFO = Gauge("app_info", "Application build info", ["version"])
APP_INFO.labels(version=os.getenv("APP_VERSION", "1.0.0")).set(1)


# ============ 中间件：自动采集每个请求的指标 ============
@app.before_request
def before_request():
    request.start_time = time.time()
    IN_FLIGHT.inc()


@app.after_request
def after_request(response):
    duration = time.time() - request.start_time
    IN_FLIGHT.dec()
    # endpoint 用路径模板，避免 /orders/1 /orders/2 产生无数条时间序列
    endpoint = request.endpoint or "unknown"
    REQUESTS_TOTAL.labels(request.method, endpoint, response.status_code).inc()
    REQUEST_LATENCY.labels(endpoint).observe(duration)
    if response.status_code >= 500:
        ERRORS_TOTAL.labels(endpoint).inc()
    return response


# ============ 业务接口 ============
ORDERS = [
    {"id": 1, "item": "keyboard", "amount": 299.0, "status": "paid"},
    {"id": 2, "item": "mouse", "amount": 99.0, "status": "paid"},
]


@app.route("/")
def index():
    return jsonify({
        "service": "order-service",
        "version": os.getenv("APP_VERSION", "1.0.0"),
        "status": "running",
    })


@app.route("/health")
def health():
    """存活探针：K8s 和负载均衡都用这种轻量接口做健康检查"""
    return jsonify({"status": "healthy"}), 200


@app.route("/ready")
def ready():
    """就绪探针：表示应用已经准备好接流量（这里简化处理）"""
    return jsonify({"status": "ready"}), 200


@app.route("/orders", methods=["GET"])
def list_orders():
    return jsonify(ORDERS)


@app.route("/orders", methods=["POST"])
def create_order():
    data = request.get_json(silent=True) or {}
    order = {
        "id": len(ORDERS) + 1,
        "item": data.get("item", "unknown"),
        "amount": data.get("amount", 0.0),
        "status": "created",
    }
    ORDERS.append(order)
    ORDERS_TOTAL.inc()
    return jsonify(order), 201


@app.route("/slow")
def slow():
    """故意慢的接口：用来在 Grafana 上看到延迟毛刺"""
    time.sleep(random.uniform(0.3, 0.8))
    return jsonify({"message": "finally done"})


@app.route("/error")
def error():
    """故意报错的接口：用来触发告警，验证整条告警链路"""
    return jsonify({"error": "simulated failure"}), 500


@app.route("/metrics")
def metrics():
    """Prometheus 抓取端点：暴露所有指标"""
    return generate_latest(), 200, {"Content-Type": CONTENT_TYPE_LATEST}


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")))
