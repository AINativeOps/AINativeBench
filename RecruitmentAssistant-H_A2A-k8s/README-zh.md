# 招聘助手

智能招聘流水线：职位需求分析、候选人评估、面试沟通。

## 环境要求

- Docker 24+
- Kubernetes 1.28+
- `kubectl` 已配置（cluster-admin 或命名空间级别权限）
- DeepSeek API key（或任意 OpenAI 兼容端点）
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

测试用例 `case_001`：初级电气工程师岗位，5 位候选人。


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
| job-analysis | 11003 | LangGraph |
| candidate-evaluation | 11001 | CrewAI |
| interview-communication | 11002 | AutoGen |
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
Trace 名称为项目名（`Recruitment Assistant`）。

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
   ├── langfuse_trace.json    ← Langfuse 完整 trace
   ├── results.json   ← 输出文件
   └── ...
       │ hostPath
       ▼
~/bench-traces/recruitment/<session>/
```

项目评分系统见 `evaluation/` 目录：
- **轨迹分（T）**：对比 GT 步骤序列评估 Agent 工作流
- **结果分（R）**：LLM 评判（`llm_judge.py` 评估招聘分析质量）

```bash
cd evaluation
sudo python3 scorer.py --models DeepSeek-V3-1
```

## 故障排查

**Pod 处于 CrashLoopBackOff**：使用 `kubectl logs -n recruitment <pod>` 查看日志。
常见原因：`secret.yaml` 中 API key 缺失或无效、MCP 服务不可达。

**测试失败，提示 `Unexpected response format`**：A2A 服务返回了意外的协议响应。
检查对应 agent pod 的日志获取具体错误。

**测试超时**：增加 `test.sh` 中的 `--timeout`，或检查 agent pod 日志查看 LLM 调用是否卡住。

**Langfuse trace 无错误但 span 为空**：autogen 插桩补丁可能未生效。
使用 `--no-cache` 重建：`docker builder prune -f && ./build.sh`。

### 核心特性

- 3 阶段 A2A 流水线，每阶段独立 agent
- 混合使用 LangGraph（职位分析）、CrewAI（候选人评估）、AutoGen（面试沟通）
- MCP 工具：网页搜索、候选人评分、邮件生成