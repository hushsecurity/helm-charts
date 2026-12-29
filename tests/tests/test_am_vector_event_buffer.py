import subprocess
import pytest
from common.chart import template

ENV = "EVENT_REPORTING_BUFFER_MAX_BYTES"
KINDS = ("Deployment", "StatefulSet")
SUBSYSTEM = {"name": "REPORT_SUBSYSTEM_NAME", "value": "mufasa"}


def _vector_env(extra_args="", trace_err=True):
    (vector,) = [
        container
        for doc in template(extra_args, trace_err=trace_err)
        if doc["kind"] in KINDS
        for container in doc["spec"]["template"]["spec"]["containers"]
        if container["name"] == "vector" and SUBSYSTEM in container["env"]
    ]
    return {e["name"]: e.get("value") for e in vector["env"]}


# By default the access manager's vector holds 32Mi of events until they are sent
# to Hush. Simulates both kinds of access manager workload.
@pytest.mark.parametrize("kind", ["deployment", "statefulset"])
def test_event_buffer_default(kind):
    # Render the chart with the access manager as the given kind.
    env = _vector_env(f"--set accessManager.kind={kind}")

    # vector takes the size in bytes.
    assert env[ENV] == "33554432"


# A heavier load needs a larger buffer.
def test_event_buffer_is_configurable():
    # Render the chart with a larger buffer.
    env = _vector_env("--set accessManager.vectorEventBufferSize=64Mi")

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
        _vector_env(
            f"--set accessManager.vectorEventBufferSize={size}", trace_err=False
        )

    # The chart names the setting.
    assert f"'accessManager.vectorEventBufferSize' {error}" in excinfo.value.stderr


# 'helm upgrade --reuse-values' from a release made before the value existed
# carries no 'accessManager.vectorEventBufferSize'; a null removes it the same way,
# and a plain 0 counts as unset.
@pytest.mark.parametrize("size", ["null", "0"])
def test_unset_event_buffer_size_leaves_the_image_default(size):
    # Render the chart without a size.
    env = _vector_env(f"--set accessManager.vectorEventBufferSize={size}")

    # The variable is not set, so vector uses its own default.
    assert ENV not in env
