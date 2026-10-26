"""Run checked-in interactive Harbor configs with credential and artifact helpers."""
import argparse
import subprocess
import sys

from check import ROOT, TASKS
from run_benchmark import MODELS


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", choices=[*TASKS, "all"])
    models_by_agent = {config: model for model, (config, _) in MODELS.items()}
    parser.add_argument("--agent", choices=models_by_agent, default="claude-code")
    parser.add_argument("--skip-judge", action="store_true",
                        help="Skip the additional explanation judge; synthetic user remains Sonnet")
    args = parser.parse_args()
    command = [sys.executable, str(ROOT / "scripts/run_interactive_benchmark.py"),
               models_by_agent[args.agent], "--jobs", "1"]
    if args.task != "all":
        command += ["--task", args.task]
    if args.skip_judge:
        command.append("--skip-judge")
    subprocess.run(command, cwd=ROOT, check=True)


if __name__ == "__main__":
    main()
