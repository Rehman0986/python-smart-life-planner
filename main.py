"""Smart Life Planner: Pakistan trip planner and monthly budget manager.

Run:  python main.py
      python main.py --data-dir C:\\path\\to\\my_private_data     (keep your own data outside the repository)
"""

import argparse

from cli.app import SmartLifePlanner
from utils.data_manager import DataManager


def main(arguments=None) -> None:
    parser = argparse.ArgumentParser(description="Smart Life Planner")
    parser.add_argument("--data-dir", help="folder that holds data/, config/ and reports/ (default: this project)")
    options = parser.parse_args(arguments)
    try:
        SmartLifePlanner(DataManager(options.data_dir)).run()
    except (KeyboardInterrupt, EOFError):
        print("\nProgram interrupted. Goodbye!")


if __name__ == "__main__":
    main()
