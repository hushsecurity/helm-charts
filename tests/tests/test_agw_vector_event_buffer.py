import subprocess
import pytest
from common.chart import AGW_CHART
from common.chart import template as _template

AGW_BASE = "--set agw.hostname=gw.example.com"
ENV = "AGW_EVENT_REPORTING_BUFFER_MAX_BYTES"


def _vector_env(extra_args="", trace_err=True):
    docs = _template(f"{AGW_BASE} {extra_args}", chart=AGW_CHART, trace_err=trace_err)
    (deployment,) = [doc for doc in docs if doc["kind"] == "Deployment"]
    containers = deployment["spec"]["template"]["spec"]["containers"]
    (vector,) = [c for c in containers if c["name"] == "agw-vector"]
    return {e["name"]: e.get("value") for e in vector["env"]}


# By default agw-vector holds 32Mi of events until they are sent to Hush.
def test_event_buffer_default():
    # Render the chart with the default values.
    env = _vector_env()

    # vector takes the size in bytes.
    assert env[ENV] == "33554432"


# A heavier load needs a larger buffer.
def test_event_buffer_is_configurable():
    # Render the chart with a larger buffer.
    env = _vector_env("--set agw.vector.eventBufferSize=64Mi")

    # vector takes the size in bytes.
    assert env[ENV] == "67108864"


# vector does not start with a size it cannot read or with a size of 0, so the
# chart refuses both.
@pytest.mark.parametrize(
    "size, error",
    [
        ("lots", "must be a quantity"),
        ("0Mi", "must be greater than 0"),
        ("-1", "must be greater than 0"),
    ],
)
def test_event_buffer_size_must_be_a_positive_quantity(size, error):
    # Render the chart with the bad size.
    with pytest.raises(subprocess.CalledProcessError) as excinfo:
        _vector_env(f"--set agw.vector.eventBufferSize={size}", trace_err=False)

    # The chart names the setting.
    assert f"'agw.vector.eventBufferSize' {error}" in excinfo.value.stderr


# 'helm upgrade --reuse-values' from a release made before the value existed
# carries no 'agw.vector.eventBufferSize'; a null removes it the same way, and a
# plain 0 counts as unset.
@pytest.mark.parametrize("size", ["null", "0"])
def test_unset_event_buffer_size_leaves_the_image_default(size):
    # Render the chart without a size.
    env = _vector_env(f"--set agw.vector.eventBufferSize={size}")

    # The variable is not set, so vector uses its own default.
    assert ENV not in env
