"""Start or stop portable PostgreSQL safely on Windows paths containing special chars."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PG_CTL = ROOT / ".pgsql" / "pgsql" / "bin" / "pg_ctl.exe"
DATA_DIR = ROOT / ".pgsql" / "data"
LOG_FILE = ROOT / ".pgsql" / "postgres.log"


def main():
    action = sys.argv[1] if len(sys.argv) > 1 else "status"
    if not PG_CTL.exists():
        print(f"Portable PostgreSQL not found at {PG_CTL}. Run: python scripts/setup_postgres.py")
        sys.exit(1)

    if action == "start":
        st = subprocess.run([str(PG_CTL), "-D", str(DATA_DIR), "status"], capture_output=True, text=True)
        if st.returncode == 0:
            print("PostgreSQL is already running.")
            return
        subprocess.run([str(PG_CTL), "-D", str(DATA_DIR), "-l", str(LOG_FILE), "-w", "start"], check=True)
        print("Portable PostgreSQL started.")
    elif action == "stop":
        st = subprocess.run([str(PG_CTL), "-D", str(DATA_DIR), "status"], capture_output=True, text=True)
        if st.returncode != 0:
            print("PostgreSQL is not running.")
            return
        subprocess.run([str(PG_CTL), "-D", str(DATA_DIR), "-m", "fast", "-w", "stop"], check=True)
        print("Portable PostgreSQL stopped.")
    elif action == "status":
        sys.exit(subprocess.run([str(PG_CTL), "-D", str(DATA_DIR), "status"]).returncode)
    else:
        print("Usage: python scripts/pg_control.py [start|stop|status]")
        sys.exit(1)


if __name__ == "__main__":
    main()
