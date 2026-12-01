from common.chart import AGW_CHART
from common.chart import template as _template

AGW_BASE = "--set agw.hostname=gw.example.com"


def _agentgateway_env(extra_args=""):
    docs = _template(f"{AGW_BASE} {extra_args}", chart=AGW_CHART)
    (deployment,) = [doc for doc in docs if doc["kind"] == "Deployment"]
    containers = deployment["spec"]["template"]["spec"]["containers"]
    (agentgateway,) = [c for c in containers if c["name"] == "agw-agentgateway"]
    return {e["name"]: e.get("value") for e in agentgateway["env"]}


# By default agentgateway samples none of its allocations, so it spends no CPU
# on a heap profile.
def test_heap_profiling_is_off_by_default():
    # Render the chart with the default values.
    env = _agentgateway_env()

    # A sample rate of 0 turns the sampling off.
    assert env["PPROF_ALLOC_SAMPLE_RATE"] == "0"


# Turned on, agentgateway samples at the rate it picks itself.
def test_heap_profiling_keeps_the_agentgateway_rate():
    # Render the chart with heap profiling on.
    env = _agentgateway_env("--set agw.agentgateway.heapProfiling=true")

    # No sample rate is set.
    assert "PPROF_ALLOC_SAMPLE_RATE" not in env


# 'helm upgrade --reuse-values' from a release made before the switch existed
# carries no 'agw.agentgateway.heapProfiling'; a null removes it the same way.
# Heap profiling is off.
def test_missing_heap_profiling_value_keeps_it_off():
    # Render the chart without the key.
    env = _agentgateway_env("--set agw.agentgateway.heapProfiling=null")

    # The sampling is off.
    assert env["PPROF_ALLOC_SAMPLE_RATE"] == "0"
