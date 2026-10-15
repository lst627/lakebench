import argparse
import json
from pathlib import Path
import re
import subprocess


def control_command(project, job, trial, message, node_local=False):
    if not str(job).isdigit() or not re.fullmatch(r"[a-z0-9][a-z0-9-]*", trial):
        raise ValueError("Use a numeric job ID and a safe trial identifier")
    if message not in {"ready", "continue", "q"} and not isinstance(json.loads(message), dict):
        raise ValueError("Control input must be an action object, ready, continue, or q")
    if len((message + "\n").encode()) > 4096:
        raise ValueError("Control message exceeds the atomic FIFO write limit")
    if node_local:
        return ["srun", f"--jobid={job}", "--overlap", "--ntasks=1", "--cpus-per-task=1",
                "--time=00:01:00", "python3", str(Path(project).resolve() / 'scripts/cluster_control_endpoint.py'),
                'send', str(job), trial, message]
    control = Path(project).resolve() / "runs" / "controls" / trial / "input.fifo"
    writer = (
        "import os,sys; "
        "descriptor=os.open(sys.argv[1],os.O_WRONLY|os.O_NONBLOCK); "
        "os.write(descriptor,(sys.argv[2]+'\\n').encode()); os.close(descriptor)"
    )
    return ["srun", f"--jobid={job}", "--overlap", "--ntasks=1", "--cpus-per-task=1",
            "--time=00:01:00", "python3", "-c", writer, str(control), message]


def main():
    parser = argparse.ArgumentParser(description="Send a launch-only control on the allocated node, not through a cross-node FIFO")
    parser.add_argument("job")
    parser.add_argument("trial")
    parser.add_argument("message")
    parser.add_argument("--node-local", action="store_true", help="For controls started with the node-local transport; never automatically resend via another transport")
    args = parser.parse_args()
    project = Path(__file__).resolve().parents[1]
    subprocess.run(control_command(project, args.job, args.trial, args.message, args.node_local), check=True, timeout=75)


if __name__ == "__main__":
    main()
