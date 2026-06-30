"""Local Harbor agent adapters used by the demo configs."""

from harbor.agents.installed.base import CliFlag
from harbor.agents.installed.claude_code import ClaudeCode


class ClaudeCodeWithPluginDir(ClaudeCode):
    """Claude Code adapter that allows loading a session plugin directory."""

    CLI_FLAGS = [
        *ClaudeCode.CLI_FLAGS,
        CliFlag("plugin_dir", cli="--plugin-dir", type="str"),
    ]
