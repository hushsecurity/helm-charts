import subprocess
import pytest
from common.chart import template

DRIVER = "csi.spire.am.hush.security"
ENABLED = "--set spireAgent.csiDriver.enabled=true"
HOST_DIR = "/var/lib/hush-security/am-spire-agent"


def _one(docs, kind, component):
    (doc,) = [
        d
        for d in docs
        if d["kind"] == kind
        and d["metadata"]["labels"].get("app.kubernetes.io/component") == component
    ]
    return doc


def _container(pod_spec, name):
    (container,) = [c for c in pod_spec["containers"] if c["name"] == name]
    return container


def _admission_controller(docs):
    (workload,) = [
        d
        for d in docs
        if d["kind"] in ("Deployment", "StatefulSet")
        and d["metadata"]["name"].endswith("-access-manager")
    ]
    return _container(workload["spec"]["template"]["spec"], "admission-controller")


def _admission_controller_env(docs):
    return {e["name"]: e.get("value") for e in _admission_controller(docs)["env"]}


def _image_tag(container):
    return container["image"].rsplit(":", 1)[1]


def _arg(container, flag):
    args = container["args"]
    return args[args.index(flag) + 1]


def _host_paths(pod_spec):
    return {
        v["name"]: v["hostPath"]["path"] for v in pod_spec["volumes"] if "hostPath" in v
    }


# By default injected workloads keep the hostPath volume: the chart renders no
# driver and does not tell the admission controller about one.
def test_csi_driver_is_off_by_default():
    # Render the chart with its defaults.
    docs = template()

    # Neither the driver nor its CSIDriver is rendered, and the admission
    # controller gets the spire-agent host directory rather than a driver name.
    assert not [d for d in docs if d["kind"] == "CSIDriver"]
    assert not [
        d
        for d in docs
        if d["metadata"].get("labels", {}).get("app.kubernetes.io/component")
        == "spiffe-csi-driver"
    ]
    env = _admission_controller_env(docs)
    assert "MUFASA_SPIRE_AGENT_CSI_DRIVER" not in env
    assert env["MUFASA_SPIRE_AGENT_HOST_DIR"] == HOST_DIR


# 'helm upgrade --reuse-values' renders with the values of the release, which
# carry no 'spireAgent.csiDriver' when an earlier chart installed it; a null
# removes it the same way. The upgrade then keeps the hostPath.
def test_csi_driver_is_off_without_its_values():
    # Render the chart with the whole option removed.
    docs = template("--set spireAgent.csiDriver=null")

    # Neither the driver nor its CSIDriver is rendered, and the admission
    # controller gets the spire-agent host directory rather than a driver name.
    assert not [d for d in docs if d["kind"] == "CSIDriver"]
    assert not [
        d
        for d in docs
        if d["metadata"].get("labels", {}).get("app.kubernetes.io/component")
        == "spiffe-csi-driver"
    ]
    env = _admission_controller_env(docs)
    assert "MUFASA_SPIRE_AGENT_CSI_DRIVER" not in env
    assert env["MUFASA_SPIRE_AGENT_HOST_DIR"] == HOST_DIR


# Turning the driver on with 'helm upgrade --reuse-values' leaves the other
# values of the option, and the image repositories and tag, out of the release
# values; a null removes them the same way. The driver then still gets the
# default kubelet directory and images.
def test_csi_driver_defaults_survive_nulled_values():
    # Render the chart with the driver on and its other values removed.
    docs = template(
        f"{ENABLED}"
        " --set spireAgent.csiDriver.kubeletDir=null"
        " --set image.spiffeCsiDriverRepository=null"
        " --set image.csiNodeDriverRegistrarRepository=null"
        " --set image.csiDriverTag=null"
    )

    # The kubelet paths and the image repositories and tag fall back to the
    # defaults.
    spec = _one(docs, "DaemonSet", "spiffe-csi-driver")["spec"]["template"]["spec"]
    assert _host_paths(spec)["kubelet-pods-dir"] == "/var/lib/kubelet/pods"
    driver = _container(spec, "spiffe-csi-driver")
    registrar = _container(spec, "node-driver-registrar")
    assert driver["image"].split("/")[-1].startswith("am-spiffe-csi-driver:")
    assert registrar["image"].split("/")[-1].startswith("am-csi-node-driver-registrar:")
    assert _image_tag(driver)
    assert _image_tag(registrar)


# The driver images keep their own tag when the app version moves, so that an
# upgrade restarts the driver on every node only when the driver changes.
# Simulates a new app version with image.tag, which moves the other images.
def test_csi_driver_images_keep_their_tag_across_app_versions():
    # Render the chart with the driver on and another app version.
    docs = template(f"{ENABLED} --set image.tag=v9.9.9")

    # The admission controller moves to that version.
    assert _image_tag(_admission_controller(docs)) == "v9.9.9"
    # Both driver images share one tag, which stays where it was.
    spec = _one(docs, "DaemonSet", "spiffe-csi-driver")["spec"]["template"]["spec"]
    tags = {
        _image_tag(_container(spec, "spiffe-csi-driver")),
        _image_tag(_container(spec, "node-driver-registrar")),
    }
    assert len(tags) == 1
    assert "v9.9.9" not in tags


# image.csiDriverTag moves both driver images, and nothing else.
def test_csi_driver_tag_overrides_both_images():
    # Render the chart with the driver on and a driver tag set.
    docs = template(f"{ENABLED} --set image.csiDriverTag=v1.2.3")

    # Both driver images take the tag, and the admission controller does not.
    spec = _one(docs, "DaemonSet", "spiffe-csi-driver")["spec"]["template"]["spec"]
    assert _image_tag(_container(spec, "spiffe-csi-driver")) == "v1.2.3"
    assert _image_tag(_container(spec, "node-driver-registrar")) == "v1.2.3"
    assert _image_tag(_admission_controller(docs)) != "v1.2.3"


# The admission controller injects a volume of the driver the chart registers,
# under the name the driver serves and registers with the kubelet. Simulates a
# custom kubelet root directory, which moves every kubelet path the driver uses.
def test_csi_driver_name_and_kubelet_paths_match():
    # Render the chart with the driver on and a custom kubelet directory.
    docs = template(f"{ENABLED} --set spireAgent.csiDriver.kubeletDir=/k")

    # The CSIDriver, the driver and the admission controller agree on the name.
    csi_driver = _one(docs, "CSIDriver", "spire-agent-csi-driver")
    assert csi_driver["metadata"]["name"] == DRIVER
    assert csi_driver["spec"]["volumeLifecycleModes"] == ["Ephemeral"]
    spec = _one(docs, "DaemonSet", "spiffe-csi-driver")["spec"]["template"]["spec"]
    driver = _container(spec, "spiffe-csi-driver")
    assert _arg(driver, "-plugin-name") == DRIVER
    assert _admission_controller_env(docs)["MUFASA_SPIRE_AGENT_CSI_DRIVER"] == DRIVER

    # Every kubelet path sits under the custom directory, and the registrar
    # registers the socket the driver listens on, as the node sees it.
    paths = _host_paths(spec)
    assert paths["csi-socket-dir"] == f"/k/plugins/{DRIVER}"
    assert paths["kubelet-pods-dir"] == "/k/pods"
    assert paths["kubelet-plugins-registry-dir"] == "/k/plugins_registry"
    mounts = {m["name"]: m for m in driver["volumeMounts"]}
    assert mounts["kubelet-pods-dir"]["mountPath"] == "/k/pods"
    assert mounts["kubelet-pods-dir"]["mountPropagation"] == "Bidirectional"
    registrar = _container(spec, "node-driver-registrar")
    assert (
        _arg(registrar, "-kubelet-registration-path") == f"/k/plugins/{DRIVER}/csi.sock"
    )


# The driver publishes the host directory spire-agent keeps its socket in, so
# that an injected workload finds the socket at the same path in its volume as
# through the hostPath. The mount is writable, since on SELinux nodes the driver
# relabels the directory for workloads. Simulates a custom spire-agent host
# directory.
def test_csi_driver_publishes_the_spire_agent_host_dir():
    # Render the chart with the driver on and a custom agent host directory.
    docs = template(f"{ENABLED} --set spireAgent.hostDir=/var/lib/custom-agent")

    # The driver mounts the directory spire-agent mounts, and serves that mount.
    agent = _one(docs, "DaemonSet", "spire-agent")["spec"]["template"]["spec"]
    spec = _one(docs, "DaemonSet", "spiffe-csi-driver")["spec"]["template"]["spec"]
    host_dir = _host_paths(spec)["spire-agent-socket-dir"]
    assert host_dir == "/var/lib/custom-agent"
    assert host_dir == _host_paths(agent)["spire-agent-socket-dir"]
    driver = _container(spec, "spiffe-csi-driver")
    mounts = {m["name"]: m for m in driver["volumeMounts"]}
    socket_dir = _arg(driver, "-workload-api-socket-dir")
    assert mounts["spire-agent-socket-dir"] == {
        "name": "spire-agent-socket-dir",
        "mountPath": socket_dir,
    }

    # The admission controller gets no host directory, which only the hostPath
    # volume uses.
    assert "MUFASA_SPIRE_AGENT_HOST_DIR" not in _admission_controller_env(docs)


# A workload on a node without the driver waits in ContainerCreating, so the
# driver runs wherever spire-agent does, with its priority. Simulates a custom
# node selector, tolerations and priority class.
def test_csi_driver_is_scheduled_like_the_spire_agent():
    # Render the chart with the driver on and custom spire-agent scheduling.
    docs = template(
        f"{ENABLED}"
        " --set spireAgent.nodeSelector.pool=apps"
        " --set spireAgent.tolerations[0].key=dedicated"
        " --set spireAgent.tolerations[0].operator=Exists"
        " --set spireAgent.priorityClassName=node-critical"
    )

    # The driver takes the agent's node selector, tolerations, affinity and
    # priority class.
    agent = _one(docs, "DaemonSet", "spire-agent")["spec"]["template"]["spec"]
    spec = _one(docs, "DaemonSet", "spiffe-csi-driver")["spec"]["template"]["spec"]
    for key in ("nodeSelector", "tolerations", "affinity", "priorityClassName"):
        assert spec[key] == agent[key]
    assert spec["nodeSelector"] == {"pool": "apps"}
    assert spec["priorityClassName"] == "node-critical"


# admissionController.spireAgentVolume chooses the volume of the injected
# workloads while the driver stays installed. Simulates the rollback from the CSI
# volume, where new pods go back to the hostPath and the driver still unmounts
# the old ones.
def test_spire_agent_volume_goes_back_to_host_path_with_the_driver_running():
    # Render the chart with the driver on and the hostPath chosen.
    docs = template(f"{ENABLED} --set admissionController.spireAgentVolume=hostPath")

    # The driver and its CSIDriver are still rendered.
    _one(docs, "CSIDriver", "spire-agent-csi-driver")
    _one(docs, "DaemonSet", "spiffe-csi-driver")

    # The admission controller gets the spire-agent host directory rather than
    # the driver name.
    env = _admission_controller_env(docs)
    assert "MUFASA_SPIRE_AGENT_CSI_DRIVER" not in env
    assert env["MUFASA_SPIRE_AGENT_HOST_DIR"] == HOST_DIR


# The rollback from the CSI volume ends with the hostPath chosen and the driver
# disabled. Simulates that last step.
def test_spire_agent_volume_stays_host_path_with_the_driver_disabled():
    # Render the chart with the hostPath chosen and the driver off.
    docs = template("--set admissionController.spireAgentVolume=hostPath")

    # The driver is gone, and the admission controller still gets the spire-agent
    # host directory rather than a driver name.
    assert not [d for d in docs if d["kind"] == "CSIDriver"]
    env = _admission_controller_env(docs)
    assert "MUFASA_SPIRE_AGENT_CSI_DRIVER" not in env
    assert env["MUFASA_SPIRE_AGENT_HOST_DIR"] == HOST_DIR


# Without admissionController.spireAgentVolume the volume follows the driver, so
# that an upgrade changes nothing for an install that does not set it. Simulates
# a missing value, as 'helm upgrade --reuse-values' leaves it when an earlier
# chart installed the release, an empty one and an explicit "csi".
@pytest.mark.parametrize(
    "given", ["=null", "=", "=csi"], ids=["missing", "empty", "explicit"]
)
def test_spire_agent_volume_is_csi_with_the_driver_enabled(given):
    # Render the chart with the driver on.
    docs = template(f"{ENABLED} --set admissionController.spireAgentVolume{given}")

    # The admission controller gets the driver name and no host directory.
    env = _admission_controller_env(docs)
    assert env["MUFASA_SPIRE_AGENT_CSI_DRIVER"] == DRIVER
    assert "MUFASA_SPIRE_AGENT_HOST_DIR" not in env


# A CSI volume without the driver would leave every injected pod waiting in
# ContainerCreating, and a misspelled volume would silently mean the hostPath.
# The chart refuses both at render.
@pytest.mark.parametrize(
    "args,expected",
    [
        (
            "--set admissionController.spireAgentVolume=csi",
            (
                "'admissionController.spireAgentVolume: csi' needs"
                " 'spireAgent.csiDriver.enabled'"
            ),
        ),
        (
            f"{ENABLED} --set admissionController.spireAgentVolume=hostpath",
            "'admissionController.spireAgentVolume' must be one of [csi hostPath]",
        ),
    ],
    ids=["csi-without-driver", "unknown"],
)
def test_spire_agent_volume_is_validated(args, expected):
    # Render the chart with the bad value.
    with pytest.raises(subprocess.CalledProcessError) as exc:
        template(args, trace_err=False)

    # The render fails and says why.
    assert expected in exc.value.stderr
