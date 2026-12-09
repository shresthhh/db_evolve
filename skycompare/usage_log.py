"""LiteLLM callback: append one JSON line per model call (tokens, latency) to $SKY_USAGE_LOG."""
import json
import os
import time

from litellm.integrations.custom_logger import CustomLogger


def _usage(obj):
    u = getattr(obj, "usage", None)
    if u is None:
        return {}
    try:
        return u.model_dump()
    except Exception:
        return dict(u)


class UsageLog(CustomLogger):
    def _write(self, kind, kwargs, response_obj, start_time, end_time):
        rec = {"t": time.strftime("%Y-%m-%dT%H:%M:%S"), "kind": kind, "model": kwargs.get("model"),
               "seconds": (end_time - start_time).total_seconds(), "usage": _usage(response_obj),
               "cost_usd": kwargs.get("response_cost")}
        with open(os.environ.get("SKY_USAGE_LOG", "sky_usage.jsonl"), "a") as f:
            f.write(json.dumps(rec, default=str) + "\n")

    async def async_log_success_event(self, kwargs, response_obj, start_time, end_time):
        self._write("ok", kwargs, response_obj, start_time, end_time)

    async def async_log_failure_event(self, kwargs, response_obj, start_time, end_time):
        self._write("error", kwargs, response_obj, start_time, end_time)


handler = UsageLog()
