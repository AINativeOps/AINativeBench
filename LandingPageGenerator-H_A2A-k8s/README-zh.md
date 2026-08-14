# 落地页生成

产品落地页生成：创意扩展、模板选择、HTML 内容生成及校验。

## 环境要求

- Docker 24+
- Kubernetes 1.28+
- `kubectl` 已配置（cluster-admin 或命名空间级别权限）
- OPENAI API key（兼容 OpenAI 格式，如 DeepSeek）
- Langfuse 实例（自建或云服务），用于分布式链路追踪

## 快速开始

```bash
# 1. 从模板创建 secret
cp k8s/secret.example.yaml k8s/secret.yaml
# 编辑 k8s/secret.yaml：将占位值替换为真实凭据

# 2. 构建并部署
./build.sh && ./deploy.sh

# 3. 运行测试用例
./test.sh [case]  # 默认 001
```

测试用例 `001_wireless_earbuds_pro`：无线耳机 Pro 产品页（输出 HTML 并评分）。


## 配置

所有部署时配置在 `k8s/configmap.yaml` 和 `k8s/secret.yaml` 中。
源代码不含任何硬编码的凭据、端点或模型名称。

### k8s/configmap.yaml

| 键 | 默认值 | 说明 |
|-----|--------|------|
| `OPENAI_API_BASE` | `https://api.openai.com/v1` | LLM API 端点 |
| `MODEL_NAME` | `openai/gpt-4o` | 模型标识（LiteLLM 格式） |
| `OPENAI_MODEL` | `gpt-4o` | 发送给 API 的模型名 |
| `LANGFUSE_BASE_URL` | `http://<ip>:3000` | 链路追踪后端 |
| `*_A2A_URL` | `http://<service>:<port>` | 内部 A2A 服务端点 |
| `MCP_SERVER_URL` | `http://mcp-server-service:8123/sse` | MCP 工具服务 |
| `TEMPERATURE` | `0.85` | LLM 温度参数 |
| `XDG_DATA_HOME` | `/tmp/xdg-data` | Embedding 缓存路径 |

### k8s/secret.yaml

| 键 | 说明 |
|-----|------|
| `OPENAI_API_KEY` | LLM API 密钥 |
| `LANGFUSE_PUBLIC_KEY` | Langfuse 公钥 |
| `LANGFUSE_SECRET_KEY` | Langfuse 私钥 |
| `MODEL_NAME` | 模型标识（覆盖 ConfigMap） |



## 构建与部署

```bash
./build.sh          # 构建 base 镜像 + 全部 service 镜像（--no-cache）
./deploy.sh         # Apply ConfigMap, Secret, Deployments, Services；等待就绪
```

`build.sh` 创建的镜像使用 `imagePullPolicy: Never`，适用于单节点部署。
多节点或基于镜像仓库的部署需将 `k8s/deployment-*.yaml` 中的 `imagePullPolicy` 改为 `IfNotPresent`。

## 服务

| 服务 | 端口 | 框架 |
|------|------|------|
| idea-expansion | 11002 | LangGraph |
| template-selection | 11003 | AutoGen |
| content-creation | 11001 | CrewAI |
| mcp-server | 8123 | FastMCP |

## 测试用例

测试用例位于 `test_cases/`。运行单个用例：

```bash
./test.sh
```

`test.sh` 创建一个 Kubernetes Job 执行 orchestrator，等待完成并报告成功/失败。
Job 执行完成后自动清理。

批量执行：

```bash
for case in $(ls test_cases/ | head -5); do
    ./test.sh "$case"
done
```

## 可观测性

每次执行产生**一条合并的 Langfuse trace**，零错误。
Trace 名称为项目名（`Landing Page Generator`）。

Span 包含：
- Agent 执行 input/output
- LLM 调用（prompt 和 response）
- 工具调用（参数和结果，通过 autogen-core 插桩补丁实现）
- A2A 通信元数据（记录在 execution span 上）

`patch_autogen.py`（Docker 构建时执行）确保 AutoGen 框架的 span 捕获 input/output 属性，
使 Langfuse 能正确显示。

## Trace 与评估

Job 通过 hostPath volume 将输出写入宿主机：

```
容器内: /app/test_results/<session>/
   ├── langfuse_trace.json    ← Langfuse 完整 trace（含所有 Agent/Tool/LLM span）
   ├── html_validation.json   ← HTML 校验结果
   ├── session_info.json      ← 评分、耗时、trace_id
   └── ...                    ← 生成的 HTML 等
       │ hostPath
       ▼
~/bench-traces/landing-page/<session>/
```

项目评分系统见 `evaluation/` 目录：
- **轨迹分（T）**：对比 GT 步骤序列评估 Agent 工作流
- **结果分（R）**：`scoring.py` 评估 HTML 质量（语义、内容、SEO 等维度）

```bash
cd evaluation
sudo python3 scorer.py --models DeepSeek-V3-1
```

## 故障排查

**Pod 处于 CrashLoopBackOff**：使用 `kubectl logs -n landing-page <pod>` 查看日志。
常见原因：`secret.yaml` 中 API key 缺失或无效、MCP 服务不可达。

**测试失败，提示 `Unexpected response format`**：A2A 服务返回了意外的协议响应。
检查对应 agent pod 的日志获取具体错误。

**测试超时**：增加 `test.sh` 中的 `--timeout`，或检查 agent pod 日志查看 LLM 调用是否卡住。

**Langfuse trace 无错误但 span 为空**：autogen 插桩补丁可能未生效。
使用 `--no-cache` 重建：`docker builder prune -f && ./build.sh`。

### 核心特性

- 创意扩展使用 LangGraph + 网页搜索进行市场调研
- 模板选择使用 AutoGen 匹配产品与 HTML 模板
- 内容生成使用 CrewAI + MCP 文件读写工具
- HTML 校验流水线，100 分评分标准
- 跨 Pod HTML 传输：agent 返回 HTML 内容由 orchestrator 本地写入