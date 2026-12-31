from common.chart import AGW_CHART, template


# agw-controller serves the gateway's configuration over xDS to
# agw-agentgateway, in the same pod. The port asks for no credentials, so it
# listens on loopback, where no other pod can connect to it.
def test_xds_is_reachable_from_within_the_pod_only():
    # Render the chart with its defaults.
    docs = template("--set agw.hostname=gw.example.com", chart=AGW_CHART)
    (deployment,) = [doc for doc in docs if doc["kind"] == "Deployment"]
    spec = deployment["spec"]["template"]["spec"]
    containers = {c["name"]: c for c in spec["containers"]}
    controller = containers["agw-controller"]
    agentgateway = containers["agw-agentgateway"]

    # agw-controller listens on the IPv4 loopback address.
    env = {e["name"]: e.get("value") for e in controller["env"]}
    assert env["XDS_ADDR"] == "127.0.0.1:18000"

    # agw-agentgateway connects to that very address, so that the connection does
    # not depend on how localhost resolves.
    env = {e["name"]: e.get("value") for e in agentgateway["env"]}
    assert env["XDS_ADDRESS"] == "http://127.0.0.1:18000"

    # No container declares the port, since nothing outside the pod uses it.
    ports = [
        p["containerPort"] for c in containers.values() for p in c.get("ports", [])
    ]
    assert 18000 not in ports
