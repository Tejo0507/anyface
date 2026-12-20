from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field

from anyface.spec import FunctionSpec, Param, option_name

SHELLS = ("bash", "zsh", "powershell")
SERVER_FLAGS = ("--web", "--api", "--mcp")
# The name used for "a server flag was seen", where the server's own options are offered.
SERVE = "--serve"
# Words outside this set could break out of the quotes in a script, so such choices are left out.
SAFE_WORD = re.compile(r"[A-Za-z0-9._:/@+=-]+")


@dataclass
class Words:
    # What to offer after a command: its options, and the choices after an option or for a positional.
    options: list[str] = field(default_factory=lambda: ["--help"])
    values: dict[str, list[str]] = field(default_factory=dict)
    positional: list[str] = field(default_factory=list)

    @property
    def all(self) -> list[str]:
        return self.options + self.positional


def completion_script(specs: list[FunctionSpec], prog: str, shell: str, server_options: list[str]) -> str:
    commands = {"" if len(specs) == 1 else spec.cli_name: command_words(spec) for spec in specs}
    top = commands[""].all if len(specs) == 1 else [*commands, "--help"]
    commands[""] = Words(options=[*top, *SERVER_FLAGS], values=commands.get("", Words()).values)
    commands[SERVE] = Words(options=server_options)
    if shell == "bash":
        return bash_script(commands, prog)
    if shell == "zsh":
        return zsh_script(commands, prog)
    return powershell_script(commands, prog)


def command_words(spec: FunctionSpec) -> Words:
    words = Words()
    for param in spec.params:
        if param.kind == "model":
            for item in param.fields:
                add_option(words, item, option_name(item, param))
        elif param.required and param.kind not in ("bool", "dict"):
            words.positional.extend(choice_words(param))
        else:
            add_option(words, param, option_name(param))
    return words


def add_option(words: Words, param: Param, flag: str) -> None:
    words.options.append(flag)
    if param.kind == "bool":
        words.options.append("--no-" + flag[2:])
    elif choice_words(param):
        words.values[flag] = choice_words(param)


def choice_words(param: Param) -> list[str]:
    if param.kind != "choice" and not (param.kind == "list" and param.item_kind == "choice"):
        return []
    return [label for label in param.choice_labels if SAFE_WORD.fullmatch(label)]


def function_name(prog: str) -> str:
    return "_anyface_" + re.sub(r"\W", "_", prog)


def shell_cases(commands: dict[str, Words], assign: Callable[[list[str]], str]) -> tuple[str, str, str]:
    # The pieces both bash and zsh use: the line that spots a command name, the choices after an option,
    # and the words for each command.
    names = "|".join(name for name in commands if name and name != SERVE)
    # A single function has no command names, so no word picks a command.
    pick = f'            {names}) [[ -z "$command" ]] && command="$word" ;;\n' if names else ""
    values = "".join(
        f'        "{name}|{flag}") {assign(choices)} ;;\n'
        for name, words in commands.items()
        for flag, choices in words.values.items()
    )
    per_command = "".join(
        f'                "{name}") {assign(words.all)} ;;\n' for name, words in commands.items() if name
    )
    return pick, values, per_command + f"                *) {assign(commands[''].all)} ;;\n"


def bash_script(commands: dict[str, Words], prog: str) -> str:
    name = function_name(prog)
    pick, values, per_command = shell_cases(commands, lambda words: f'words="{" ".join(words)}"')
    return f"""# bash completion for {prog}, made by anyface. Load it in ~/.bashrc with:
#   source <({prog} --completion bash)
{name}() {{
    local cur="${{COMP_WORDS[COMP_CWORD]}}" previous="${{COMP_WORDS[COMP_CWORD-1]}}" command="" word="" words="" i
    for ((i = 1; i < COMP_CWORD; i++)); do
        word="${{COMP_WORDS[i]}}"
        case "$word" in
            --web|--api|--mcp) command="{SERVE}"; break ;;
{pick}        esac
    done
    case "$command|$previous" in
{values}        *)
            case "$command" in
{per_command}            esac ;;
    esac
    COMPREPLY=($(compgen -W "$words" -- "$cur"))
}}
complete -o default -F {name} {prog}
"""


def zsh_script(commands: dict[str, Words], prog: str) -> str:
    name = function_name(prog)
    pick, values, per_command = shell_cases(commands, lambda words: f"choices=({' '.join(words)})")
    return f"""#compdef {prog}
# zsh completion for {prog}, made by anyface. Load it in ~/.zshrc, after compinit, with:
#   source <({prog} --completion zsh)
{name}() {{
    local command="" word="" previous="${{words[CURRENT-1]}}"
    local -a choices
    for word in "${{(@)words[2,CURRENT-1]}}"; do
        case "$word" in
            --web|--api|--mcp) command="{SERVE}"; break ;;
{pick}        esac
    done
    case "$command|$previous" in
{values}        *)
            case "$command" in
{per_command}            esac ;;
    esac
    compadd -a choices || _files
}}
compdef {name} {prog}
"""


def powershell_script(commands: dict[str, Words], prog: str) -> str:
    def array(words: list[str]) -> str:
        return "@(" + ", ".join(f"'{word}'" for word in words) + ")"

    table = "\n".join(f"        '{name}' = {array(words.all)}" for name, words in commands.items())
    values = "\n".join(
        f"        '{name}|{flag}' = {array(choices)}"
        for name, words in commands.items()
        for flag, choices in words.values.items()
    )
    names = sorted({prog, prog.removesuffix(".py")})
    return f"""# PowerShell completion for {prog}, made by anyface. Load it in your $PROFILE with:
#   {prog} --completion powershell | Out-String | Invoke-Expression
Register-ArgumentCompleter -Native -CommandName {", ".join(f"'{item}'" for item in names)} -ScriptBlock {{
    param($wordToComplete, $commandAst, $cursorPosition)
    $commands = @{{
{table}
    }}
    $values = @{{
{values}
    }}
    $words = @($commandAst.CommandElements | Select-Object -Skip 1 | ForEach-Object {{ $_.ToString() }})
    if ($wordToComplete) {{ $words = @($words | Select-Object -SkipLast 1) }}
    $command = ''
    foreach ($word in $words) {{
        if ($word -in '--web', '--api', '--mcp') {{ $command = '{SERVE}'; break }}
        if (-not $command -and $word -notlike '-*' -and $commands.ContainsKey($word)) {{ $command = $word }}
    }}
    $previous = if ($words.Count) {{ $words[-1] }} else {{ '' }}
    $choices = $values["$command|$previous"]
    if (-not $choices) {{ $choices = $commands[$command] }}
    $choices | Where-Object {{ $_ -like "$wordToComplete*" }} | ForEach-Object {{
        [System.Management.Automation.CompletionResult]::new($_, $_, 'ParameterValue', $_)
    }}
}}
"""
