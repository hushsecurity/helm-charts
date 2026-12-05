from common.chart import AGW_CHART, template

AGW_BASE = "--set agw.hostname=gw.example.com"
TOKEN_DIR = "/var/lib/vector/token"
VOLUME = "vector-token"


def _pod_spec():
    docs = template(AGW_BASE, chart=AGW_CHART)
    (deployment,) = [doc for doc in docs if doc["kind"] == "Deployment"]
    return deployment["spec"]["template"]["spec"]


# agw-vector gets a memory-backed emptyDir of its own on the directory where
# tokengen keeps the Hush token, so that vector writes nothing to its root
# filesystem and the token never reaches the node's disk.
def test_vector_token_is_a_bounded_memory_empty_dir():
    # Render the chart with its defaults.
    spec = _pod_spec()

    # The pod backs the volume with memory and bounds it, and agw-vector mounts
    # it at the token directory.
    volumes = {v["name"]: v for v in spec["volumes"]}
    assert volumes[VOLUME] == {
        "name": VOLUME,
        "emptyDir": {"medium": "Memory", "sizeLimit": "1Mi"},
    }
    (vector,) = [c for c in spec["containers"] if c["name"] == "agw-vector"]
    mounts = {m["name"]: m for m in vector["volumeMounts"]}
    assert mounts[VOLUME] == {"name": VOLUME, "mountPath": TOKEN_DIR}


# The token is agw-vector's alone: no other container of the pod, init
# containers included, mounts the volume.
def test_vector_token_is_mounted_by_agw_vector_alone():
    # Render the chart with its defaults.
    spec = _pod_spec()

    # Only agw-vector mounts the volume.
    for container in spec.get("initContainers", []) + spec["containers"]:
        mounts = {m["name"] for m in container.get("volumeMounts", [])}
        assert (VOLUME in mounts) == (container["name"] == "agw-vector")
