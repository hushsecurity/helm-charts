import pytest
from common.chart import template

VECTOR_PODS = 3


def _vector_containers(docs):
    containers = []
    for doc in docs:
        if doc["kind"] not in ("Deployment", "StatefulSet"):
            continue
        spec = doc["spec"]["template"]["spec"]
        containers += [c for c in spec["containers"] if c["name"] == "vector"]
    return containers


# Every pod that runs vector (access manager, API controller and diagnostics)
# refuses to start it as root, and leaves the uid to the image, which names its
# user by number. Simulates both kinds of access manager workload.
@pytest.mark.parametrize("kind", ["deployment", "statefulset"])
def test_vector_runs_as_non_root(kind):
    # Render the chart with the access manager as the given kind.
    docs = template(f"--set accessManager.kind={kind}")

    # Each of the three vector containers sets runAsNonRoot and no uid.
    containers = _vector_containers(docs)
    assert len(containers) == VECTOR_PODS
    for vector in containers:
        assert vector["securityContext"]["runAsNonRoot"] is True
        assert "runAsUser" not in vector["securityContext"]
