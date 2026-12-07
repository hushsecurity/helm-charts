import pytest
from common.chart import template

SPIRE_SERVER_GID = 1000


def _access_manager_pod(docs):
    (spec,) = [
        doc["spec"]["template"]["spec"]
        for doc in docs
        if doc["kind"] in ("Deployment", "StatefulSet")
        and doc["metadata"]["name"].endswith("-access-manager")
    ]
    return spec


# The spire-server image has no /etc/passwd entry for its uid, 1000, and the
# kubelet passes the runtime only the uid of the image user, so the container
# would run with gid 0. The chart sets the group, so that spire-server creates
# its files and its admin socket with gid 1000. Simulates both kinds of access
# manager workload.
@pytest.mark.parametrize("kind", ["deployment", "statefulset"])
def test_spire_server_runs_with_its_group(kind):
    # Render the chart with the access manager as the given kind.
    docs = template(f"--set accessManager.kind={kind}")

    # spire-server sets the group alone and keeps the uid of its image.
    spec = _access_manager_pod(docs)
    (server,) = [c for c in spec["containers"] if c["name"] == "spire-server"]
    assert server["securityContext"] == {"runAsGroup": SPIRE_SERVER_GID}
