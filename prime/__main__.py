"""Allow ``python3 -m prime`` to launch Kali Forge Prime."""

from .app import main

if __name__ == "__main__":
    raise SystemExit(main())
