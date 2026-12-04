import posixpath
import shlex
from dataclasses import dataclass

BLOCKED_PATTERNS: tuple[str, ...] = (
    "mkfs",
    "dd if=",
    ":(){",
    "shutdown",
    "reboot",
    "poweroff",
    "chmod -R 777 /",
    "> /dev/sd",
)


def _is_recursive_force_root_delete(command: str) -> bool:
    lexer = shlex.shlex(command, posix=True, punctuation_chars=";&|")
    lexer.whitespace_split = True
    tokens = list(lexer)

    for token in tokens:
        if (
            token != command
            and "rm" in token
            and any(char.isspace() for char in token)
            and _is_recursive_force_root_delete(token)
        ):
            return True

    for index, token in enumerate(tokens):
        if token != "rm":
            continue

        recursive = False
        force = False
        operands: list[str] = []
        parsing_options = True
        for argument in tokens[index + 1 :]:
            if argument in {";", "&&", "||", "&", "|"}:
                break
            if parsing_options and argument == "--":
                parsing_options = False
                continue
            if parsing_options and argument.startswith("--"):
                recursive = recursive or argument == "--recursive"
                force = force or argument == "--force"
                continue
            if parsing_options and argument.startswith("-") and argument != "-":
                recursive = recursive or "r" in argument[1:]
                force = force or "f" in argument[1:]
                continue
            parsing_options = False
            operands.append(argument)

        if recursive and force and any(_targets_root(operand) for operand in operands):
            return True

    return False


def _targets_root(operand: str) -> bool:
    if posixpath.normpath(operand) in {"/", "//"}:
        return True
    return operand.startswith("/") and operand.count("/") == 1 and any(
        character in operand for character in "*?["
    )


@dataclass
class InterventionState:
    fix_approved: bool = False


def is_command_safe(command: str) -> tuple[bool, str]:
    normalized = " ".join(command.strip().split())
    if not normalized:
        return False, "Empty command is not allowed."
    try:
        if _is_recursive_force_root_delete(normalized):
            return False, "Blocked dangerous pattern: recursive forced deletion of root."
    except ValueError:
        return False, "Command could not be parsed safely."
    for pattern in BLOCKED_PATTERNS:
        if pattern in normalized:
            return False, f"Blocked dangerous pattern: '{pattern}'"
    return True, "OK"
