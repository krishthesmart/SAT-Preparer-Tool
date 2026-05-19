from __future__ import annotations

import argparse
from pathlib import Path

from sat_agent.web_app import run_server


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the SAT Practice Agent web UI")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--papers", default="data/papers")
    parser.add_argument("--static", default="web_static")
    args = parser.parse_args()

    run_server(
        host=args.host,
        port=args.port,
        papers_dir=Path(args.papers),
        static_dir=Path(args.static),
    )


if __name__ == "__main__":
    main()
