"""Scenario 1: a scripted model (no LLM needed).

The model's answers are fixed, so every run is the same and you can pause as long as you like.
The script has 4 turns:
  1. the model calls bash: ls -la
  2. the model makes a format error (no tool call): FormatError, and the error goes back to the model
  3. the model calls bash: create hello.py and run it
  4. the model submits COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT: Submitted, and the loop ends
"""

import json
from pathlib import Path

import yaml

from minisweagent import package_dir
from minisweagent.agents.default import DefaultAgent
from minisweagent.environments.local import LocalEnvironment
from minisweagent.exceptions import FormatError
from minisweagent.models.test_models import DeterministicToolcallModel

HERE = Path(__file__).parent
SANDBOX = HERE / "sandbox"


def bash_call(call_id: str, thought: str, command: str) -> dict:
    """An assistant message in which the model decides to call bash (OpenAI tool call format)."""
    return {
        "role": "assistant",
        "content": thought,
        "tool_calls": [
            {
                "id": call_id,
                "type": "function",
                "function": {"name": "bash", "arguments": json.dumps({"command": command})},
            }
        ],
        "extra": {"actions": [{"command": command, "tool_call_id": call_id}], "cost": 0.01},
    }


SCRIPT = [
    bash_call("call_1", "Let me see what is in the folder.", "ls -la"),
    # the model forgets to call a tool this turn: the real LitellmModel raises the same exception in parse_toolcall_actions
    {"format_error": True},
    bash_call(
        "call_3",
        "Create hello.py and run it to check.",
        "printf 'print(\"hello harness\")\\n' > hello.py && python3 hello.py",
    ),
    bash_call("call_4", "Done, submitting.", "echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT && cat hello.py"),
]


class ScriptedModel(DeterministicToolcallModel):
    """Answers from the script; on a format_error marker it raises FormatError, as a real model would."""

    def query(self, messages, **kwargs):
        if self.config.outputs[self.current_index + 1].get("format_error"):
            self.current_index += 1
            raise FormatError(
                {
                    "role": "user",
                    "content": "No tool calls found in the response. Every response MUST include at least one tool call.",
                    "extra": {"interrupt_type": "FormatError", "cost": 0.01},
                }
            )
        return super().query(messages, **kwargs)


def main():
    SANDBOX.mkdir(exist_ok=True)
    agent_config = yaml.safe_load((package_dir / "config" / "mini.yaml").read_text())["agent"]
    agent_config.pop("mode", None)  # mode only exists on InteractiveAgent
    agent = DefaultAgent(
        ScriptedModel(outputs=SCRIPT),
        LocalEnvironment(cwd=str(SANDBOX)),
        **agent_config,
        output_path=HERE / "out" / "01_scripted.traj.json",
    )
    result = agent.run("Create hello.py in the current folder that prints hello harness, and run it")
    print("\n=== done ===")
    print("exit_status:", result.get("exit_status"))
    print("submission:", result.get("submission"))
    print("messages:", len(agent.messages))


if __name__ == "__main__":
    main()
