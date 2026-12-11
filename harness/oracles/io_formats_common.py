"""Shared by the io_formats oracle scripts (manifest/io_formats.yaml), which are
units (harness/unit.py): every entry runs on the fixture `pair` only (`only_on`),
since the cases are file texts and do not use the fixture graph. A script has
a hard time limit of TIME_LIMIT seconds on its whole run, which the unit loop
enforces (signal.alarm)."""

TIME_LIMIT = 600
