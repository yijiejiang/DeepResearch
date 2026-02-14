<div align="center">

# 🔬 Deep Research Agent

**基于 Google ADK 的智能深度研究助手**

<p>
  <img src="https://img.shields.io/badge/Python-3.13-blue?style=flat-square&logo=python" alt="Python 3.13">
  <img src="https://img.shields.io/badge/Google-ADK-orange?style=flat-square&logo=google" alt="Google ADK">
  <img src="https://img.shields.io/badge/License-MIT-green?style=flat-square" alt="License">
</p>

<p>
  <a href="#快速开始">快速开始</a> •
  <a href="#功能特性">功能特性</a> •
  <a href="#架构设计">架构设计</a> •
  <a href="#使用指南">使用指南</a>
</p>

</div>

---

## 📖 项目简介

Deep Research Agent 是一个**层次化的多智能体系统**，通过编排多个专门的 LLM 智能体，自动化执行复杂查询的深度研究。系统能够自主规划研究步骤、收集多源信息、分析数据并生成专业的研究报告。

### ✨ 核心能力

<table>
  <tr>
    <td width="25%" align="center"><b>🎯 智能意图识别</b></td>
    <td width="25%" align="center"><b>🔍 多源信息收集</b></td>
    <td width="25%" align="center"><b>📋 自主任务规划</b></td>
    <td width="25%" align="center"><b>⚡ 并行任务执行</b></td>
  </tr>
  <tr>
    <td align="center">自动判断查询复杂度，选择合适的研究策略</td>
    <td align="center">整合互联网搜索、网页爬取等多种信息源</td>
    <td align="center">根据研究目标自动拆解执行步骤</td>
    <td align="center">同时处理多个研究子任务，提高效率</td>
  </tr>
</table>

---

## 🛠️ 技术栈

<div align="center">

| 技术 | 说明 | 版本 |
|:---|:---|:---|
| **Google ADK** | Agent Development Kit 智能体编排框架 | Latest |
| **LiteLLM** | 多提供商 LLM 统一接入层 | Latest |
| **Tavily** | 高质量互联网搜索 API | Latest |
| **Crawl4AI** | 智能网页内容提取 | Latest |
| **Python** | 现代 Python 异步编程 | 3.13+ |

</div>

---

## 🚀 快速开始

### 1️⃣ 环境准备

```bash
# 克隆项目并进入目录
cd deep-research-agent

# 激活虚拟环境
source .venv/bin/activate
```

### 2️⃣ 配置 API 密钥

在 `deep_research_agent/.env` 文件中配置以下环境变量：

```bash
# DeepSeek API 配置
BASE_URL=https://api.deepseek.com/v1
API_KEY=你的_deepseek_api_key
MODEL_NAME=deepseek/deepseek-chat

# Tavily 搜索 API 配置
TAVILY_API_KEY=你的_tavily_api_key
```

> ⚠️ **注意：** `.env` 文件包含敏感的 API 密钥，切勿将其提交到版本控制！

### 3️⃣ 运行项目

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

---

## 📖 使用指南

### Web 界面使用

1. 🌐 启动 `adk web` 后，在浏览器中打开界面
2. 💬 在输入框中输入您的研究问题
3. ⏳ 系统将自动执行研究流程，包括：
   - 🔍 意图分类
   - 📝 查询扩展
   - 🌐 背景调研
   - 📋 任务规划
   - 🔎 信息收集
   - 📊 报告生成

### 示例查询

#### ✅ 适合深度研究的问题

<table>
<tr>
<td width="50%">

**市场研究类**
- "2024年全球新能源汽车市场格局分析及未来趋势预测"
- "中国低空经济产业政策环境及产业链投资机会分析"

</td>
<td width="50%">

**技术调研类**
- "量子计算技术发展现状及商业化应用前景深度研究"
- "大语言模型在医疗诊断领域的应用现状与挑战"

</td>
</tr>
</table>

#### ⚡ 简单查询（将直接回答）

- "今天的天气怎么样"
- "你好"
- "1+1等于几"

---

## 🏗️ 架构设计

### 智能体架构图

```
┌─────────────────────────────────────────────────────────────┐
│                      🔬 Deep Research Agent                   │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  ┌─────────────┐    ┌─────────────┐    ┌─────────────┐    │
│  │ 🎯 分类智能体 │───▶│ 📝 查询处理 │───▶│ 🌐 背景收集 │    │
│  │ ClassifyAgent│    │  Rewrite    │    │ Background  │    │
│  └─────────────┘    └─────────────┘    └─────────────┘    │
│         │                                              │    │
│         ▼                                              ▼    │
│  ┌─────────────────────────────────────────────────┐     │
│  │              📋 规划与审计循环 (max 3次)              │     │
│  │  ┌─────────────┐    ┌─────────────────────────┐  │     │
│  │  │ 📊 任务规划  │───▶│ 🔍 信息审计与缺口识别    │  │     │
│  │  │  Planner    │◀───│   Information Agent     │  │     │
│  │  └─────────────┘    └─────────────────────────┘  │     │
│  └─────────────────────────────────────────────────┘     │
│                           │                                 │
│                           ▼                                 │
│  ┌─────────────────────────────────────────────────┐     │
│  │              ⚡ 并行执行层                         │     │
│  │  ┌─────────────┐        ┌─────────────────┐  │     │
│  │  │ 🔎 研究执行  │        │ 💻 数据处理      │  │     │
│  │  │ Researcher  │        │ Coder Node       │  │     │
│  │  └─────────────┘        └─────────────────┘  │     │
│  └─────────────────────────────────────────────────┘     │
│                           │                                 │
│                           ▼                                 │
│  ┌─────────────────────────────────────────────────────┐  │
│  │ 📄 最终报告生成 (Writer Agent)                        │  │
│  │ • 执行摘要 • 详细分析 • 数据洞察 • 趋势预测 • 建议   │  │
│  └─────────────────────────────────────────────────────┘  │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

### 核心组件说明

<table>
<tr>
<th width="20%">组件层</th>
<th width="30%">组件名称</th>
<th width="50%">功能说明</th>
</tr>
<tr>
<td rowspan="3"><b>输入处理层</b></td>
<td>ClassifyAgent</td>
<td>智能意图识别，判断查询复杂度</td>
</tr>
<tr>
<td>RewriteAndMultiqueryAgent</td>
<td>查询扩展，生成多角度搜索词</td>
</tr>
<tr>
<td>GetBackgroundAgent</td>
<td>背景信息收集与验证</td>
</tr>
<tr>
<td rowspan="2"><b>规划审计层</b></td>
<td>PlannerAgent</td>
<td>制定结构化研究计划与任务列表</td>
</tr>
<tr>
<td>InformationAgent</td>
<td>审计信息质量，识别研究缺口</td>
</tr>
<tr>
<td rowspan="2"><b>执行层</b></td>
<td>ResearcherNode</td>
<td>执行搜索任务，爬取网页内容</td>
</tr>
<tr>
<td>CoderNode</td>
<td>数据处理、计算与分析</td>
</tr>
<tr>
<td><b>输出层</b></td>
<td>WriterAgent</td>
<td>编译生成 Markdown 格式的专业研究报告</td>
</tr>
</table>

---

## 🤝 贡献指南

欢迎提交 Issue 和 Pull Request！

### 提交 Issue

- 描述问题时请提供详细的复现步骤
- 附上相关的错误日志和截图
- 说明您的运行环境（Python版本、操作系统等）

### 提交 Pull Request

1. Fork 本仓库
2. 创建您的功能分支 (`git checkout -b feature/AmazingFeature`)
3. 提交您的更改 (`git commit -m 'Add some AmazingFeature'`)
4. 推送到分支 (`git push origin feature/AmazingFeature`)
5. 打开一个 Pull Request

---

## 📄 许可证

本项目采用 [MIT](LICENSE) 许可证。

---

## 🙏 致谢

感谢以下开源项目：

- [Google ADK](https://google.github.io/adk-docs/) - 强大的智能体开发框架
- [LiteLLM](https://docs.litellm.ai/) - 统一的多提供商 LLM 接入
- [Tavily](https://tavily.com/) - 高质量的搜索 API
- [Crawl4AI](https://github.com/unclecode/crawl4ai) - 智能网页爬取工具

---

<div align="center">

**[⬆ 返回顶部](#-deep-research-agent)**

<p>
  由 <a href="https://github.com/yourusername">@yourusername</a> 用 ❤️ 构建
</p>

</div>
