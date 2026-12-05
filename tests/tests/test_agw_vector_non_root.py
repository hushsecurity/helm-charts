from common.chart import AGW_CHART, template

AGW_BASE = "--set agw.hostname=gw.example.com"


# agw-vector refuses to start as root, and leaves the uid to the image, which
# names its user by number.
def test_agw_vector_runs_as_non_root():
    # Render the chart with its defaults.
    docs = template(AGW_BASE, chart=AGW_CHART)
    (deployment,) = [doc for doc in docs if doc["kind"] == "Deployment"]
    spec = deployment["spec"]["template"]["spec"]

    # agw-vector sets runAsNonRoot and no uid.
    (vector,) = [c for c in spec["containers"] if c["name"] == "agw-vector"]
    assert vector["securityContext"]["runAsNonRoot"] is True
    assert "runAsUser" not in vector["securityContext"]
