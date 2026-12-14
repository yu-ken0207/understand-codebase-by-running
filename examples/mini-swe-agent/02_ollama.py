"""Scenario 2: a real LLM (Ollama).

The only difference from scenario 1 is that the Model is LitellmModel; Agent and Environment are unchanged.
It also goes through query() and _parse_actions() in litellm_model.py, so you can see a real answer turned into actions.
Answers differ every run; pausing at a breakpoint is fine (nothing is waiting on the API while you pause).
"""

import os
from pathlib import Path

import yaml

from minisweagent import package_dir
from minisweagent.agents.default import DefaultAgent
from minisweagent.environments.local import LocalEnvironment
from minisweagent.models.litellm_model import LitellmModel

HERE = Path(__file__).parent
SANDBOX = HERE / "sandbox"
MODEL = os.getenv("LEARN_MODEL", "ollama_chat/gpt-oss:20b")
API_BASE = os.getenv("LEARN_API_BASE", "http://localhost:11434")


def main():
    SANDBOX.mkdir(exist_ok=True)
    agent_config = yaml.safe_load((package_dir / "config" / "mini.yaml").read_text())["agent"]
    agent_config.pop("mode", None)
    agent_config["step_limit"] = 10  # small models may never submit, so cap the steps
    agent = DefaultAgent(
        LitellmModel(
            model_name=MODEL,
            model_kwargs={"api_base": API_BASE},
            cost_tracking="ignore_errors",  # local models have no price table; cost is recorded as 0
        ),
        LocalEnvironment(cwd=str(SANDBOX), timeout=30),
        **agent_config,
        output_path=HERE / "out" / "02_ollama.traj.json",
    )
    result = agent.run("Create fib.py that prints the first 10 Fibonacci numbers, run it, then submit.")
    print("\n=== done ===")
    print("exit_status:", result.get("exit_status"))
    print("API calls:", agent.n_calls)
    print("messages:", len(agent.messages))


if __name__ == "__main__":
    main()
