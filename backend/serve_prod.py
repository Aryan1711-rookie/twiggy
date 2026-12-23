"""Render launch command. Use one worker for in-memory Genie conversations."""
import os
import subprocess
import sys

def main():
    port = int(os.environ.get("PORT", "10000"))
    os.environ.setdefault("MCP_URL", f"http://127.0.0.1:{port}/mcp")
    if os.environ.get("TWIGGY_RUN_MIGRATIONS", "1") == "1":
        subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], check=True)
    os.execv(sys.executable, [
        sys.executable, "-m", "uvicorn", "app.main:app",
        "--host", "0.0.0.0", "--port", str(port), "--workers", "1",
    ])

if __name__ == "__main__":
    main()
