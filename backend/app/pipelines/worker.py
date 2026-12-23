"""Prefect 3 worker entrypoint for Docker/AWS me-south-1 deployment."""

import time

from app.pipelines.flows import market_eye_daily_flow


def main() -> None:
    """Run daily retention purge & sync cycle cleanly."""
    while True:
        try:
            market_eye_daily_flow(sync_open_data=True)
        except Exception as exc:  # noqa: BLE001
            print(f"[worker] cycle error logged cleanly: {exc}")
        time.sleep(3600)


if __name__ == "__main__":
    main()
