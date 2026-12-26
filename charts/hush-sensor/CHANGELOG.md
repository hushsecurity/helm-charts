<!-- markdownlint-configure-file { "MD024": { "siblings_only": true } } -->

# Changelog

All notable changes to this project will be documented in this file.

## Unreleased

## hush-sensor 0.35.0 - 2026-12-26

### Added

- `sensorConfigMap.disable_tls_reporting` to turn off reporting of TLS
  handshake metadata. When unset, the sensor's default applies.

### Removed

- `sensorConfigMap.report_tls`. The sensor no longer reads it.

## hush-sensor 0.34.0 - 2026-11-24

### Added

- `sentry.integrations.cyberark_sm` to crawl CyberArk Secrets Manager (Conjur)
  variables, Self-Hosted or SaaS. It is enabled when `base_url` is set. It
  authenticates with an API key whose value is read from a pre-created
  Secret. `account` is required unless `base_url` is a SaaS tenant. `caCert`
  adds a private Conjur CA to the system roots. Example:

  ```yaml
  sentry:
    integrations:
      cyberark_sm:
        base_url: https://conjur.example.com
        account: myorg
        caCert:
          secretKeyRef:
            name: conjur-tls
            key: ca.crt
        auth:
          api_key:
            login: host/hush/scanner
            apiKey:
              secretKeyRef:
                name: cyberark-api-key
                key: api-key
  ```

## hush-sensor 0.33.0 - 2026-11-08

### Added

- `vermon.fallbackRestartAge` (default `240h`, minimum `24h`). When the image
  registry has no Hush channel digests, such as a mirror of the Hush registry,
  Vermon restarts Sensor components whose pods are older than this age, so
  they pull the current image of their tag. `"0"` turns these restarts off.
  Vermon images without this support ignore it.
- the `hush.security/vermon-managed: "true"` label on the sensor, sentry,
  connector and vermon pods. Vermon restarts by age only the pods with this
  label or of its own release, not every pod in the namespace.

### Fixed

- the image tag version gate rejected a two-part channel tag whose major is
  above the minimum's and whose minor is below it, such as `v1.0`.
- `connector.annotations`, `sentry.annotations` and `vermon.annotations`
  failed to render when set ("wrong type for value; expected string"). A
  block string, the one form that did render, still does.
- a numeric `hushDeployment.token` or `hushDeployment.password` given with
  `--set` was stored in the chart's Secret as `%!s(int64=...)`; it is now
  stored as given. A bare number in a values file arrives as a float and
  cannot be stored faithfully; the render now fails and says to quote it.

## hush-sensor 0.32.0 - 2026-10-10

### Added

- `sentry.integrations.akeyless` to crawl Akeyless static secrets. It is
  enabled when `auth.api_key.access_id` is set. It authenticates with an API
  key whose access key is read from a pre-created Secret. `base_url` defaults
  to the Akeyless SaaS; for a Gateway it is the full URL with scheme, port and
  API path. `caCert` adds a private Gateway CA to the system roots. Example:

  ```yaml
  sentry:
    integrations:
      akeyless:
        base_url: https://akeyless-gw.akeyless.svc:8000/api/v2
        caCert:
          secretKeyRef:
            name: akeyless-gw-tls
            key: ca.crt
        auth:
          api_key:
            access_id: p-abc123
            accessKey:
              secretKeyRef:
                name: akeyless-api-key
                key: access-key
  ```

## hush-sensor 0.31.0 - 2026-08-09

### Added

- `daemonSet.privilegedMode` (boolean, default `true`, unchanged behaviour).
  Set it to `false` to run the sensor with the capability set in
  `daemonSet.capabilities` instead of `privileged: true`, added on top of the
  container runtime's default set.
  In capability mode the sensor container also runs with SELinux type `spc_t`.
  Without it the sensor runs as 'container_t', confined by MCS categories and denied
  part of the access it needs.
  If any node's SELinux policy does not define spc_t, the sensor must run privileged.

- `hushDeployment.oidc.audience` to set the audience (`aud` claim) of the
  Kubernetes service account token used as the OIDC assertion when
  `hushDeployment.authMode` is `oidc`. Empty by default, which keeps the cluster
  default audience (backward compatible). Example:

  ```yaml
  hushDeployment:
    authMode: oidc
    oidc:
      audience: https://kubernetes.default.svc
  ```

### Fixed

- the sensor container now gets its unconfined AppArmor profile on clusters
  whose version carries a distro suffix (`v1.31.4-eks-2d5f260`,
  `v1.31.1-gke.1146000`). Those are semver pre-releases, which the version gate
  excluded from both of its branches, so neither the `appArmorProfile` field nor
  the pre-1.31 annotation was rendered.

## hush-sensor 0.30.0 - 2026-07-20

### Added

- on OpenShift, automatically grant each component its required Security Context
  Constraint by creating RBAC `RoleBinding`s to the built-in
  `system:openshift:scc:<name>` ClusterRoles (`privileged` for the sensor
  DaemonSet, `anyuid` for `sentry`/`vermon`/`connector`). Rendered only when the
  `security.openshift.io/v1` API is present; disable with
  `openshift.createSCCBindings=false`. No effect on non-OpenShift clusters.
- on OpenShift, label the install namespace with the privileged Pod Security
  Admission level the sensor DaemonSet requires (the `enforce`, `warn` and `audit`
  `pod-security.kubernetes.io/*` labels set to `privileged`), via a
  pre-install/pre-upgrade hook Job. The namespace is not owned by the release -
  create it with
  `helm install --create-namespace` (Helm leaves such namespaces on uninstall) -
  so the label survives uninstall too. Controlled by `openshift.labelNamespace`
  (default `true`); the `oc` image is configurable via
  `openshift.namespaceLabelImage`. No effect on non-OpenShift clusters.

### Changed

- store `sentry` and `vermon` identity (UUID) in a pod-local `emptyDir` instead of
  a host directory, so they can write it on SELinux-enforcing nodes (e.g.
  OpenShift/CRI-O). Their identity is no longer persisted across pod restarts.


## hush-sensor 0.29.0 - 2026-06-04

### Added

- authenticate to Hush API using short-lived access tokens
- add `hushDeployment.authMode` value to choose the way access-token is obtained:
  - `password` (default) - use `DEPLOYMENT_PASSWORD` to obtain an access-token
  - `oidc` - use OIDC JWT to obtain an access-token (requires OIDC configuration in
    deployment)

### Changed

- add a `vector` sidecar to the `connector` pod

## hush-sensor 0.28.0 - 2026-05-12

### Added

- add support for `k8s infisical operator` integration RBAC in `sentry`

## hush-sensor 0.27.0 - 2026-04-19

### Added

- add support for `azure` integration configuration in `sentry`.

### Changed

- use `hush-common` library chart for shared code with `hush-am`

### Fixed

- when `hushDeployment.token` is inline and `hushDeployment.secretKeyRef.{name,key}`
  are set for an external password, `DEPLOYMENT_PASSWORD` now correctly resolves to
  the external secret instead of pointing at a missing key in the auto-created
  Secret.

## hush-sensor 0.26.0 - 2026-04-05

### Added

- mount K8S Service Account tokens into all containers in preparation for
  authenticating to Hush API with them

## hush-sensor 0.25.0 - 2026-02-22

### Added

- add support for `sentry` `hc_vault` integration configuration.

## hush-sensor 0.24.0 - 2026-02-05

### Added

- add `app.kubernetes.io/component` labels to hush-sensor components

### Changed

- remove test files from released package
- minimize Vermon's ClusterRole permissions

## hush-sensor 0.23.0 - 2025-11-12

### Added

- add support for `sentry` `k8s` integration configuration. K8s integration is enabled
  by default. To disable it set `sentry.integrations.k8s.enabled=false`
- add `daemonSet.disableJavaProbing` boolean value to allow disabling probing of Java
  applications.

## hush-sensor 0.22.0 - 2025-09-14

### Added

- add support for metrics report in `sensor`, `vermon` and `sentry` vector
- add support for controlling (or disabling) workload sampling
- add support for multiple AWS Assume Role configurations in `sentry`. Previously only
  a single role could be defined.

### Changed

- stop running the DaemonSet on host network
- remove "catch-all" tolerations from Deployments, leave them on DaemonSet only.
  This is done to move Deployments out of cordoned nodes as we have only a single
  instance of them. In the edge case of having no untainted nodes, a user needs to add
  custom tolerations suitable to cluster needs.

## hush-sensor 0.21.0 - 2025-07-03

### Added

- add support for `argocd`. Stop parsing the Deployment Token in the chart.
- add Minimum Supported Sensor Version (MSSV) check to verify that a pinned sensor
  version is compatible with the version of the chart.
  The initial MSSV is `0.25.0`.

### Changed

- stop using the `lookup` Helm function as it is not supported in `argocd`
- change from `Role` to `ClusterRole` in `vermon`
- allow all pods to query `namespaces` to get the `kube-system` UID which is used as
  cluster identifier
- add rules to `sentry` to allow scanning ESO (External Secrets Operator)
- rename helper functions to disambiguate the word `secret`

## hush-sensor 0.20.0 - 2025-06-18

### Added

- add permissions and environment variables required for K8S crawler in `sentry`
- add support for passing the Deployment Token in the same K8S Secret as Deployment
  Password under `hushDeployment.secretKeyRef.tokenKey` key name

## hush-sensor 0.19.0 - 2025-06-10

### Added

- add `Connector` Deployment

### Changed

- make the `sensor` DaemonSet optional
- set `sentry` and `vermon` DNS policy to `ClusterFirst` as those services do not run
  on Host network
