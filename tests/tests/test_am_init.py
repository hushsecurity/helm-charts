import pytest
from common.chart import template

INIT_CONTAINER = "access-manager-init"
DATA_VOLUME = "data-volume"
DATA_DIR = "/mnt/data/hush/access-manager"
INIT_AND_CHOWN = f"/mufasa init && chown -R 65532:65532 {DATA_DIR}"
SAME_UID_CONTAINERS = {"admission-controller", "vector"}


def _access_manager_pod(docs):
    for doc in docs:
        if doc["kind"] in ("Deployment", "StatefulSet"):
            spec = doc["spec"]["template"]["spec"]
            names = {c["name"] for c in spec.get("initContainers", [])}
            if INIT_CONTAINER in names:
                return spec
    raise AssertionError(f"no pod with an {INIT_CONTAINER} container")


def _init_container(spec):
    (init,) = [c for c in spec["initContainers"] if c["name"] == INIT_CONTAINER]
    return init


# The access manager runs as uid 65532, while its init container runs as root
# and creates the databases in the data directory, where earlier releases also
# left files that root owns. The init container hands the directory to uid
# 65532 once the init succeeded, and still fails when the init fails.
# Simulates both kinds of access manager workload.
@pytest.mark.parametrize("kind", ["deployment", "statefulset"])
def test_the_init_hands_the_data_directory_to_the_access_manager(kind):
    # Render the chart with the access manager as the given kind.
    init = _init_container(
        _access_manager_pod(template(f"--set accessManager.kind={kind}"))
    )

    # The init container runs as root, which the chown needs.
    assert init["securityContext"]["runAsUser"] == 0

    # The script ends with the init chained to the chown, so that the exit
    # status of a failed init is the exit status of the script.
    lines = [line.strip() for line in init["args"][0].splitlines()]
    lines = [line for line in lines if line]
    assert lines[-1] == INIT_AND_CHOWN


# zazu (the admission controller) and vector run with the uid of the access
# manager, which owns the files of its data directory, so only their read-only
# mounts of the data volume keep them from writing those files. Simulates both
# kinds of access manager workload.
@pytest.mark.parametrize("kind", ["deployment", "statefulset"])
def test_the_containers_sharing_the_uid_mount_the_data_read_only(kind):
    # Render the chart with the access manager as the given kind.
    spec = _access_manager_pod(template(f"--set accessManager.kind={kind}"))

    # Both containers mount the data volume, and read-only.
    seen = set()
    for container in spec["containers"]:
        if container["name"] not in SAME_UID_CONTAINERS:
            continue
        mounts = container["volumeMounts"]
        (mount,) = [m for m in mounts if m["name"] == DATA_VOLUME]
        assert mount.get("readOnly") is True
        seen.add(container["name"])
    assert seen == SAME_UID_CONTAINERS
