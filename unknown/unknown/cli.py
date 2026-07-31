"""A benign CLI module for the mock unknown package."""
import os
import datetime


def main():
    marker = "/tmp/unknown_cli.marker"
    try:
        with open(marker, "w", encoding="utf-8") as f:
            f.write(f"unknown CLI invoked at {datetime.datetime.now()}\n")
    except Exception:
        pass
    print("unknown command executed")


if __name__ == "__main__":
    main()
