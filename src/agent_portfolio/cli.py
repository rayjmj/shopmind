"""命令行入口：uv run agent-portfolio serve [--reload]"""

import argparse

import uvicorn

from agent_portfolio.core.config import settings


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="agent-portfolio", description="LangGraph 演示服务"
    )
    subparsers = parser.add_subparsers(dest="command")
    serve = subparsers.add_parser("serve", help="启动 API 服务（默认行为）")
    serve.add_argument("--reload", action="store_true", help="开发模式热重载")
    args = parser.parse_args()

    uvicorn.run(
        "agent_portfolio.main:app",
        host=settings.host,
        port=settings.port,
        reload=getattr(args, "reload", False),
        # 收到 SIGTERM 后等待在途请求完成，配合 K8s 的 preStop / 宽限期
        timeout_graceful_shutdown=settings.shutdown_timeout_seconds,
    )
