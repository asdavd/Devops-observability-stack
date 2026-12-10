# 可观测性平台 (Observability Stack)

一个从零搭建的生产级监控告警栈：业务应用暴露指标 → Prometheus 抓取与存储 → Grafana 可视化 → Alertmanager 告警路由。

> 项目状态：阶段一（Docker Compose 本地栈）已完成代码，正在本地验证。

## 架构

```
                    ┌──────────────┐
   HTTP 流量 ──────▶ │ order-service│  (Flask + prometheus-client)
                    │  :5000       │
                    └──────┬───────┘
                           │ /metrics
                           ▼
                    ┌──────────────┐
                    │  Prometheus  │  抓取(15s) + 告警规则计算
                    │  :9090       │
                    └──────┬───────┘
                           │ 触发告警
                           ▼
                    ┌──────────────┐
                    │ Alertmanager │  分组 / 抑制 / 路由
                    │  :9093       │
                    └──────┬───────┘
                           │ webhook
                           ▼
                    ┌──────────────┐
                    │    Grafana   │  可视化面板 :3000
                    └──────────────┘
```

## 技术栈

| 组件 | 技术 | 作用 |
|------|------|------|
| 业务应用 | Python Flask + prometheus-client | 暴露 RED 指标（Rate/Errors/Duration）|
| 指标采集 | Prometheus | 时序数据库 + PromQL + 告警规则 |
| 可视化 | Grafana | Provisioning 自动加载数据源和面板 |
| 告警 | Alertmanager | 分组、抑制、路由 |
| 编排 | Docker Compose | 一条命令拉起整个栈 |

## 快速开始

### 前置条件
- Docker 20.10+ 与 Docker Compose v2

### 启动
```bash
docker compose up -d --build
```

### 访问
| 服务 | 地址 | 账号 |
|------|------|------|
| 应用 | http://localhost:5000 | - |
| Prometheus | http://localhost:9090 | - |
| Alertmanager | http://localhost:9093 | - |
| Grafana | http://localhost:3000 | admin / admin123 |

### 制造流量、验证监控链路
```bash
bash verify.sh 100
```

然后：
1. Grafana → Dashboards → DevOps 文件夹 → 看到 QPS、P95 延迟、错误率曲线
2. 连续请求 `/error` 触发 HighErrorRate 告警
3. Prometheus → Alerts 页面看到告警从 `Inactive → Pending → Firing`
4. Alertmanager → 看到告警被接收

## 关键设计点（面试讲解用）

1. **指标类型选择**：Counter 用于累积计数（请求数、错误数），Gauge 用于瞬时状态（在途请求），Histogram 用于延迟分布并计算 P95
2. **避免标签爆炸**：用 `request.endpoint`（路由模板）而非 `request.path`（真实路径），防止 /orders/1 /orders/2 ... 产生无限时间序列
3. **探针分离**：`/health` 存活探针 + `/ready` 就绪探针，K8s 滚动更新时只依赖 ready
4. **告警抑制**：服务 DOWN 时抑制其衍生告警（延迟高、错误率高），避免告警风暴
5. **告警分组**：group_by + group_wait 把同一事件的告警合并通知，减少噪音
6. **自动 Provisioning**：Grafana 数据源和面板用配置文件自动加载，无需手工点击——这是 IaC 思想的体现
7. **安全基线**：Dockerfile 用非 root 用户运行，多阶段构建，生产用 gunicorn 而非 Flask dev server

## 简历描述模板

**可观测性监控平台 | 个人项目 | 2026.11 - 至今**
- 基于 Prometheus + Grafana + Alertmanager 搭建完整监控告警栈，通过 Docker Compose 实现一键部署
- 使用 prometheus-client 在 Flask 服务中埋点，采集 RED 指标，采用 Histogram 计算 P95 延迟
- 设计多级告警规则与 Alertmanager 分组/抑制策略，避免告警风暴
- 通过 Grafana Provisioning 实现数据源与仪表盘的声明式配置，达成基础设施即代码
- **成果**：故障发现时间从人工巡检的分钟级缩短至 15 秒内（Prometheus 抓取间隔）

## 后续阶段

- [ ] 阶段二：K8s 部署（Deployment / Service / HPA / 滚动更新与回滚演练）
- [ ] 阶段三：GitHub Actions CI/CD 流水线（提交 → 构建镜像 → 推送 → 自动部署）
