"""Build and run a private demo with no database, credentials or external services."""

import argparse
import os
import shutil
import subprocess

import uvicorn

from app.api import WEBSITE, create_app
from app.settings import FRONTEND, Settings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--skip-build", action="store_true", help="Use a previously built website")
    args = parser.parse_args()
    if not args.skip_build:
        if not (FRONTEND / "package.json").is_file():
            parser.error(f"Frontend missing at {FRONTEND}. Set FRONTEND_DIR to the frontend folder.")
        npm = shutil.which("npm")
        if not npm:
            parser.error("Install Node.js with npm first.")
        if not (FRONTEND / "node_modules").exists():
            subprocess.run([npm, "ci"], cwd=FRONTEND, check=True)
        env = dict(os.environ, VITE_DATA_MODE="legacy", VITE_API_BASE_URL="/")
        subprocess.run([npm, "run", "build"], cwd=FRONTEND, check=True, env=env)
    if not (WEBSITE / "index.html").is_file():
        parser.error("Website missing. Run without --skip-build.")
    uvicorn.run(create_app(Settings()), host="127.0.0.1", port=args.port, access_log=False)


if __name__ == "__main__":
    main()
