"""Deployment-safe GUI launcher (keeps package-relative imports intact)."""

from __future__ import annotations

from offline_writing_assistant.app import main

if __name__ == "__main__":
    raise SystemExit(main())
