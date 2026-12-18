"""Start the Smart Life Planner web app.

    python run_web.py                 -> http://127.0.0.1:5000
    python run_web.py --port 8080
    python run_web.py --host 0.0.0.0  (visible to other devices on your network)
"""

import argparse

from web.app import create_app


def main() -> None:
    parser = argparse.ArgumentParser(description="Smart Life Planner web app")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5000)
    parser.add_argument("--debug", action="store_true", help="auto-reload while developing (never in production)")
    options = parser.parse_args()
    app = create_app()
    print(f"\n  Smart Life Planner is running at http://{options.host}:{options.port}\n  Press Ctrl+C to stop.\n")
    app.run(host=options.host, port=options.port, debug=options.debug)


if __name__ == "__main__":
    main()
