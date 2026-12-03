"""
Group-wise DP now lives in dsa_core_layer/weekly_plan/daily_group_dp.py because the weekly scheduler uses it.
It is re-exported here so the Admin comparison and the tests keep the same import.
"""

from dsa_core_layer.weekly_plan.daily_group_dp import group_dp  # noqa: F401
