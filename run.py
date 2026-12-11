#!/usr/bin/env python3
"""Run the local Vendalyt database, Flask API, and Vite UI from one terminal."""
import os
from pathlib import Path
import shutil
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request


ROOT = Path(__file__).resolve().parent
PYTHON = ROOT / "backend/.venv/bin/python"


def main():
    os.chdir(ROOT)
    if not PYTHON.exists():
        raise RuntimeError("Create backend/.venv and install backend/requirements.txt first. See README.md.")
    if Path(sys.prefix) != ROOT / "backend/.venv":
        os.execv(str(PYTHON), [str(PYTHON), str(ROOT / "run.py")])
    if not (ROOT / "frontend/node_modules/.bin/vite").exists() or not shutil.which("npm"):
        raise RuntimeError("Run npm ci inside frontend first, and make sure Node.js/npm are installed.")
    from backend.app import create_app
    from backend.models import db
    from sqlalchemy import text
    app = create_app()
    with app.app_context():
        url = db.engine.url
        host = url.query.get("host", url.host)
        port = str(url.query.get("port", url.port or 5432))
        if host == "/private/tmp" and port == "5433" and (ROOT / ".pgdata/PG_VERSION").exists():
            pg_ctl = shutil.which("pg_ctl")
            for location in ("/opt/homebrew/opt/postgresql@17/bin/pg_ctl", "/usr/local/opt/postgresql@17/bin/pg_ctl"):
                if not pg_ctl and Path(location).exists():
                    pg_ctl = location
            if not pg_ctl:
                raise RuntimeError("PostgreSQL pg_ctl is missing. See PostgreSQL setup in README.md.")
            status = subprocess.run([pg_ctl, "-D", str(ROOT / ".pgdata"), "status"], capture_output=True)
            if status.returncode:
                subprocess.run([pg_ctl, "-D", str(ROOT / ".pgdata"), "-l", str(ROOT / ".pgdata/server.log"),
                                "-o", "-p 5433 -k /private/tmp -h ''", "start"], check=True)
        db.session.execute(text("SELECT 1 FROM categories LIMIT 1"))
    for port in (5001, 5173):
        with socket.socket() as probe:
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                probe.bind(("127.0.0.1", port))
            except OSError:
                raise RuntimeError(f"Port {port} is already in use. Stop the previous server with Ctrl+C first.") from None
    processes = []
    def stop(signum, frame):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, stop)
    try:
        processes.append(subprocess.Popen([str(PYTHON), "-m", "flask", "--app", "backend.app:create_app", "run", "--port", "5001"]))
        processes.append(subprocess.Popen([shutil.which("npm"), "run", "dev", "--", "--host", "127.0.0.1", "--port", "5173", "--strictPort"], cwd=ROOT / "frontend", start_new_session=True))
        deadline = time.monotonic() + 20
        for endpoint in ("http://127.0.0.1:5001/api/health", "http://127.0.0.1:5173"):
            while True:
                if any(process.poll() is not None for process in processes):
                    raise RuntimeError("A development server exited. Check its output above.")
                try:
                    with urllib.request.urlopen(endpoint, timeout=1) as response:
                        if response.status == 200:
                            break
                except (urllib.error.URLError, TimeoutError):
                    pass
                if time.monotonic() > deadline:
                    raise RuntimeError("Startup timed out. Check the database and server output.")
                time.sleep(0.2)
        print("\nVendalyt is ready: http://127.0.0.1:5173\nPress Ctrl+C once to stop Flask and Vite. Your data stays saved.\n", flush=True)
        while all(process.poll() is None for process in processes):
            time.sleep(0.5)
        raise RuntimeError("A development server stopped unexpectedly.")
    except KeyboardInterrupt:
        print("\nStopping Vendalyt. PostgreSQL remains available for the next run.", flush=True)
    finally:
        for process in processes:
            if process.poll() is None:
                if process.args[0] == shutil.which("npm"):
                    os.killpg(process.pid, signal.SIGTERM)
                else:
                    process.terminate()
        for process in processes:
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as error:
        print(f"Vendalyt could not start: {error}", file=sys.stderr)
        sys.exit(1)
    except Exception:
        print("Vendalyt could not start. Check the prerequisites, available ports, and database connection in README.md.", file=sys.stderr)
        sys.exit(1)
