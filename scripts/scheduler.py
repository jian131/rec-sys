from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger
from dotenv import load_dotenv


ROOT = Path(__file__).resolve().parents[1]


def env_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except ValueError:
        return default


def run_pipeline() -> None:
    command = [
        sys.executable,
        str(ROOT / "scripts" / "run_daily_pipeline.py"),
        "--execute",
        "--translation-limit",
        str(env_int("PIPELINE_TRANSLATION_LIMIT", 25)),
    ]
    print(f"[SCHEDULER] Starting daily pipeline: {' '.join(command)}", flush=True)
    completed = subprocess.run(command, cwd=ROOT, check=False)
    print(f"[SCHEDULER] Pipeline exit_code={completed.returncode}", flush=True)


def main() -> None:
    load_dotenv(ROOT / ".env")
    timezone_name = os.getenv("PIPELINE_TIMEZONE", "Asia/Bangkok")
    hour = env_int("PIPELINE_DAILY_HOUR", 2)
    minute = env_int("PIPELINE_DAILY_MINUTE", 0)
    scheduler = BlockingScheduler(timezone=timezone_name)
    trigger = CronTrigger(hour=hour, minute=minute, timezone=timezone_name)
    scheduler.add_job(
        run_pipeline,
        trigger,
        id="hybridrec_daily_pipeline",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
        misfire_grace_time=3600,
    )
    print(
        f"[SCHEDULER] HybridRec daily pipeline scheduled at {hour:02d}:{minute:02d} "
        f"timezone={timezone_name}",
        flush=True,
    )
    if os.getenv("PIPELINE_RUN_ON_STARTUP", "0") == "1":
        run_pipeline()
    scheduler.start()


if __name__ == "__main__":
    main()
