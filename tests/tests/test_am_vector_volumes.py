import pytest
from common.chart import template

DATA_VOLUME = "vector-data-dir"
TOKEN_VOLUME = "vector-token-dir"
VOLUMES = {
    DATA_VOLUME: ("/var/lib/vector", {"sizeLimit": "1Mi"}),
    TOKEN_VOLUME: ("/var/lib/vector/token", {"medium": "Memory", "sizeLimit": "1Mi"}),
}
VECTOR_PODS = 3


def _pod_specs(docs):
    for doc in docs:
        if doc["kind"] in ("Deployment", "StatefulSet"):
            yield doc["spec"]["template"]["spec"]


def _vector_pods(docs):
    pods = []
    for spec in _pod_specs(docs):
        names = {container["name"] for container in spec["containers"]}
        if "vector" in names:
            pods.append(spec)
    return pods


# Every pod that runs vector (access manager, API controller and diagnostics)
# gives it an emptyDir of its own on its data directory, where the file source
# keeps its checkpoints, and a memory-backed one on the token directory inside
# it, where tokengen keeps the Hush token, so that vector writes nothing to its
# root filesystem and the token never reaches the node's disk. Simulates both
# kinds of access manager workload.
@pytest.mark.parametrize("kind", ["deployment", "statefulset"])
def test_vector_volumes_are_bounded_empty_dirs(kind):
    # Render the chart with the access manager as the given kind.
    docs = template(f"--set accessManager.kind={kind}")

    # Each of the three pods mounts both volumes in vector at their
    # directories, bounds them, and backs only the token one with memory.
    pods = _vector_pods(docs)
    assert len(pods) == VECTOR_PODS
    for spec in pods:
        (vector,) = [c for c in spec["containers"] if c["name"] == "vector"]
        mounts = {m["name"]: m for m in vector["volumeMounts"]}
        volumes = {v["name"]: v for v in spec["volumes"]}
        for name, (path, empty_dir) in VOLUMES.items():
            assert mounts[name] == {"name": name, "mountPath": path}
            assert volumes[name] == {"name": name, "emptyDir": empty_dir}


# The token and the checkpoints are vector's alone: no other container of
# those pods, init containers included, mounts either volume.
def test_vector_volumes_are_mounted_by_vector_alone():
    # Render the chart with its defaults.
    docs = template()

    # Only the vector containers mount the volumes.
    for spec in _vector_pods(docs):
        for container in spec.get("initContainers", []) + spec["containers"]:
            mounts = {m["name"] for m in container.get("volumeMounts", [])}
            for name in VOLUMES:
                assert (name in mounts) == (container["name"] == "vector")
