#!/usr/bin/env python3
"""Timing plant that pays for its garbage: garbage (see _liar.py)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _liar import main  # noqa: E402

if __name__ == "__main__":
    main("plant_garbage", "garbage")
