# CLAUDE.md

本文件为 Claude Code (claude.ai/code) 提供本代码仓库的开发指南。

## 项目概述

本项目是一个基于 Google ADK (Agent Development Kit) 框架构建的**深度研究智能体 (Deep Research Agent)**。它是一个层次化的多智能体系统，通过编排多个专门的 LLM 智能体来自动化执行复杂查询的深度研究。

**核心技术栈：**
- Google ADK (Agent Development Kit) - 智能体编排框架
- LiteLLM - LLM 集成层（支持 DeepSeek、OpenAI 兼容 API）
- Tavily - 互联网搜索 API
- Crawl4AI - 网页内容提取
- Python 3.13 + asyncio

## 项目结构

```
├── deep_research_agent/          # 主应用包
│   ├── agent.py                  # 核心智能体定义（850+ 行）
│   ├── __init__.py               # 包初始化
│   └── .env                      # API 密钥（见配置说明）
├── test.py                       # 简化版智能体实现
├── .venv/                        # Python 虚拟环境
└── .adk/                         # ADK 会话存储
```

## 配置说明

应用程序需要在 `deep_research_agent/.env` 文件中配置以下环境变量：

```bash
BASE_URL=https://api.deepseek.com/v1
API_KEY=你的_deepseek_api_key
MODEL_NAME=deepseek/deepseek-chat
TAVILY_API_KEY=你的_tavily_api_key
```

**注意：** `.env` 文件包含敏感的 API 密钥，切勿将其提交到版本控制。

## 开发命令

### 虚拟环境

```bash
# 激活虚拟环境
source .venv/bin/activate

# 安装依赖（如存在 requirements.txt）
pip install -r requirements.txt
```

### 运行应用

```bash
# 通过 ADK CLI 运行（推荐用于交互式使用）
cd deep_research_agent && adk web

# 或直接运行测试脚本
python test.py
```

### ADK 命令

```bash
# 启动智能体 Web UI
cd deep_research_agent && adk web

# 在 CLI 模式下运行智能体
cd deep_research_agent && adk run

# 列出可用智能体
adk list
```

## 架构概述

### 层次化智能体系统

系统实现了多层智能体架构：

1. **根智能体** (`test.py` 中的 `DeepResearchRootAgent` 或 `agent.py` 中的 `SequentialAgent`)
   - 编排整个研究流程
   - 管理子智能体间的状态
   - 实现核心研究循环

2. **分类智能体** (`ClassifyAgent`)
   - 判断查询是否需要深度研究或直接回答
   - 二元决策：复杂查询返回"是"，简单查询返回"否"

3. **查询处理智能体**
   - `RewriteAndMultiqueryAgent`：将用户查询扩展为多个搜索查询
   - `GetBackgroundAgent`：收集并验证背景信息

4. **规划与审计**
   - `PlannerAgent`：创建结构化研究计划（任务列表）
   - `InformationAgent`：审计信息质量并识别缺口
   - 规划循环最多运行 3 次迭代

5. **执行智能体**
   - `ResearcherNode`：使用网页搜索和爬取执行搜索任务
   - `CoderNode`：处理数据处理和计算任务

6. **输出生成**
   - `WriterAgent`：以 Markdown 格式编译最终研究报告

### 状态管理

系统使用共享状态字典在智能体间传递数据：

```python
state = {
    "original_query": "",           # 用户原始问题
    "classify_result": "",          # "是" 或 "否"
    "rewrite_and_multiquery_result": "",  # 扩展查询
    "background_result": "",        # 背景研究
    "planner_result": {},           # 研究计划 JSON
    "information_result": {},       # 审计结果
    "research_history": [],         # 任务执行结果
    "final_report": ""              # 最终输出
}
```

### 数据流

1. 用户查询通过根智能体进入系统
2. ClassifyAgent 确定复杂度
3. 简单查询：GeneralAgent 直接回答
4. 复杂查询：
   - RewriteAndMultiqueryAgent 扩展查询
   - GetBackgroundAgent 收集初始信息
   - PlannerAgent 创建研究计划
   - InformationAgent 审计计划（最多循环 3 次）
   - ResearcherNode 和 CoderNode 并行执行任务
   - WriterAgent 生成最终报告

### 智能体可用工具

- `internet_search_tool`：Tavily 搜索 API 用于网页搜索
- `web_crawl_tool`：Crawl4AI 用于内容提取
- `python_interpreter_tool`：Python 代码执行
- 用于访问状态的上下文工具

## 关键设计模式

### 智能体回调

系统使用智能体前/后回调进行流程控制：

```python
# 基于分类的跳过逻辑
before_agent_callback=skip_if_classified_yes  # 如需要深度研究则跳过
before_agent_callback=skip_if_classified_no     # 如为简单查询则跳过

# 状态管理
after_agent_callback=after_planner_save_result  # 保存结果到状态
```

### 并行执行

研究任务使用 asyncio 并行执行：

```python
async def execute_research_tasks_parallel(state):
    tasks = []
    for task in task_list:
        if is_coder_task(task):
            tasks.append(coder_node_agent.run(task, state=state))
        else:
            tasks.append(researcher_node_agent.run(task, state=state))
    results = await asyncio.gather(*tasks)
```

### 错误恢复

系统包含 JSON 解析错误的自愈机制：

```python
is_ok, task_data = self.safe_json_parse(plan_out)
if not is_ok:
    # 使用修正提示重试
    plan_out = await self._run_agent("planner", "请严格按照 JSON 格式输出...")
```

## 测试

目前没有正式的测试套件。测试通过以下方式进行：

1. 运行 `python test.py` 测试简化版智能体实现
2. 使用 `adk web` 交互式测试完整的智能体流程

## 重要说明

### 上下文压缩

系统实现上下文压缩以管理 token 限制：

```python
def compress_context(state):
    # 如背景信息过长则压缩
    if len(state.get("background_result", "")) > 5000:
        state["background_result"] = state["background_result"][:5000] + "..."
    # 仅保留最近 10 条研究历史记录
    if len(research_history) > 10:
        state["research_history"] = research_history[-10:]
```

### 人工反馈循环

系统支持人工介入进行计划审批：

```python
# 在 Web UI 中：显示计划并等待用户反馈
# 在 CLI 中：显示后自动接受

# 反馈流程的状态标志：
state["waiting_for_feedback"] = True  # 暂停执行
state["human_feedback_result"] = {...}  # 用户决策
state["user_feedback"] = "..."  # 修改请求
```

### 最大迭代次数

研究循环设有安全限制：
- 规划-审计循环：最多 3 次迭代
- 补充搜索：最多 1 次迭代（可通过 `max_supplementary_searches` 配置）

## 架构决策记录

### 为什么选择 ADK (Agent Development Kit)？
- 原生支持多智能体编排
- 内置状态管理和会话处理
- 兼容 LiteLLM 实现多提供商 LLM 支持
- Google 维护，定期更新

### 为什么选择 LiteLLM 而不是直接 API 调用？
- 多 LLM 提供商的统一接口
- 内置重试逻辑和错误处理
- 轻松切换提供商（DeepSeek、OpenAI、Anthropic 等）
- 成本跟踪和可观测性功能

### 为什么 test.py 和 agent.py 分开？
- `test.py`：简化的实现，包含显式的 `DeepResearchRootAgent` 类，便于调试和直接执行
- `agent.py`：完整的 ADK 原生实现，使用 `SequentialAgent`、`LoopAgent` 等 ADK 原语，用于生产环境的 `adk web` 部署

### 为什么智能体指令使用中文？
- 目标用户主要使用中文
- 复杂研究查询通常需要理解中文语境的细微差别
- 更好地处理中文特定的搜索查询和来源

## 未来增强方向

未来迭代的潜在改进：
1. 添加流式输出支持以实时显示研究进度
2. 为研究会话实现持久化存储
3. 添加文档上传支持（PDF、Word）作为研究背景
4. 实现多用户协作研究会话
5. 添加定时/周期性研究更新支持
6. 实现引用跟踪，支持标准学术引用格式
7. 从研究数据生成可视化图表
8. 实现中文和英文以外的多语言支持
9. 添加语音输入/输出功能
10. 实现研究质量评分和改进建议
