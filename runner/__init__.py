"""The measuring runner: records, store, planner, executor, judge.

Layers: plan -> executor -> store -> judge.
The only interfaces between them are the plan and the record.
"""
