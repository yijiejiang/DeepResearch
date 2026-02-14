# 基于 google ADK 的 Deep Research Agent

基于 Google ADK 的复现的深度研究智能体，能够自动化执行复杂查询的深度研究。

## 项目简介

Deep Research Agent 是一个层次化的多智能体系统，通过编排多个专门的 LLM 智能体，自动化执行复杂查询的深度研究。系统能够自主规划研究步骤、收集信息、分析数据并生成专业的研究报告。

**核心能力：**
- 智能意图识别 - 自动判断查询复杂度，选择合适的研究策略
- 多源信息收集 - 整合互联网搜索、网页爬取等多种信息源
- 自主任务规划 - 根据研究目标自动拆解执行步骤
- 并行任务执行 - 同时处理多个研究子任务，提高效率
- 质量审计控制 - 自动识别信息缺口，确保研究完整性

## 技术栈

- **Google ADK** - Agent Development Kit 智能体编排框架
- **LiteLLM** - 多提供商 LLM 统一接入层
- **Tavily** - 高质量互联网搜索 API
- **Crawl4AI** - 智能网页内容提取
- **Python 3.13** - 现代 Python 异步编程

## 快速开始

### 环境准备

1. **克隆项目**
   ```bash
   cd deep-research-agent
   ```

2. **激活虚拟环境**
   ```bash
   source .venv/bin/activate
   ```

3. **配置 API 密钥**

   在 `deep_research_agent/.env` 文件中配置以下环境变量：
   ```bash
   BASE_URL=https://api.deepseek.com/v1
   API_KEY=your_deepseek_api_key
   MODEL_NAME=deepseek/deepseek-chat
   TAVILY_API_KEY=your_tavily_api_key
   ```

### 运行项目

**方式一：使用 ADK Web 界面（推荐）**
```bash
cd deep_research_agent
adk web
```

**方式二：终端运行**
```bash
cd deep_research_agent
adk run deep_research_agent
```

## 使用指南

### Web 界面使用

1. 启动 `adk web` 后，在浏览器中打开界面
2. 在输入框中输入您的研究问题
3. 系统将自动执行研究流程，包括：
   - 意图分类
   - 查询扩展
   - 背景调研
   - 任务规划
   - 信息收集
   - 报告生成

### 示例查询

**适合深度研究的问题：**
- "2024年全球新能源汽车市场格局分析及未来趋势预测"
- "量子计算技术发展现状及商业化应用前景深度研究"
- "中国低空经济产业政策环境及产业链投资机会分析"

**简单查询（将直接回答）：**
- "今天的天气怎么样"
- "你好"
- "1+1等于几"

## 项目结构

```
├── deep_research_agent/          # 主应用包
│   ├── agent.py                  # 核心智能体定义
│   ├── __init__.py               # 包初始化
│   └── .env                      # 环境变量配置
├── test.py                       # 简化版实现（调试使用）
├── .venv/                        # Python 虚拟环境
├── .adk/                         # ADK 会话存储
└── README.md                     # 项目说明文档
```

## 智能体架构

系统采用 6 层智能体架构：

1. **根智能体** - 编排整个研究流程
2. **分类智能体** - 判断查询复杂度
3. **查询处理** - 扩展查询、收集背景
4. **规划审计** - 制定计划、质量检查
5. **执行智能体** - 搜索任务、数据处理
6. **报告生成** - 编译最终研究报告

## 开发指南

### ADK 常用命令

```bash
# 启动 Web UI
adk web

# CLI 模式运行
adk run

# 列出可用智能体
adk list

# 查看会话历史
adk session list
```

### 调试技巧

1. 使用 `test.py` 进行快速调试，包含详细的打印输出
2. 查看 `.adk/session.db` 了解会话状态
3. 通过 `agent.py` 中的回调函数监控执行流程

### 扩展开发

添加新智能体：
1. 在 `agent.py` 中定义新的 `LlmAgent`
2. 配置 instruction、tools、output_key 等参数
3. 添加到 `root_agent` 的执行流程中

## 注意事项

1. **API 密钥安全** - 永远不要提交 `.env` 文件到版本控制
2. **Token 限制** - 系统会自动压缩过长的上下文
3. **迭代限制** - 规划循环最多 3 次，防止无限循环
4. **网络依赖** - 需要稳定的互联网连接进行搜索

## 许可证

本项目仅供学习和研究使用。

## 相关链接

- [Google ADK 文档](https://google.github.io/adk-docs/)
- [LiteLLM 文档](https://docs.litellm.ai/)
- [Tavily API](https://tavily.com/)
- [Crawl4AI](https://github.com/unclecode/crawl4ai)

---

如有问题或建议，欢迎提出 Issue 或 Pull Request。
