"""For development: the client that starts again whenever you save its code.

Run from the project root: python -m client.dev [--server ws://host:8000/]
"""
import subprocess
import sys

from watchfiles import PythonFilter, watch

FOLDERS = ("client", "shared")


def start_client() -> subprocess.Popen:
    return subprocess.Popen([sys.executable, "-m", "client.main", *sys.argv[1:]])


def main() -> None:
    client = start_client()
    try:
        # Without changes, the loop still turns every half a second, with an empty `changes`.
        for changes in watch(
            *FOLDERS, watch_filter=PythonFilter(), yield_on_timeout=True, rust_timeout=500,
            raise_interrupt=False,  # Ctrl+C just ends the loop
        ):
            if changes:
                print("The code has changed, restarting the client...", flush=True)
                client.terminate()
                client.wait()
                client = start_client()
            elif client.poll() == 0:
                break  # you closed the window
            # Any other exit code means an error in the code: wait until it is fixed.
    finally:
        client.terminate()


if __name__ == "__main__":
    main()
