import json
import subprocess
import pytest
from common.chart import template

ENABLED = "--set accessManager.jwt.enabled=true"
TLS = "--set accessManager.jwt.tls.secretName=jwt-cert"
MOUNT_PATH = "/var/run/secrets/hush-security/jwt-tls"


def _workload(docs):
    (workload,) = [
        d
        for d in docs
        if d["kind"] in ("Deployment", "StatefulSet")
        and d["metadata"]["name"].endswith("-access-manager")
    ]
    return workload


def _access_manager(docs):
    pod_spec = _workload(docs)["spec"]["template"]["spec"]
    (container,) = [c for c in pod_spec["containers"] if c["name"] == "access-manager"]
    return container


def _env(docs):
    return {e["name"]: e.get("value") for e in _access_manager(docs)["env"]}


def _jwt_services(docs):
    return [
        d
        for d in docs
        if d["kind"] == "Service"
        and d["metadata"]["labels"].get("app.kubernetes.io/component")
        == "access-manager-jwt-service"
    ]


def _jwt_tls_volumes(docs):
    volumes = _workload(docs)["spec"]["template"]["spec"]["volumes"]
    return [v for v in volumes if v["name"] == "jwt-tls"]


# Off by default: simba serves SPIFFE callers only, as before the option.
def test_jwt_listener_is_off_by_default():
    # Render the chart with its defaults.
    docs = template()

    # No JWT variable reaches simba, and no Service or certificate is rendered.
    assert not [name for name in _env(docs) if name.startswith("SIMBA_JWT_")]
    assert "SIMBA_AUTH_METHODS" not in _env(docs)
    assert not _jwt_services(docs)
    assert not _jwt_tls_volumes(docs)


# An install that predates the option has no accessManager.jwt in the values
# helm upgrade --reuse-values renders with; it reads as off.
def test_jwt_listener_without_the_option_is_off():
    # Render the chart with the option removed, as in such a release.
    docs = template("--set accessManager.jwt=null")

    # The listener stays off.
    assert "SIMBA_AUTH_METHODS" not in _env(docs)
    assert not _jwt_services(docs)


# Without a certificate, simba serves the listener in plain HTTP, for a load
# balancer that ends TLS, and keeps SPIFFE for the in-cluster workloads.
def test_jwt_listener_behind_a_tls_proxy():
    # Enable the listener with no TLS Secret.
    docs = template(ENABLED)

    # simba serves both methods, the JWT one on its default port, with no
    # certificate, so in plain HTTP.
    env = _env(docs)
    assert env["SIMBA_AUTH_METHODS"] == "spiffe,jwt"
    assert env["SIMBA_JWT_BIND_ADDRESS"] == ":8744"
    assert "SIMBA_JWT_TLS_CERT_FILE" not in env
    assert "SIMBA_JWT_TLS_KEY_FILE" not in env
    assert not _jwt_tls_volumes(docs)

    # A ClusterIP Service sends the port to the access-manager pods.
    (service,) = _jwt_services(docs)
    assert service["metadata"]["name"].endswith("-access-manager-jwt")
    assert service["spec"]["type"] == "ClusterIP"
    assert service["spec"]["ports"] == [
        {"name": "jwt", "protocol": "TCP", "port": 8744, "targetPort": 8744}
    ]
    pod_labels = _workload(docs)["spec"]["template"]["metadata"]["labels"]
    assert service["spec"]["selector"].items() <= pod_labels.items()


# With a TLS Secret, simba reads the certificate and key from where the chart
# mounts the Secret.
def test_jwt_listener_serves_tls_from_the_secret():
    # Enable the listener with a TLS Secret.
    docs = template(f"{ENABLED} {TLS}")

    # The Secret is mounted read-only into the access-manager container.
    (volume,) = _jwt_tls_volumes(docs)
    assert volume["secret"] == {"secretName": "jwt-cert"}
    mounts = {m["name"]: m for m in _access_manager(docs)["volumeMounts"]}
    assert mounts["jwt-tls"]["mountPath"] == MOUNT_PATH
    assert mounts["jwt-tls"]["readOnly"] is True

    # simba is pointed at the Secret's two keys under that path.
    env = _env(docs)
    assert env["SIMBA_JWT_TLS_CERT_FILE"] == f"{MOUNT_PATH}/tls.crt"
    assert env["SIMBA_JWT_TLS_KEY_FILE"] == f"{MOUNT_PATH}/tls.key"


# A TLS Secret alone does not turn the listener on.
def test_jwt_tls_secret_without_the_listener_is_ignored():
    # Name a TLS Secret but leave the listener off.
    docs = template(TLS)

    # Nothing is mounted and simba is not told about the listener.
    assert not _jwt_tls_volumes(docs)
    assert not [name for name in _env(docs) if name.startswith("SIMBA_JWT_")]


# The port, the Service type and its annotations follow the values, so the
# Service can be a load balancer with the platform's settings.
def test_jwt_listener_port_and_service_follow_the_values(tmp_path):
    # Enable the listener on another port, behind an annotated LoadBalancer.
    # JSON is YAML, and keeps the dot in the annotation's name.
    wanted = {"type": "LoadBalancer", "annotations": {"lb.example/scheme": "internal"}}
    values = tmp_path / "values.yaml"
    values.write_text(
        json.dumps({"accessManager": {"jwt": {"port": 9443, "service": wanted}}})
    )
    docs = template(f"{ENABLED} -f {values}")

    # simba binds the port, and the Service carries it with the type and the
    # annotations.
    assert _env(docs)["SIMBA_JWT_BIND_ADDRESS"] == ":9443"
    (service,) = _jwt_services(docs)
    assert service["spec"]["type"] == "LoadBalancer"
    assert service["metadata"]["annotations"] == {"lb.example/scheme": "internal"}
    assert service["spec"]["ports"][0]["port"] == 9443
    assert service["spec"]["ports"][0]["targetPort"] == 9443


# The access-manager pod's containers share its network, so the JWT port must
# not be one another of them listens on; simba itself refuses only its own
# REST port. The chart refuses at render, naming the clash.
@pytest.mark.parametrize(
    "value,port",
    [
        ("accessManager.port", 8743),
        ("spireServer.port", 8781),
        ("admissionController.port", 12443),
    ],
)
def test_jwt_port_must_differ_from_the_pod_ports(value, port):
    # Enable the listener on a port another container listens on.
    with pytest.raises(subprocess.CalledProcessError) as exc:
        template(f"{ENABLED} --set accessManager.jwt.port={port}", trace_err=False)

    # The render fails naming the other value.
    expected = f"'accessManager.jwt.port' must differ from '{value}' ({port})"
    assert expected in exc.value.stderr


# A port that is not a whole number from 1 to 65535 is refused at render,
# rather than make a Service the API server rejects or a bind simba fails.
@pytest.mark.parametrize(
    "given,shown",
    [
        ("--set-string accessManager.jwt.port=https", "https"),
        ("--set accessManager.jwt.port=0", "0"),
        ("--set accessManager.jwt.port=65536", "65536"),
        ("--set accessManager.jwt.port=8744.5", "8744.5"),
    ],
    ids=["string", "zero", "too-big", "fraction"],
)
def test_jwt_port_must_be_a_port_number(given, shown):
    # Enable the listener with a bad port.
    with pytest.raises(subprocess.CalledProcessError) as exc:
        template(f"{ENABLED} {given}", trace_err=False)

    # The render fails naming the value.
    expected = f"'accessManager.jwt.port' must be a port number, but is {shown}"
    assert expected in exc.value.stderr
