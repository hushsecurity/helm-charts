from common.chart import AGW_CHART
from common.chart import template as _template

AGW_BASE = "--set agw.hostname=gw.example.com"


def _docs(extra_args=""):
    return _template(f"{AGW_BASE} {extra_args}", chart=AGW_CHART)


def _pod_monitors(docs):
    return [doc for doc in docs if doc["kind"] == "PodMonitor"]


# A cluster without the Prometheus Operator has no PodMonitor kind, so the
# chart installs none unless asked.
def test_no_pod_monitor_by_default():
    # Render the chart with the default values.
    docs = _docs()

    # No PodMonitor is rendered.
    assert not _pod_monitors(docs)


# Turned on, the PodMonitor scrapes the port agw-agentgateway serves its
# metrics on, in every gateway pod and in no other pod.
def test_pod_monitor_scrapes_the_gateway_metrics_port():
    # Render the chart with the PodMonitor on.
    docs = _docs("--set agw.agentgateway.podMonitor.enabled=true")
    (monitor,) = _pod_monitors(docs)
    (deployment,) = [doc for doc in docs if doc["kind"] == "Deployment"]

    # The PodMonitor sits in the gateway's namespace, where it looks for pods.
    assert monitor["metadata"]["namespace"] == deployment["metadata"]["namespace"]

    # It selects the pods the Deployment selects, and with them the gateway
    # pods only.
    pod_labels = deployment["spec"]["template"]["metadata"]["labels"]
    selector = monitor["spec"]["selector"]["matchLabels"]
    assert selector == deployment["spec"]["selector"]["matchLabels"]
    assert selector.items() <= pod_labels.items()

    # It scrapes /metrics on the port agw-agentgateway names 'metrics'.
    (endpoint,) = monitor["spec"]["podMetricsEndpoints"]
    assert endpoint == {"port": "metrics", "path": "/metrics"}
    containers = deployment["spec"]["template"]["spec"]["containers"]
    (agentgateway,) = [c for c in containers if c["name"] == "agw-agentgateway"]
    ports = {p["name"]: p["containerPort"] for p in agentgateway["ports"]}
    assert ports["metrics"] == 15020

    # agw-agentgateway listens for the scrape on that port, on every address.
    env = {e["name"]: e.get("value") for e in agentgateway["env"]}
    assert env["STATS_ADDR"] == "0.0.0.0:15020"


# The PodMonitor's name is part of the job label of every metric it scrapes.
# Named after agw-agentgateway, it leaves room for a PodMonitor of another
# container of the gateway pod without a rename.
def test_pod_monitor_is_named_after_agentgateway():
    # Render the chart with the PodMonitor on.
    docs = _docs("--set agw.agentgateway.podMonitor.enabled=true")
    (monitor,) = _pod_monitors(docs)
    (deployment,) = [doc for doc in docs if doc["kind"] == "Deployment"]

    # Its name is the gateway's, followed by the container's.
    gateway = deployment["metadata"]["name"]
    assert monitor["metadata"]["name"] == f"{gateway}-agentgateway"


# A Prometheus picks up only the monitors that carry its selector label, and
# some want a scrape interval other than their default. The PodMonitor's own
# label wins over the same key in commonLabels.
def test_pod_monitor_takes_labels_and_interval():
    # Render the chart with a label and an interval for the PodMonitor, and
    # the same label with another value in commonLabels.
    docs = _docs(
        "--set agw.agentgateway.podMonitor.enabled=true"
        " --set commonLabels.release=other"
        " --set agw.agentgateway.podMonitor.labels.release=prometheus"
        " --set agw.agentgateway.podMonitor.interval=30s"
    )
    (monitor,) = _pod_monitors(docs)

    # The label is on the PodMonitor with its own value, next to the chart's
    # labels and a component of its own.
    assert monitor["metadata"]["labels"]["release"] == "prometheus"
    assert (
        monitor["metadata"]["labels"]["app.kubernetes.io/component"]
        == "gateway-agentgateway-pod-monitor"
    )

    # The interval applies to the scrape.
    (endpoint,) = monitor["spec"]["podMetricsEndpoints"]
    assert endpoint["interval"] == "30s"


# 'helm upgrade --reuse-values' from a release made before the PodMonitor
# existed carries no 'agw.agentgateway.podMonitor'; a null removes it the same
# way. No PodMonitor is rendered.
def test_missing_pod_monitor_value_renders_none():
    # Render the chart without the key.
    docs = _docs("--set agw.agentgateway.podMonitor=null")

    # No PodMonitor is rendered.
    assert not _pod_monitors(docs)
