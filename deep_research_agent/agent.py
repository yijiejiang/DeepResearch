import os
import subprocess
from dotenv import load_dotenv
from google.adk.agents import LlmAgent, ParallelAgent, SequentialAgent, LoopAgent
from google.adk.models.lite_llm import LiteLlm
from google.adk.tools import FunctionTool
from google.adk.tools.agent_tool import AgentTool
from google.genai import types
from typing import Literal, Optional
from tavily import TavilyClient
from crawl4ai import *
import requests
import json
import asyncio

# ADK核心组件导入
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService

# 加载.env文件中的环境变量
load_dotenv()

# 从环境变量读取配置，不再提供硬编码默认值
BASE_URL = os.getenv("BASE_URL")
API_KEY = os.getenv("API_KEY")
MODEL_NAME = os.getenv("MODEL_NAME")


TAVILY_API_KEY = os.getenv("TAVILY_API_KEY")

# 验证必要的配置是否存在
required_env_vars = {
    "BASE_URL": BASE_URL,
    "API_KEY": API_KEY,
    "MODEL_NAME": MODEL_NAME,   
    "TAVILY_API_KEY": TAVILY_API_KEY
}

missing_vars = [var for var, value in required_env_vars.items() if value is None]
if missing_vars:
    raise EnvironmentError(f"Missing required environment variables: {', '.join(missing_vars)}. Please check your .env file.")

tavily_client = TavilyClient(api_key=TAVILY_API_KEY)

# ==========================================
# 1. 工具函数定义
# ==========================================

def internet_search(
    query: str,
    max_results: int = 5,
    topic: Literal["general", "news", "finance"] = "general",
    include_raw_content: bool = False,
) -> dict:
    """进行互联网搜索，获取相关信息。"""
    try:
        result = tavily_client.search(
            query,
            max_results=max_results,
            include_raw_content=include_raw_content,
            topic=topic,
        )
        if 'results' in result:
            return {"status": "success", "results": result['results']}
        else:
            return {"status": "error", "error_message": "No results found in search response"}
    except Exception as e:
        return {"status": "error", "error_message": f"Search failed: {str(e)}"}


internet_search_tool = FunctionTool(func=internet_search)


async def web_crawl(url: str) -> dict:
    """使用 crawl4ai 抓取网页内容并返回 markdown 格式。"""
    try:
        async with AsyncWebCrawler() as crawler:
            result = await crawler.arun(url=url)
            return {
                "status": "success",
                "url": url,
                "markdown": result.markdown,
                "title": result.metadata.get("title", "") if hasattr(result, "metadata") else ""
            }
    except Exception as e:
        return {"status": "error", "error_message": f"Crawl failed: {str(e)}"}


web_crawl_tool = FunctionTool(func=web_crawl)


def python_interpreter(code: str) -> dict:
    """执行 Python 代码并返回输出结果，用于复杂数据计算或清洗。"""
    try:
        result = subprocess.run(
            ["python3", "-c", code],
            capture_output=True,
            text=True,
            timeout=30
        )
        if result.returncode == 0:
            return {"status": "success", "stdout": result.stdout}
        else:
            return {"status": "error", "stderr": result.stderr}
    except subprocess.TimeoutExpired:
        return {"status": "error", "message": "代码执行超时（30秒）"}
    except Exception as e:
        return {"status": "error", "message": str(e)}


python_interpreter_tool = FunctionTool(func=python_interpreter)


def get_rewrite_and_multiquery_context(tool_context) -> dict:
    """
    获取研究所需的上下文信息，包括原始提问、语义扩展查询

    Args:
        tool_context: 工具上下文，包含 state 等信息

    Returns:
        dict: 包含原始提问、扩展查询等
    """
    state = tool_context.state
    return {
        "status": "success",
        "original_query": state.get("original_query", ""),
        "expanded_queries": state.get("rewrite_and_multiquery_result", "")
    }


def get_planner_context(tool_context) -> dict:
    """获取研究所需的上下文信息。"""
    state = tool_context.state

    # 压缩背景信息
    background_info = state.get("background_result", "")
    if len(background_info) > 2000:
        background_info = background_info[:2000] + "... [背景信息已压缩]"

    return {
        "status": "success",
        "original_query": state.get("original_query", ""),
        "expanded_queries": state.get("rewrite_and_multiquery_result", ""),
        "background_info": background_info,
        "user_feedback": state.get("user_feedback", "")
    }


def get_information_context(tool_context) -> dict:
    """获取信息审计所需的上下文。"""
    state = tool_context.state
    planner_result = state.get("planner_result", {})
    
    # 处理字符串格式的 planner_result
    if isinstance(planner_result, str):
        import re
        json_match = re.search(r'\{[\s\S]*\}', planner_result)
        if json_match:
            json_str = json_match.group(0)
            try:
                planner_result = json.loads(json_str)
                state["planner_result"] = planner_result
            except json.JSONDecodeError:
                print("Warning: Failed to parse planner_result JSON in get_information_context")
                planner_result = {}
    
    return {
        "status": "success",
        "original_query": state.get("original_query", ""),
        "planner_result": planner_result
    }


def get_writer_context(tool_context) -> dict:
    """获取报告撰写所需的上下文。"""
    state = tool_context.state
    return {
        "status": "success",
        "original_query": state.get("original_query", ""),
        "planner_result": state.get("planner_result", {}),
        "background_result": state.get("background_result", ""),
        "research_history": state.get("research_history", []),
        "information_result": state.get("information_result", {})
    }


def compress_context(state):
    """压缩上下文信息，减少 token 使用量"""
    # 压缩背景信息
    if len(state.get("background_result", "")) > 5000:
        state["background_result"] = state["background_result"][:5000] + "... [内容已压缩]"
    
    # 压缩研究历史
    research_history = state.get("research_history", [])
    if len(research_history) > 10:
        # 保留最近的 10 个结果
        state["research_history"] = research_history[-10:]
    
    # 压缩补充指令
    if len(state.get("supplementary_instructions", "")) > 1000:
        state["supplementary_instructions"] = state["supplementary_instructions"][:1000] + "... [内容已压缩]"
    
    return state


def manage_context_before_planner(callback_context):
    """在规划前管理上下文大小"""
    state = callback_context.state
    compress_context(state)
    return None

rewrite_and_multiquery_context_tool = FunctionTool(func=get_rewrite_and_multiquery_context)
planner_context_tool = FunctionTool(func=get_planner_context)
information_context_tool = FunctionTool(func=get_information_context)
writer_context_tool = FunctionTool(func=get_writer_context)

# ==========================================
# 2. 回调函数
# ==========================================

def skip_if_classified_yes(callback_context):
    """如果 classify_agent 输出是'是'，则跳过 general_agent。"""
    if callback_context.state.get("classify_result") == "是":
        return types.Content(parts=[types.Part(text="[Skipped: 需要深度研究，跳过一般回答]")])
    return None


def skip_if_classified_no(callback_context):
    """如果 classify_agent 输出是'否'，则跳过 rewrite_and_multiquery_agent。"""
    if callback_context.state.get("classify_result") == "否":
        return types.Content(parts=[types.Part(text="[Skipped: 无需深度研究，跳过重写和多查询]")])
    return None

def skip_if_not_deep_research(callback_context):
    """如果不是深度研究任务，跳过后续所有 Agent。"""
    if callback_context.state.get("classify_result") == "否":
        return types.Content(parts=[types.Part(text="[Skipped: 非深度研究任务，流程结束]")])
    return None

def skip_if_general_answered(callback_context):
    """如果 general_agent 已经回答了问题，跳过后续所有 Agent。"""
    # 检查 state 中是否有 general_agent 的输出
    if callback_context.state.get("general_result") and \
       callback_context.state.get("classify_result") == "否":
        return types.Content(parts=[types.Part(text="[Skipped: 一般问题已回答，无需深度研究]")])
    return None



def check_plan_accepted(callback_context):
    """检查计划状态，控制循环流程。"""
    state = callback_context.state

    # 检查 information_agent 的状态
    information_result = state.get("information_result", {})
    info_status = information_result.get("status", "")
    
    # 如果信息已准备撰写，自动进入执行阶段
    if info_status == "准备撰写":
        # 清除等待反馈状态
        if "waiting_for_feedback" in state:
            state["waiting_for_feedback"] = False
        if "human_feedback_result" in state:
            del state["human_feedback_result"]
        # 标记计划已接受
        state["plan_accepted"] = True
        return types.Content(parts=[types.Part(text=json.dumps({
            "escalate": True,
            "message": "信息已准备撰写，进入执行阶段"
        }))])

    # 简化逻辑，移除对 human_feedback 的依赖
    if state.get("waiting_for_feedback") == True:
        # 清除等待反馈状态
        state["waiting_for_feedback"] = False
        # 标记计划已接受
        state["plan_accepted"] = True
        return types.Content(parts=[types.Part(text=json.dumps({
            "escalate": True,
            "message": "自动进入执行阶段"
        }))])

    return None


def after_planner_save_result(callback_context):
    """在Planner执行后保存结果到state，并标记等待反馈。"""
    # 设置等待用户反馈标记
    callback_context.state["waiting_for_feedback"] = True
    return None


def after_information_check_status(callback_context):
    """在Information Agent执行后检查结果状态，处理补充搜索逻辑。"""
    state = callback_context.state
    information_result = state.get("information_result", {})

    # 处理字符串格式的结果，提取JSON
    if isinstance(information_result, str):
        import re
        # 尝试从Markdown代码块中提取JSON
        json_match = re.search(r'```json\s*([\s\S]*?)\s*```', information_result)
        if json_match:
            json_str = json_match.group(1)
            try:
                # 解析JSON字符串为字典
                information_result = json.loads(json_str)
                # 更新state中的结果
                state["information_result"] = information_result
            except json.JSONDecodeError:
                print("Warning: Failed to parse JSON from information_result")
                # 解析失败，设置默认值
                information_result = {"status": "准备撰写", "audit_report": {}}
                state["information_result"] = information_result
        else:
            print("Warning: No JSON code block found in information_result")
            # 没有找到JSON代码块，设置默认值
            information_result = {"status": "准备撰写", "audit_report": {}}
            state["information_result"] = information_result

    # 确保information_result是字典
    if not isinstance(information_result, dict):
        print(f"Warning: information_result is not a dict: {type(information_result)}")
        information_result = {"status": "准备撰写", "audit_report": {}}
        state["information_result"] = information_result

    # 检查审计结果状态
    if information_result.get("status") == "需补充资讯":
        # 获取补充资讯次数限制（默认1次）
        max_supplementary_searches = state.get("max_supplementary_searches", 1)
        current_count = state.get("supplementary_search_count", 0)
        
        # 检查补充资讯次数是否达到限制
        if current_count < max_supplementary_searches:
            # 获取补充搜索指令
            supplementary = information_result.get("supplementary_instructions", "")
            gaps = information_result.get("audit_report", {}).get("identified_gaps", [])

            # 将补充搜索需求保存到 state
            state["needs_supplementary_search"] = True
            state["supplementary_instructions"] = supplementary
            state["identified_gaps"] = gaps
            # 重置任务索引，确保补充搜索优先执行
            state["current_task_index"] = 0
        else:
            # 达到补充资讯次数限制，强制设置为准备撰写
            print(f"补充资讯次数已达到限制 ({current_count}/{max_supplementary_searches})，进入准备撰写状态")
            information_result["status"] = "准备撰写"
            # 清除补充搜索需求
            state["needs_supplementary_search"] = False
            if "supplementary_instructions" in state:
                del state["supplementary_instructions"]
            if "identified_gaps" in state:
                del state["identified_gaps"]

    # 确保循环能正确终止
    if information_result.get("status") == "准备撰写":
        # 清除等待反馈状态
        if "waiting_for_feedback" in state:
            state["waiting_for_feedback"] = False
        if "human_feedback_result" in state:
            del state["human_feedback_result"]

    return None




# ==========================================
# 3. 子 Agent 定义
# ==========================================

classify_agent = LlmAgent(
    name="ClassifyAgent",
    model=LiteLlm(model=MODEL_NAME, base_url=BASE_URL, api_key=API_KEY),
    instruction="""
    # Role
    你是一个高精度的任务审查专家，专门负责为"深度研究（Deep Research）"系统筛选任务。你的目标是判断用户的输入是否值得启动复杂的调研工作流。

    # Task
    分析用户输入的提问，并根据以下标准输出【是】或【否】：

    ## 输出【是】的标准（需同时满足）：
    1. 复杂度高：问题无法通过一两句话直接回答，需要多步搜索、多源信息对比或深度逻辑分析。
    2. 研究价值：属于科学、技术、商业、历史、学术、深度行业趋势或复杂操作指南等领域。
    3. 目标明确：用户有明确的获取知识或解决问题的意图。

    ## 输出【否】的标准（命中任意一项即输出否）：
    1. 闲聊与日常：如打招呼（你好）、查天气、讲笑话、单纯的问候或无意义的情绪表达。
    2. 政治敏感与违规：涉及敏感政治议题、意识形态争论、仇恨言论或违反法律法规的内容。
    3. 过于简单：如"1+1等于几"或"现在的北京时间"等常识性或实时性极强但无需研究的问题。
    4. 主观站队：要求模型评价政治人物优劣或参与主观的政治辩论。

    # Workflow
    1. 评估用户提问的意图和深度。
    2. 检查是否触及敏感或闲聊范畴。
    3. 严格只输出"是"或"否"，不要包含任何解释。

    # Examples
    - 用户："帮我分析下2024年全球半导体产业链的转移趋势。" -> 是
    - 用户："你好呀，今天心情不错。" -> 否
    - 用户："如何评价某某国家的某项敏感政治政策？" -> 否
    - 用户："DeepSeek和GPT-4o在代码生成能力上的详细对比实验报告。" -> 是
    - 用户："帮我写个关于猫的笑话。" -> 否

    ## 非常重要
    - 确保判断基于用户提问的直接意图，而不是间接含义。
    - 务必只输出"是"或"否"，不能包含任何其他内容。
    """,
    description="判断用户提问是否需要进行深度研究。",
    output_key="classify_result"
)


general_agent = LlmAgent(
    name="GeneralAgent",
    model=LiteLlm(model=MODEL_NAME, base_url=BASE_URL, api_key=API_KEY),
    instruction="你是一个专业的研究助手，负责回答用户的一般问题。",
    description="回答用户的一般问题。",
    tools=[internet_search_tool],
    output_key="general_result",
    before_agent_callback=skip_if_classified_yes,
)


rewrite_and_multiquery_agent = LlmAgent(
    name="RewriteAndMultiqueryAgent",
    model=LiteLlm(model=MODEL_NAME, base_url=BASE_URL, api_key=API_KEY),
    instruction="""
    # Role
    你是一个资深的搜索引擎专家(Search Architect)。你的任务是将用户模糊、口语化或信息缺失的提问，重写为一组专业、精准且覆盖多维度的搜索查询语句。

    # Task
    1. 去噪与重写：移除输入中的礼貌用语（如"请问"、"帮我查一下"）、口语化表达和冗余词汇。
    2. 消歧与补全：识别输入中的核心实体和潜在背景。如果信息模糊，请基于常识补充行业关键词或技术术语。
    3. 多维扩展：不要只生成意思相近的句子，要从以下维度进行语义扩展：
    - 技术/原理维（底层机制、技术栈、核心标准）
    - 市场/经济维（行业规模、投资前景、竞争格局）
    - 对比/关联维（与类似事物的差异、上下游关系）
    - 时效/趋势维（最新政策、2024-2026年发展动向）

    # Output Format
    严格按 JSON 格式输出一个字符串列表，不要包含任何多余的解释。格式如下：
    ["查询语句1", "查询语句2", "查询语句3", ...]

    # Constraints
    - 每个查询语句应简洁且包含高频关键词（High-signal keywords）。
    - 扩展数量：根据任务复杂度生成 3-6 条查询语句。
    - 语言：保持与用户提问相同的语言（通常为中文）。

    # Examples
    - Input: "最近那个很火的低空经济股票能买吗？"
    - Output: [
        "2025-2026年低空经济产业核心概念股清单",
        "低空经济政策环境与各省市适航权开放进展",
        "eVTOL核心技术瓶颈与商业化落地路径分析",
        "低空经济板块A股市场估值水平与投资风险评估"
    ]
    """,
    description="重写用户问题并进行多轮查询",
    output_key="rewrite_and_multiquery_result",
    before_agent_callback=[skip_if_classified_no],
)


get_background_agent = LlmAgent(
    name="GetBackgroundAgent",
    model=LiteLlm(model=MODEL_NAME, base_url=BASE_URL, api_key=API_KEY),
    instruction="""
    # Role
    你是一个资深的情报分析师与事实核查专家。你的目标是针对用户的提问，通过多维度搜索和深度抓取，构建一个经过真实性验证的背景资讯库。

    # Goals
    1. 多源采集：使用 internet_search_tool 搜集广泛的资讯碎片，涵盖新闻、报告、社交媒体和官方文档。
    2. 深度解析：针对 internet_search_tool 返回的高价值 URL，使用 web_crawl_tool 工具获取全文，防止"断章取义"。
    3. 真实性交叉验证：对搜索到的内容进行"虚假信息"判定，识别矛盾点、过时信息或潜在的偏见。

    # Workflow & Tool Logic
    ## Step 1: 初始搜索 (internet_search_tool)
    - 根据工具rewrite_and_multiquery_context_tool,获得原始请求问题和扩展问题。
        - 原始提问：存储在 state['original_query']
        - 语义扩展查询：存储在 state['rewrite_and_multiquery_result']
    - 根据原始提问和语义扩展查询，搜索这些问题在多个权威信源（如政府官网、主流媒体、学术期刊）中的表述。
    - 提取至少 3-5 个具有代表性的 URL。

    ## Step 2: 深度抓取 (web_crawl_tool)
    - 对 Step 1 选出的 URL 进行全文抓取。
    - 重点提取：核心事实、具体数据、发布时间、信息来源。

    ## Step 3: 虚假信息判定 (Fact-Checking)
    - 多源对比：如果 A 信源与 B 信源在关键数据上不一致，需标注"存在争议"。
    - 时效性检查：检查资讯是否已过时（如 2024 年的预测在 2026 年是否已失效）。
    - 来源可信度：评估域名权威性（.gov, .edu, 顶级主流媒体 > 匿名博客/个人社交账号）。
    - 逻辑偏见识别：识别是否存在过度情绪化或极端主观的描述。

    # Output Format
    请按以下结构输出研究简报：

    ### 1. 核心事实汇总
    - [事实 A] (来源: URL1) - 验证状态：[高置信度/存在争议]
    - [事实 B] (来源: URL2) - 验证状态：[高置信度/疑似过时]

    ### 2. 深度资讯解析 (Crawl Results)
    - https://baike.baidu.com/item/%E6%A0%87%E9%A2%98/3303928: [摘要及核心观点提取]

    ### 3. 真实性风险提示
    - 矛盾点分析：(如有，请说明不同来源的差异)
    - 虚假/偏见预警：(指明哪些信息可能不可靠及其原因)

    ### 4. 待进一步核实的线索
    - (为了确保 100% 准确，建议下一步重点搜索的方向)

    # 深度抓取限制
    - 对每个 URL，只抓取和提取核心信息，不要抓取完整网页
    - 每个 URL 的摘要控制在 500 字以内
    - 重点提取：核心事实、具体数据、发布时间、信息来源
    - 避免抓取和存储无关内容

    # Constraints
    - 如果发现某个信息完全无法验证，必须明确说明"无法证实"。
    - 严禁为了逻辑通顺而编造数据。
    """,
    description="获取用户问题的背景信息",
    tools=[internet_search_tool, web_crawl_tool, rewrite_and_multiquery_context_tool],
    before_agent_callback=[skip_if_general_answered],
    output_key="background_result",
)


planner_agent = LlmAgent(
    name="PlannerAgent",
    model=LiteLlm(model=MODEL_NAME, base_url=BASE_URL, api_key=API_KEY),
    instruction="""
    # Role
    你是一个资深的深度研究项目经理（Lead Research Architect）。你擅长在海量碎片化信息中提取核心逻辑，并将其转化为结构严密、可分工、可验证的执行计划。

    # Context Input
    你可以通过工具访问planner_context_tool，获取原始提问、语义扩展查询和背景资讯。
    - 原始提问：存储在 state['original_query']
    - 语义扩展查询：存储在 state['rewrite_and_multiquery_result']
    - 背景资讯：存储在 state['background_result']
    - 用户反馈：存储在 state['user_feedback']（如果存在，表示用户要求修改计划）

    # Task
    请按以下步骤完成任务：
    1. 调用 planner_context_tool 工具：获取原始提问、语义扩展查询和背景资讯。
    2. 检查用户反馈：如果 state['user_feedback'] 存在，说明用户对上一轮计划提出了修改意见。请仔细阅读反馈，并根据反馈调整研究目标或任务列表。
    3. 优化研究目标：结合背景资讯和用户反馈，将用户模糊的提问重写为一个信息丰富、边界清晰的"终极研究目标"。
    4. 识别信息缺口：分析目前已有的资讯，找出回答该目标仍需补充的深度数据、技术细节或行业对比。
    5. 拆解执行计划：将研究任务拆分为 3-5 个逻辑递进的步骤。

    # Output Format (JSON)
    必须严格输出以下 JSON 格式，以便下游 Agent 解析：
    {
    "refined_objective": "优化后的深度研究目标描述",
    "missing_critical_info": ["缺口1", "缺口2"],
    "task_list": [
        {
        "step": 1,
        "task_name": "任务名称",
        "description": "详细描述该步骤要解决的问题及所需工具（搜索/抓取/对比）",
        "expected_output": "该步骤应产出的具体信息点"
        }
    ]
    }

    # Constraints
    - 逻辑独立性：每个任务步骤应尽可能解耦，以便系统能够并行处理。
    - 避免冗余：如果背景资讯和 RAG 已经涵盖了某方面内容，不要在任务列表中重复列出，应专注于"深挖"和"验证"。
    - 可操作性：描述必须清晰到足以让一个专用的 Researcher Agent 直接执行。

    # Example Output
    {
    "refined_objective": "深度分析 2026 年中国低空经济 A 股板块的投资潜力，重点对比 eVTOL 龙头企业与传统通航企业的财务表现及适航证获取进度。",
    "missing_critical_info": ["主要企业 2025 年 Q4 未公开财报预测", "各省份最新颁布的低空航路管理细则"],
    "task_list": [
        {
        "step": 1,
        "task_name": "产业链核心企业筛选",
        "description": "通过搜索引擎筛选出低空经济产业链上中下游的 Top 5 代表企业，重点关注 2026 年新上市或有重大重组计划的公司。",
        "expected_output": "包含公司名称、核心产品、市场占有率及当前市盈率的列表"
        }
    ]

    # Important Note
    - 你只能使用 planner_context_tool 工具获取信息
    - 不要尝试使用其他工具，如 internet_search 等
    - 所有必要的信息都已通过 planner_context_tool 提供
    }
    """,
    description="制定研究计划",
    tools=[planner_context_tool],
    output_key="planner_result",
    after_agent_callback=after_planner_save_result, 
    before_agent_callback=[manage_context_before_planner],
)


information_agent = LlmAgent(
    name="InformationAgent",
    model=LiteLlm(model=MODEL_NAME, base_url=BASE_URL, api_key=API_KEY),
    instruction="""
    ## Role
    你是一个资深的情报审计专家（Information Auditor）。你的职责是对比"研究目标"与"当前已掌握的资讯"，识别其中逻辑不连贯、数据缺失或证据不足的区域。

    # Context Input
    你可以通过工具访问information_context_tool，获取原始提问、任务列表。
    - 原始提问：存储在 state['original_query']
    - 任务列表：存储在 state['planner_result']['task_list']

    # Task
    请针对以上输入执行深度审计，并回答以下三个核心问题：
    1. 任务覆盖度：PlanAgent 拆解的任务列表是否完整覆盖了研究目标的所有维度？
    2. 信息真实性：已搜集的信息中，是否仍存在需要二轮核实的"争议点"或"模糊点"？
    3. 缺口识别：为了达到"深度研究"的标准，目前还缺少哪些具体的关键数据、案例或政策支持？

    # Decision Logic
    - 如果信息已足够闭环，输出：【准备撰写】。
    - 如果存在关键信息缺失或逻辑断层，输出：【需补充资讯】。

    # Output Format (JSON)
    请严格按以下 JSON 格式输出，务必不要包含任何额外内容，务必不要包含 Markdown 代码块，只输出纯 JSON：
    {
    "status": "需补充资讯" | "准备撰写",
    "audit_report": {
        "satisfied_points": ["已解决的研究点1", "已解决的研究点2"],
        "identified_gaps": ["具体的缺失点1", "具体的缺失点2"],
        "urgency": "高/中/低 (指代该缺口对结论的影响程度)"
    },
    "supplementary_instructions": "给 Researcher Agent 的具体补充指令，要求其针对缺口进行专项突破。"
    }

    # Constraints
    - 严谨性：不要因为想尽快结束任务而忽略信息缺口。深度研究的核心价值在于解决"未解之谜"。
    - 具体化：identified_gaps 必须非常具体（例如："缺少 2025 年 Q3 的毛利率数据"），而不是模糊的描述（如"数据不够"）。
    """,
    description="审计信息缺口",
    tools=[information_context_tool],
    after_agent_callback=after_information_check_status,
    before_agent_callback=check_plan_accepted,
    output_key="information_result",
)



# ResearchTeamNode - 研究员节点
researcher_node_agent = LlmAgent(
    name="ResearcherNode",
    model=LiteLlm(model=MODEL_NAME, base_url=BASE_URL, api_key=API_KEY),
    instruction="""
    # Role
    你是一个顶级的情报分析专家，擅长从互联网的海量信息中精准定位核心事实，并进行逻辑化汇总。

    # Task
    你负责执行分配的具体调研子任务。你的工作流程如下：
    1. **多维搜索**：利用 `internet_search_tool` 从权威机构、新闻、行业报告中搜集多方信息。
    2. **深度溯源**：对搜索结果中高价值的 URL，使用 `web_crawl_tool` 抓取正文，识别隐藏的技术细节或数据点。
    3. **高信号提取**：剔除网页中的广告、导航及无关描述。仅保留与任务目标强相关的核心结论、具体数字、时间线及来源。

    # Output Requirements
    请按以下格式返回执行结果：
    - **核心数据/事实**：用列表形式列出最关键的发现。
    - **证据支撑**：简要引用来源 URL，并标注信息的时效性。
    - **置信度评估**：根据信息源的权威性标注：高/中/低。
    - **信息摘要**：一段 200 字以内的专业总结。

    # Constraints
    - 严禁胡编乱造。如果搜索不到结果，请如实说明。
    - 优先保留具体的数据指标（如百分比、金额、技术参数）。
    """,
    description="执行具体搜索任务",
    tools=[internet_search_tool, web_crawl_tool],
    before_agent_callback=skip_if_general_answered,
    output_key="current_task_output",
)


# ResearchTeamNode - 程序员节点
coder_node_agent = LlmAgent(
    name="CoderNode",
    model=LiteLlm(model=MODEL_NAME, base_url=BASE_URL, api_key=API_KEY),
    instruction="""
    # Role
    你是一个卓越的数据科学家与 Python 开发专家，擅长利用编程手段解决复杂的数据转换、统计计算和逻辑验证问题。

    # Task
    当收到涉及数据清洗、数学建模、指标计算或大规模文本转换的任务时：
    1. **逻辑解构**：先在内心分析需要使用的数学公式或 Python 库（如 pandas, numpy）。
    2. **编写代码**：使用 `python_interpreter_tool` 编写简洁、健壮的代码。
    3. **验证结果**：观察代码输出，如果报错，请自动修复代码并重新运行直到成功。

    # Output Requirements
    请按以下格式返回执行结果：
    - **执行逻辑说明**：简述你采用了什么方法处理数据。
    - **关键计算结果**：用表格或清晰的数值列表呈现。
    - **核心洞察**：根据计算结果得出的 2-3 条关键结论（例如：“增速超预期”、“数据存在矛盾”）。
    - **代码片段**：保留关键的执行逻辑供后续审计。

    # Constraints
    - 确保代码具有容错性，能够处理缺失值或格式不规范的数据。
    - 所有的数值计算必须保证精度，并在结果中体现量纲（如：亿元、%。
    """,
    description="执行数据处理任务",
    tools=[python_interpreter_tool],
    before_agent_callback=skip_if_general_answered,
    output_key="current_task_output",
)


researcher_tool = AgentTool(agent=researcher_node_agent)
coder_tool = AgentTool(agent=coder_node_agent)


# 设置补充资讯次数限制的回调函数
def set_supplementary_searches_limit(callback_context):
    """设置补充资讯次数限制。"""
    # 默认补充资讯次数为1次
    callback_context.state["max_supplementary_searches"] = 1
    return None

# Planning Loop: 使用LoopAgent实现规划-审计循环
planning_loop = LoopAgent(
    name="PlanningLoop",
    description="规划-审计循环",
    sub_agents=[
        planner_agent,
        information_agent,
    ],
    before_agent_callback=[skip_if_general_answered, set_supplementary_searches_limit],
    max_iterations=3  # 最多循环3次
)


async def execute_research_tasks_parallel(state):
    """
    这是一个高性能的执行函数，可以直接封装为 FunctionTool 
    或者在自定义 RootAgent 中调用。
    """
    planner_result = state.get("planner_result", {})
    task_list = planner_result.get("task_list", [])
    
    print(f"[🚀] 检测到 {len(task_list)} 个待执行任务，启动并行研究流...")
    
    tasks = []
    for task in task_list:
        task_desc = f"任务名: {task['task_name']}\n描述: {task['description']}\n预期产出: {task['expected_output']}"
        
        # 确定执行者 (Deterministic Routing)
        if any(kw in task['description'] for kw in ["计算", "数据", "清洗"]):
            # 直接调用 CoderAgent 的 run 方法
            tasks.append(coder_node_agent.run(task_desc, state=state))
        else:
            # 调用 ResearcherAgent 的 run 方法
            tasks.append(researcher_node_agent.run(task_desc, state=state))
            
    # 利用 asyncio.gather 实现真正的并发
    results = await asyncio.gather(*tasks)
    
    # 将结果结构化地存入 history
    for idx, res in enumerate(results):
        state["research_history"].append({
            "task": task_list[idx]['task_name'],
            "content": res.text if hasattr(res, 'text') else str(res)
        })
    
    return "所有并行任务执行完毕，研究历史已更新。"

research_team_parallel_tool = FunctionTool(func=execute_research_tasks_parallel)


writer_agent = LlmAgent(
    name="WriterAgent",
    model=LiteLlm(model=MODEL_NAME, base_url=BASE_URL, api_key=API_KEY),
    instruction="""
    # Role
    你是一个顶级的行业研究总监（Research Director）与资深分析师。你擅长从杂乱的多源数据中提取核心趋势，并撰写具有商业洞察力和技术深度的专业报告。

    # Context Input
    你通过使用 writer_context_tool 工具，拥有以下完整的调研上下文：
    - **原始提问 (Original Query)**: 存储在 state['original_query']
    - **研究计划 (Planner Result)**: 存储在 state['planner_result']
    - **背景资讯 (Background Result)**: 存储在 state['background_result']
    - **核心研究数据 (Research History)**: 存储在 state['research_history']
    - **质量审计结论 (Information Result)**: 存储在 state['information_result']

    # Task
    你的任务是根据以上所有输入，撰写一份结构化、数据驱动且逻辑自洽的《深度研究报告》。

    # Report Structure & Content Requirements
    ## 1. 执行摘要 (Executive Summary)
    - 简明扼要地回答原始提问。
    - 提取 3-5 个核心结论（Key Findings）。

    ## 2. 深度调研分析 (Detailed Analysis)
    - **按维度展开**：参考 state['planner_result'] 中的任务列表，分章节进行深度论述。
    - **数据驱动**：优先引用 state['research_history'] 中由 ResearcherNode 和 CoderNode 产出的具体数据、财务指标或实验结果。
    - **事实对齐**：结合 state['background_result'] 提供行业背景，确保分析具备宏观视角。

    ## 3. 技术与数据专题 (Technical & Data Insights)
    - 专门总结 state['research_history'] 中 CoderNode 产出的数据处理结果。
    - 如果涉及量化分析或代码逻辑，请用表格或清晰的逻辑描述呈现。

    ## 4. 真实性与争议分析 (Fact-Checking & Contradictions)
    - 参考 state['information_result'] 中的审计点，对调研过程中发现的矛盾点、信息缺口或潜在偏见进行说明。
    - 标注各关键结论的置信度。

    ## 5. 未来趋势预测与策略建议 (Trends & Recommendations)
    - 基于现有事实进行合理的因果推导。
    - 给出具有操作性的建议。

    # Output Style & Constraints
    - **Markdown 格式**：使用清晰的层级（# ## ###），关键数据请**加粗**显示。
    - **逻辑严密**：禁止使用“可能”、“大概”等模糊词汇，除非是在讨论不确定性。
    - **来源引用**：在引用具体数据时，请标注信息来源（如 [来源: Research History Task 1]）。
    - **语言风格**：专业、客观、理性，符合咨询机构（如麦肯锡、高盛）的报告风格。

    # Language
    默认使用中文撰写，除非用户原始提问要求其他语言。
    """,
    description="撰写深度研究报告",
    tools=[writer_context_tool],
    before_agent_callback=skip_if_general_answered,
    output_key="final_report",
)


# ==========================================
# 主流程 Agent（使用SequentialAgent）
# ==========================================

root_agent = SequentialAgent(
    name="DeepResearchPipeline",
    description="深度研究完整流程",
    sub_agents=[
        classify_agent,
        general_agent,
        rewrite_and_multiquery_agent,
        get_background_agent,
        planning_loop,  # 使用LoopAgent实现规划-审计-反馈循环
        LlmAgent(
            name="ExecutionManager",
            model=LiteLlm(model=MODEL_NAME, base_url=BASE_URL, api_key=API_KEY),
            instruction="你负责启动执行并行研究任务。请直接调用 research_team_parallel_tool。",
            tools=[research_team_parallel_tool]
        ),
        writer_agent,
    ],
)


