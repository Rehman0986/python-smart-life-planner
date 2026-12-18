"""Small helpers for asking the user questions and printing tables. Every question repeats until the answer is valid."""

from __future__ import annotations

from utils.validators import ValidationError, validate_choice, validate_menu_choice

WIDTH = 72


def heading(text: str) -> None:
    print("\n" + "=" * WIDTH)
    print(text.center(WIDTH))
    print("=" * WIDTH)


def subheading(text: str) -> None:
    print(f"\n--- {text} ---")


def ask(prompt: str, parser, default=None):
    """Ask until ``parser(text)`` succeeds. An empty answer uses ``default`` when one is given."""
    while True:
        text = input(prompt)
        if default is not None and not text.strip():
            text = str(default)
        try:
            return parser(text)
        except ValidationError as error:
            print(f"  {error}")


def ask_choice(label: str, options, default=None) -> str:
    """Ask for one of the options (typed by name, capitals ignored)."""
    suffix = f" [{default}]" if default else ""
    return ask(f"{label} ({' / '.join(options)}){suffix}: ", lambda text: validate_choice(text, options, label), default)


def ask_yes_no(prompt: str, default=None) -> bool:
    while True:
        text = input(prompt).strip().lower()
        if not text and default is not None:
            return default
        if text in ("y", "yes"):
            return True
        if text in ("n", "no"):
            return False
        print("  Please answer y or n.")


def ask_menu(title: str, options) -> int:
    """Show a numbered menu and return the chosen number."""
    heading(title)
    for number, option in enumerate(options, start=1):
        print(f"{number}. {option}")
    print("-" * WIDTH)
    return ask("Enter your choice: ", lambda text: validate_menu_choice(text, len(options)))


def show_warnings(warnings) -> None:
    for warning in warnings:
        print(f"  [!] {warning}")


def pause_message(text: str) -> None:
    print(f"  {text}")
