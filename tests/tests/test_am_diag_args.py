import subprocess
import pytest
from common.chart import template

IMAGE_DEFAULT_ARGS = ["--daemon", "--report", "--json"]


def _diag_args(docs):
    for doc in docs:
        if doc["kind"] != "Deployment":
            continue
        for container in doc["spec"]["template"]["spec"]["containers"]:
            if container["name"] == "diag":
                return container["args"]
    return None


# The diag container gets its arguments from the chart, which replaces the
# image's own "--daemon --report --json", so the chart repeats those and adds
# the cadence and the per-check timeout from its values.
def test_diag_args_carry_the_default_values():
    # Render the chart with its defaults.
    args = _diag_args(template())

    # The image defaults come first, followed by the chart's default values.
    assert args == IMAGE_DEFAULT_ARGS + [
        "--interval=12h",
        "--retry-interval=15m",
        "--timeout=30s",
    ]


# The cadence and timeout values used to be documented but ignored. Simulates
# an install that sets all three.
def test_diag_args_carry_custom_cadence_and_timeout():
    # Render the chart with all three values changed.
    args = _diag_args(
        template(
            "--set diagnostics.interval=6h"
            " --set diagnostics.retryInterval=10m"
            " --set diagnostics.perCheckTimeout=45s"
        )
    )

    # Each value reaches its own flag.
    assert args == IMAGE_DEFAULT_ARGS + [
        "--interval=6h",
        "--retry-interval=10m",
        "--timeout=45s",
    ]


# A value set to empty leaves its flag out, so the binary falls back to its own
# default instead of failing to parse an empty duration.
def test_diag_args_leave_out_an_empty_value():
    # Render the chart with the retry interval emptied.
    args = _diag_args(template('--set diagnostics.retryInterval=""'))

    # The other flags stay and the emptied one is gone.
    assert args == IMAGE_DEFAULT_ARGS + ["--interval=12h", "--timeout=30s"]


# The cadence and the timeout must be durations that diag can parse. They
# were ignored until the chart passed them, so a value without a unit that an
# install has carried along would now stop diag from starting; the chart
# refuses it at render instead. Simulates a bare number, as a number and as a
# string, a unit that diag does not know, and a fraction and a sub-second
# unit, which diag knows and the chart does not take.
@pytest.mark.parametrize("value", ["interval", "retryInterval", "perCheckTimeout"])
@pytest.mark.parametrize(
    "option,given,shown",
    [
        ("--set", "3600", "3600"),
        ("--set-string", "3600", '"3600"'),
        ("--set", "2d", '"2d"'),
        ("--set", "1.5h", '"1.5h"'),
        ("--set", "500ms", '"500ms"'),
    ],
    ids=["number", "no-unit", "unknown-unit", "fraction", "sub-second"],
)
def test_diag_durations_must_be_whole_hours_minutes_and_seconds(
    value, option, given, shown
):
    # Render the chart with the bad duration.
    with pytest.raises(subprocess.CalledProcessError) as exc:
        template(f"{option} diagnostics.{value}={given}", trace_err=False)

    # The render fails naming the value and what it was given.
    expected = f"'diagnostics.{value}' must be a duration in whole hours"
    assert expected in exc.value.stderr
    assert f"but is {shown}" in exc.value.stderr


# diag runs its checks back to back on a zero interval, each run probing the
# cluster and sending a report, and a zero retry interval drops the wait
# before the first run too. The chart refuses an interval below a minute and
# a timeout below a second. Simulates zero, written in one unit and in
# several, and the longest duration below each floor.
@pytest.mark.parametrize(
    "value,given,floor",
    [
        ("interval", "0s", "1m"),
        ("interval", "0h0m0s", "1m"),
        ("interval", "59s", "1m"),
        ("retryInterval", "0s", "1m"),
        ("retryInterval", "0m", "1m"),
        ("retryInterval", "59s", "1m"),
        ("perCheckTimeout", "0s", "1s"),
        ("perCheckTimeout", "0m0s", "1s"),
    ],
)
def test_diag_durations_must_reach_their_floor(value, given, floor):
    # Render the chart with the duration below the floor.
    with pytest.raises(subprocess.CalledProcessError) as exc:
        template(f"--set diagnostics.{value}={given}", trace_err=False)

    # The render fails naming the value, its floor and what it was given.
    expected = f"'diagnostics.{value}' must be at least {floor}, but is \"{given}\""
    assert expected in exc.value.stderr


# diag does not start on a duration too long for it to hold, some 292 years,
# so the chart refuses one above a year, well short of that. Simulates an
# interval meant never to come, the shortest durations above the ceiling, and
# a number too long to add up.
@pytest.mark.parametrize(
    "value,given",
    [
        ("interval", "10000000h"),
        ("interval", "99999999999999999999s"),
        ("retryInterval", "8761h"),
        ("perCheckTimeout", "8760h1s"),
    ],
)
def test_diag_durations_must_not_exceed_a_year(value, given):
    # Render the chart with the duration above the ceiling.
    with pytest.raises(subprocess.CalledProcessError) as exc:
        template(f"--set diagnostics.{value}={given}", trace_err=False)

    # The render fails naming the value, the ceiling and what it was given.
    expected = (
        f"'diagnostics.{value}' must be at most 8760h, a year, but is \"{given}\""
    )
    assert expected in exc.value.stderr


# A duration at its floor or its ceiling, and one of several units, reach
# their flags as given. Simulates each of the three values.
@pytest.mark.parametrize(
    "value,flag,duration",
    [
        ("interval", "--interval", "1m"),
        ("interval", "--interval", "60s"),
        ("interval", "--interval", "8760h"),
        ("retryInterval", "--retry-interval", "1m"),
        ("retryInterval", "--retry-interval", "1h30m"),
        ("retryInterval", "--retry-interval", "0h90s"),
        ("perCheckTimeout", "--timeout", "1s"),
        ("perCheckTimeout", "--timeout", "1m30s"),
    ],
)
def test_diag_durations_at_or_above_their_floor_are_passed(value, flag, duration):
    # Render the chart with the duration.
    args = _diag_args(template(f"--set diagnostics.{value}={duration}"))

    # It reaches its flag as given.
    assert f"{flag}={duration}" in args


# With diagnostics disabled there is no diag container to pass arguments to.
def test_no_diag_container_when_diagnostics_are_disabled():
    # Render the chart with diagnostics disabled.
    docs = template("--set diagnostics.enabled=false")

    # No Deployment carries a diag container.
    assert _diag_args(docs) is None
