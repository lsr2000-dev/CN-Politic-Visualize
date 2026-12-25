"""Local Uvicorn supervisor for Windows terminals without console control events."""
import argparse
import subprocess
import sys
import time
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1] / "backend"


def versions():
    result = {}
    for path in (BACKEND / "app").rglob("*.py"):
        try:
            result[path] = path.stat().st_mtime_ns
        except FileNotFoundError:
            continue
    return result


def stop(worker):
    if worker.poll() is not None:
        return
    worker.terminate()
    try:
        worker.wait(timeout=5)
    except subprocess.TimeoutExpired:
        worker.kill()
        worker.wait(timeout=5)


def serve(port):
    command = [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1",
               "--port", str(port)]
    while True:
        current = versions()
        worker = subprocess.Popen(command, cwd=BACKEND)
        try:
            while worker.poll() is None:
                time.sleep(0.8)
                updated = versions()
                if current != updated:
                    time.sleep(0.4)
                    if updated == versions():
                        print(f"Application changed, restarting local worker {worker.pid}", flush=True)
                        break
            else:
                return worker.returncode
        finally:
            stop(worker)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8011)
    try:
        sys.exit(serve(parser.parse_args().port))
    except KeyboardInterrupt:
        pass
