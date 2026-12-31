from common.chart import AGW_CHART
from common.chart import template as _template

AGW_BASE = "--set agw.hostname=gw.example.com"
ENABLED = "--set agw.networkPolicy.enabled=true"


def _docs(extra_args=""):
    return _template(f"{AGW_BASE} {extra_args}", chart=AGW_CHART)


def _network_policies(docs):
    return [doc for doc in docs if doc["kind"] == "NetworkPolicy"]


# A policy could cut off whatever a customer already connects to the pods, so
# the chart installs none unless asked.
def test_no_network_policy_by_default():
    # Render the chart with the default values.
    docs = _docs()

    # No NetworkPolicy is rendered.
    assert not _network_policies(docs)


# 'helm upgrade --reuse-values' from a release made before the NetworkPolicy
# existed carries no 'agw.networkPolicy'; a null removes it the same way.
def test_missing_network_policy_value_renders_none():
    # Render the chart without the key.
    docs = _docs("--set agw.networkPolicy=null")

    # No NetworkPolicy is rendered.
    assert not _network_policies(docs)


# Turned on, the policy applies to the gateway pods and to no other pod.
def test_network_policy_selects_the_gateway_pods():
    # Render the chart with the NetworkPolicy on.
    docs = _docs(ENABLED)
    (policy,) = _network_policies(docs)
    (deployment,) = [doc for doc in docs if doc["kind"] == "Deployment"]

    # It sits in the gateway's namespace, the only one it applies to.
    assert policy["metadata"]["namespace"] == deployment["metadata"]["namespace"]

    # It selects the pods the Deployment selects.
    selector = policy["spec"]["podSelector"]["matchLabels"]
    assert selector == deployment["spec"]["selector"]["matchLabels"]


# The policy opens the ports something outside the pod connects to: clients,
# the health check of a load balancer and a metrics scraper. It leaves out the
# ports of agw-controller and agw-scanner, which only the kubelet probes, from
# the pod's own node, where no policy applies.
def test_network_policy_opens_the_agentgateway_ports_only():
    # Render the chart with the NetworkPolicy on.
    docs = _docs(ENABLED)
    (policy,) = _network_policies(docs)
    (deployment,) = [doc for doc in docs if doc["kind"] == "Deployment"]
    containers = deployment["spec"]["template"]["spec"]["containers"]
    (agentgateway,) = [c for c in containers if c["name"] == "agw-agentgateway"]

    # One rule opens every port agw-agentgateway declares, and no other one. It
    # names no source, so it admits any.
    (rule,) = policy["spec"]["ingress"]
    assert set(rule) == {"ports"}
    opened = {(p["protocol"], p["port"]) for p in rule["ports"]}
    declared = {("TCP", p["containerPort"]) for p in agentgateway["ports"]}
    assert opened == declared == {("TCP", 3001), ("TCP", 15021), ("TCP", 15020)}

    # It limits incoming connections only: the pods connect out to the apps and
    # to Hush.
    assert policy["spec"]["policyTypes"] == ["Ingress"]
    assert "egress" not in policy["spec"]
