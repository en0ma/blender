"""Execute a trusted Blender Python job in an isolated process."""
import argparse
import os
from pathlib import Path
import subprocess
import sys

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--blender", default="blender")
    p.add_argument("--script", type=Path, required=True)
    p.add_argument("--output", type=Path, default=Path("artifacts"))
    p.add_argument("--timeout", type=int, default=600)
    args = p.parse_args()
    script = args.script.resolve(strict=True)
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, BLENDER_JOB_OUTPUT=str(output))
    command = [args.blender, "--background", "--factory-startup",
               "--disable-autoexec", "--python-exit-code", "1",
               "--python", str(script)]
    with (output / "blender.log").open("w", encoding="utf-8") as log:
        try:
            result = subprocess.run(command, env=env, stdout=log,
                                    stderr=subprocess.STDOUT, timeout=args.timeout)
            code = result.returncode
        except subprocess.TimeoutExpired:
            log.write("\nBlender job timed out\n")
            code = 124
    print((output / "blender.log").read_text(errors="replace"))
    return code

if __name__ == "__main__":
    sys.exit(main())
