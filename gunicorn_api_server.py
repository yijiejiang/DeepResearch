#!/usr/bin/env python3
"""
Gunicorn 启动脚本，用于生产环境部署 ADK API 服务器。

该脚本提供了与 `adk api_server` 相同的功能，但使用 Gunicorn 作为 WSGI 服务器
而不是 Uvicorn，提供更好的生产环境性能和稳定性。

示例使用方法:
  python gunicorn_api_server.py --port 8000 path/to/agents_dir
  python gunicorn_api_server.py --host 0.0.0.0 --workers 4 --threads 2 path/to/agents_dir
"""

import argparse
import logging
import os
import sys
from pathlib import Path

import uvicorn  # 保留用于配置参考
from google.adk.cli.fast_api import get_fast_api_app
from google.adk.cli.utils import logs
from google.adk.cli.utils import envs


# 全局变量，用于保存应用实例
app = None


def parse_args():
    """解析命令行参数"""
    parser = argparse.ArgumentParser(
        description="启动 ADK API 服务器（使用 Gunicorn）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python gunicorn_api_server.py --port 8000 path/to/agents_dir
  python gunicorn_api_server.py --host 0.0.0.0 --workers 4 --threads 2 path/to/agents_dir
        """,
    )

    # 代理目录
    parser.add_argument(
        "agents_dir",
        type=Path,
        help="代理目录，每个子目录是一个包含 __init__.py 和 agent.py 的代理",
        default=Path.cwd(),
        nargs="?",
    )

    # Gunicorn 服务器配置
    parser.add_argument(
        "--host",
        type=str,
        default="127.0.0.1",
        help="服务器绑定主机（默认: 127.0.0.1）",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8086,
        help="服务器绑定端口（默认: 8000）",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=4,
        help="工作进程数（默认: 4）",
    )
    parser.add_argument(
        "--threads",
        type=int,
        default=2,
        help="每个工作进程的线程数（默认: 2）",
    )
    parser.add_argument(
        "--worker-class",
        type=str,
        default="uvicorn.workers.UvicornWorker",
        help="工作进程类型（默认: uvicorn.workers.UvicornWorker）",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=30,
        help="工作进程超时时间（秒，默认: 30）",
    )
    parser.add_argument(
        "--keep-alive",
        type=int,
        default=2,
        help="保持连接时间（秒，默认: 2）",
    )
    parser.add_argument(
        "--access-log",
        type=str,
        help="访问日志文件路径（默认: 标准输出）",
    )
    parser.add_argument(
        "--error-log",
        type=str,
        help="错误日志文件路径（默认: 标准输出）",
    )
    parser.add_argument(
        "--log-level",
        type=str,
        choices=["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"],
        default="INFO",
        help="日志级别（默认: INFO）",
    )

    # ADK 服务配置
    parser.add_argument(
        "--session-service-uri",
        type=str,
        help="会话服务 URI（可选，默认使用内存会话服务）",
    )
    parser.add_argument(
        "--artifact-service-uri",
        type=str,
        help=" artifact 服务 URI（可选，默认使用本地文件存储）",
    )
    parser.add_argument(
        "--memory-service-uri",
        type=str,
        help="内存服务 URI（可选）",
    )
    parser.add_argument(
        "--eval-storage-uri",
        type=str,
        help="评估存储 URI（可选，支持 gs:// 协议）",
    )
    parser.add_argument(
        "--allow-origins",
        type=str,
        action="append",
        help="允许的 CORS 源（可选，可多次指定）",
    )
    parser.add_argument(
        "--url-prefix",
        type=str,
        help="URL 路径前缀（可选，如 /api/v1）",
    )
    parser.add_argument(
        "--trace-to-cloud",
        action="store_true",
        help="启用云跟踪（可选）",
    )
    parser.add_argument(
        "--otel-to-cloud",
        action="store_true",
        help="启用 OpenTelemetry 云集成（可选，实验功能）",
    )
    parser.add_argument(
        "--a2a",
        action="store_true",
        help="启用 A2A 端点（可选）",
    )
    parser.add_argument(
        "--reload-agents",
        action="store_true",
        help="启用代理热重载（可选）",
    )
    parser.add_argument(
        "--extra-plugins",
        type=str,
        action="append",
        help="额外插件类或实例（可选，逗号分隔）",
    )

    return parser.parse_args()


def create_app_with_default_args(agents_dir=None):
    """使用默认参数创建 FastAPI 应用实例"""
    # 创建默认参数
    class DefaultArgs:
        def __init__(self):
            self.agents_dir = agents_dir or Path.cwd()
            self.session_service_uri = None
            self.artifact_service_uri = None
            self.memory_service_uri = None
            self.eval_storage_uri = None
            # 默认允许来自前端应用的跨域请求
            self.allow_origins = ["http://localhost:3456"]
            self.web = False
            self.trace_to_cloud = False
            self.otel_to_cloud = False
            self.a2a = False
            self.host = "127.0.0.1"
            self.port = 8000
            self.url_prefix = None
            self.reload_agents = False
            self.extra_plugins = []
            self.log_level = "INFO"

    # 配置日志
    logs.setup_adk_logger(logging.INFO)

    # 加载环境变量
    if agents_dir:
        envs.load_dotenv_for_agent(os.path.basename(agents_dir), str(agents_dir))

    # 创建 FastAPI 应用
    global app
    app = get_fast_api_app(
        agents_dir=str(DefaultArgs().agents_dir),
        session_service_uri=DefaultArgs().session_service_uri,
        artifact_service_uri=DefaultArgs().artifact_service_uri,
        memory_service_uri=DefaultArgs().memory_service_uri,
        eval_storage_uri=DefaultArgs().eval_storage_uri,
        allow_origins=["http://localhost:3000"],  # 前端Vite开发服务器实际端口
        web=DefaultArgs().web,
        trace_to_cloud=DefaultArgs().trace_to_cloud,
        otel_to_cloud=DefaultArgs().otel_to_cloud,
        a2a=DefaultArgs().a2a,
        host=DefaultArgs().host,
        port=DefaultArgs().port,
        url_prefix=DefaultArgs().url_prefix,
        reload_agents=DefaultArgs().reload_agents,
        extra_plugins=DefaultArgs().extra_plugins,
    )

    return app


def create_app(args):
    """根据参数创建 FastAPI 应用实例"""
    # 配置日志
    logs.setup_adk_logger(getattr(logging, args.log_level.upper()))

    # 加载环境变量
    if args.agents_dir:
        envs.load_dotenv_for_agent(os.path.basename(args.agents_dir), str(args.agents_dir))

    # 创建 FastAPI 应用
    global app
    app = get_fast_api_app(
        agents_dir=str(args.agents_dir),
        session_service_uri=args.session_service_uri,
        artifact_service_uri=args.artifact_service_uri,
        memory_service_uri=args.memory_service_uri,
        eval_storage_uri=args.eval_storage_uri,
        allow_origins=args.allow_origins or ["http://localhost:3000"],  # 前端Vite开发服务器实际端口
        web=False,
        trace_to_cloud=args.trace_to_cloud,
        otel_to_cloud=args.otel_to_cloud,
        a2a=args.a2a,
        host=args.host,
        port=args.port,
        url_prefix=args.url_prefix,
        reload_agents=args.reload_agents,
        extra_plugins=args.extra_plugins or [],
    )

    return app


def main():
    """主函数"""
    args = parse_args()

    # 验证代理目录
    if not args.agents_dir.is_dir():
        print(f"错误: 代理目录 '{args.agents_dir}' 不存在或不是目录")
        sys.exit(1)

    # 检查是否包含有效的代理
    agent_dirs = [d for d in args.agents_dir.iterdir() if d.is_dir() and (d / "__init__.py").exists() and (d / "agent.py").exists()]
    if not agent_dirs:
        print(f"警告: 代理目录 '{args.agents_dir}' 中未找到有效的代理（需要包含 __init__.py 和 agent.py 的子目录）")

    # 创建应用
    create_app(args)

    # 构建 Gunicorn 命令
    cmd = [
        "gunicorn",
        "-b", f"{args.host}:{args.port}",
        "--workers", str(args.workers),
        "--threads", str(args.threads),
        "--worker-class", args.worker_class,
        "--timeout", str(args.timeout),
        "--keep-alive", str(args.keep_alive),
        "--log-level", args.log_level.lower(),
    ]

    if args.access_log:
        cmd.extend(["--access-logfile", args.access_log])
    if args.error_log:
        cmd.extend(["--error-logfile", args.error_log])

    # 添加应用入口点 - 需要使用字符串格式 "module:app"
    cmd.append("gunicorn_api_server:app")

    print(f"启动 Gunicorn 服务器: {' '.join(cmd)}")
    print(f"代理目录: {args.agents_dir}")
    print(f"服务器地址: http://{args.host}:{args.port}")

    # 执行 Gunicorn 命令
    try:
        import subprocess
        subprocess.run(cmd, check=True)
    except ImportError:
        print("错误: 未找到 gunicorn，请使用 pip install gunicorn 安装")
        sys.exit(1)
    except subprocess.CalledProcessError as e:
        print(f"错误: Gunicorn 启动失败: {e}")
        sys.exit(1)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n服务器已停止")
        sys.exit(0)
    except Exception as e:
        print(f"错误: {e}")
        sys.exit(1)
else:
    # 当作为模块导入时，使用默认参数创建应用实例
    # 这样 Gunicorn 就能找到 app 属性了
    create_app_with_default_args()
