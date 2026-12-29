<!-- markdownlint-configure-file { "MD024": { "siblings_only": true } } -->

# Changelog

All notable changes to this project will be documented in this file.

## Unreleased

### Added

- `accessManager.vectorEventBufferSize`, `32Mi` by default: the size of the
  buffer that holds events until they are sent to Hush in batches. Until now it
  held 250 events, and a busy access manager could lose activity events. An
  access manager under a heavier load can hold more, with the memory limit raised
  along with it:

  ```yaml
  accessManager:
    vectorEventBufferSize: 64Mi
    vectorResources:
      limits:
        memory: "512Mi"
  ```

  A full buffer of the default size takes about 100Mi of memory. An install that
  lowers `accessManager.vectorResources.limits.memory` needs room for it.

## hush-am 0.39.0 - 2026-12-28

### Added

- `admissionController.spireAgentVolume` chooses the volume that mounts the
  SPIRE agent socket into injected workloads, `csi` or `hostPath`, separately
  from `spireAgent.csiDriver.enabled`, which installs the CSI driver. When it is
  not set, the volume is `csi` with the driver enabled and `hostPath` without
  it, as before.

  To go back from the CSI volume to the host path without removing access
  policies:

  1. Namespaces that enforce the `baseline` or `restricted` Pod Security
     Standard reject pods with a host path volume, so relax them first.
  2. Choose the host path and keep the driver enabled:

     ```yaml
     admissionController:
       spireAgentVolume: hostPath
     spireAgent:
       csiDriver:
         enabled: true
     ```

  3. Once the old access manager pod is gone, restart the injected workloads.
     Until then new pods can still get the previous volume. A pod keeps the
     volume it was created with.
  4. With the driver running on every node, wait until no pod uses the CSI
     volume. A pod in `Terminating` still uses it.
  5. Set `spireAgent.csiDriver.enabled` to `false`.

  In the other direction, enable the driver with `spireAgentVolume: hostPath`
  first, and choose `csi` once the driver runs on every node, so that no new
  pod waits for it.

## hush-am 0.38.1 - 2026-12-28

### Changed

- bump the app version to `v0.40.0`.

  - credentials for Coralogix: a team API key or a Send-Your-Data key with
    the presets and permissions the privilege names, created on grant and
    deleted on revoke. The key does not expire, and Coralogix accepts a
    deleted one for about 8 more minutes. The root key must be a team API key
    with the `APIKeys` preset, and the access manager must reach the API of
    the team's region, such as `api.us1.coralogix.com`.
  - glibc and PCRE2 security fixes.

## hush-am 0.38.0 - 2026-12-17

### Changed

- bump the app version to `v0.39.0`.

  - credentials for Unit: an Org API token of the root token's Unit user,
    with the scopes the privilege names, optionally limited to IPv4
    addresses and to accounts or cards, created on grant and deleted on
    revoke. The token expires after a year. The root token must hold every
    scope its privileges grant, and the access manager must reach
    `api.s.unit.sh` for a sandbox root or `api.unit.co` for a live one. A
    workload can mint further tokens of the same Unit user with its own, and
    revoke does not delete those.
  - SPIRE 1.16.1, for security fixes.
  - each credential of a MongoDB or MongoDB Atlas privilege gets a role for
    its own database. Two credentials with different databases shared the
    role of the first one, so the second was refused on its own database
    and could read the first one's. A credential issued before the upgrade
    keeps its role until it is re-issued.
  - a MongoDB Atlas privilege can grant the same action on several
    databases, or on a database and one of its collections, which failed
    before.
  - a pod whose container sets `command` gets its secrets even when the
    registry of its image does not answer.
  - the access manager and diag ask the cloud metadata address
    169.254.169.254 for Google or Azure registry credentials only when an
    image needs them. They no longer ask at startup, which a mesh that
    blocks that address logged as denied.

- bump the default spire-agent image to `v0.39.0`, which brings SPIRE 1.16.1
  and its security fixes. The upgrade restarts spire-agent on every node.

## hush-am 0.37.0 - 2026-12-12

### Changed

- bump the app version to `v0.38.0`, which brings Go security fixes.

- bump the default spire-agent image to `v0.38.0`, which keeps SPIRE 1.15.5
  and brings the same Go security fixes. The upgrade restarts spire-agent on
  every node.

## hush-am 0.36.0 - 2026-12-10

### Added

- `diagnostics.skipChecks`: a list of diagnostic checks to leave out. A
  listed check is not run; it is still reported, with status `skipped`, and
  does not affect the overall result.

  ```yaml
  diagnostics:
    skipChecks:
      - registry
  ```

  It needs an app version later than `v0.36.0`. With an older one, set
  through `image.tag`, the diagnostics container does not start when the
  list is not empty.

- `diagnostics.checks`: a list of the diagnostic checks to run, for running
  only some of them. A check that is not listed is not run and not reported.
  Empty, the default, runs all of them.

  ```yaml
  diagnostics:
    checks:
      - spire
      - secret-store
  ```

- `spireAgent.csiDriver.enabled` mounts the SPIRE agent socket into injected
  workloads through a CSI driver rather than a host path volume, so that they
  run in namespaces that enforce the `baseline` Pod Security Standard. The
  chart then also runs the driver on every node spire-agent runs on.

  ```yaml
  spireAgent:
    csiDriver:
      enabled: true
  ```

  It needs an app version later than `v0.36.0`. With an older one, set
  through `image.tag`, the access manager does not start.

  Only pods created after the upgrade get the CSI volume, so restart the
  injected workloads. A pod on a node where the driver is not running yet
  waits in `ContainerCreating` until it is.

  Before turning the option off, or uninstalling, make sure that no running
  pod uses the CSI volume: remove the access policies of the injected
  workloads and restart them. Otherwise such a pod, once deleted, stays in
  `Terminating` until the driver runs on its node again, which also holds up
  node drains.

  Set `spireAgent.csiDriver.kubeletDir` when the kubelet keeps its data
  somewhere other than `/var/lib/kubelet`.

  The driver keeps its own version when the chart moves to a new app version,
  so an upgrade restarts it on every node only when the driver itself
  changes.

### Changed

- bump the app version to `v0.37.0`.

  - the `hush-init` and `hush-files` containers that the injector adds to
    workloads drop all capabilities, do not allow privilege escalation, use
    the `RuntimeDefault` seccomp profile unless the pod sets one, and run as
    non-root unless the pod sets `runAsUser: 0`. A workload that passes the
    `restricted` Pod Security Standard then still passes it once injected,
    with `spireAgent.csiDriver.enabled` set.

### Fixed

- `diagnostics.interval`, `diagnostics.retryInterval` and
  `diagnostics.perCheckTimeout` were ignored and now take effect. With the
  defaults, the retry interval becomes 15 minutes, as documented, rather
  than 5.

## hush-am 0.35.0 - 2026-12-08

### Added

- `spec.tags` on `AccessCredential` and `AccessPolicy`: a map of tags such as
  `owner: payments`, sent to Hush UAM, where hush-exporter can turn them into
  metric labels. An empty value makes a key-only tag.

  ```yaml
  apiVersion: am.hush.security/v1alpha1
  kind: AccessPolicy
  spec:
    tags:
      owner: payments
      pci: ""
  ```

  As with `priority`, a manifest that omits `tags` leaves the tags in Hush
  UAM unchanged; `tags: {}` clears them.

  **Apply the CRDs before upgrading**, as described under Upgrading in this
  chart's README -- `helm upgrade` never updates them. Until they are
  applied, `kubectl apply` refuses a manifest that sets `tags`, and a client
  that skips field validation stores the manifest without them.

  **Add `tags` to a manifest only after the upgrade has finished.** Tags set
  earlier can be dropped from the stored credential or policy, or never
  reach Hush UAM, and nothing reports it. To recover them, re-apply the
  manifest after the upgrade together with another change to its spec, such
  as its `description`.

### Changed

- bump the app version to `v0.36.0`.

  - the access manager, admission controller, diag and `vector` containers,
    and the `hush-init` and `hush-files` containers that the injector adds to
    workloads, run as uid 65532 rather than root, unless the pod sets
    `runAsUser`. The api-controller moves from uid 999 to 65532.
  - `accessManager.port` and `admissionController.port` must be 1024 or
    above, unless the network namespace of the pod lowers
    `net.ipv4.ip_unprivileged_port_start`. On the host network, where the
    access manager runs by default, that is the node's own setting.
  - a workload that sets `runAsNonRoot` without `runAsUser` starts with its
    injected secrets. Until now the kubelet refused to start `hush-init`.
  - a pod that sets `runAsUser` and has a volume policy along with a workload
    identity federation or GitHub App policy no longer fails to start when
    `admissionController.injectorFailureStrategy` is `abort`, and no longer
    logs a failure at every refresh of its secrets.

- bump the default spire-agent image to `v0.36.0`, which keeps SPIRE 1.15.5
  and brings glibc security fixes. The upgrade restarts spire-agent on every
  node.

- the `vector` containers keep their data directory, `/var/lib/vector`, on a
  volume of their own and no longer write to their root filesystem, so they
  run where a policy requires a read-only root filesystem.

## hush-am 0.34.2 - 2026-12-06

### Changed

- bump the app version to `v0.35.0`.

  - credentials for Cloudflare: an account API token with the permission
    groups, resources and client IP addresses the privilege names, created on
    grant and deleted on revoke. The same token also serves as S3 credentials
    for R2. The token expires after 730 days. The root token needs the
    `Account API Tokens` `Edit` permission, and the access manager must reach
    `api.cloudflare.com`.
  - Cloudflare R2 credentials are no longer created or revoked. Grant R2
    buckets through the `r2_buckets` grants of a Cloudflare privilege instead.
  - a user claims authority must serve its keys from an HTTPS `jwks_uri` that
    does not redirect, in at most 64 KiB, and userinfo is read over HTTPS only.
    A policy that relies on an `http` or redirecting `jwks_uri`, or on userinfo
    from an `http` issuer, stops matching until those URLs move to HTTPS and the
    `jwks_uri` names the final location of the keys.
  - tokens of a user claims authority keep verifying while the authority fails
    to serve its keys, even after a token with an unknown key arrives, and a
    key the authority removes is refused within about 15 minutes.
  - some new or changed policies, such as several created together, no longer
    wait up to 10 minutes before workloads can use them.
  - the diagnostics report is logged as one line, so log collectors keep it as
    one entry rather than one entry per line, some of them marked as errors.
  - glibc security fixes.

## hush-am 0.34.1 - 2026-11-24

### Changed

- bump the app version to `v0.34.0`.

  - credentials for Cloudflare R2: S3 credentials backed by an account API
    token, created on grant for the privilege's buckets or for the account,
    and deleted on revoke. The token expires after 730 days. The root token
    needs the `Account API Tokens` `Edit` permission, and the access manager
    must reach `api.cloudflare.com`.
  - credentials for Statsig: a server secret or client API key, created
    through the Statsig Console API on grant and deleted on revoke. The root
    Console API key needs `omni_read_write` and `can_access_keys`, and the
    access manager must reach `statsigapi.net`. Statsig takes up to about five
    minutes to accept a new key.
  - a MySQL or MariaDB `ssl_mode` means what it means to MySQL's
    `--ssl-mode`. `preferred` falls back to plaintext when the server has no
    TLS, `required` requires TLS without verifying the certificate, and
    `verify-ca` verifies the certificate chain, which it skipped before. A
    credential that relies on `required` to verify the server should move to
    `verify-identity`. An older hush-am, after a rollback, cannot revoke a user
    created over plaintext or with a certificate that does not verify.
  - MySQL and MariaDB users get passwords with a digit, both letter cases and
    a symbol, which MariaDB Cloud and MySQL's `validate_password` accept. A
    credential that already failed on the password policy needs a new version.
  - a native Kafka privilege can name the `CreateTokens`, `DescribeTokens` and
    `TwoPhaseCommit` operations and the `User` resource type.
  - security fixes in the MySQL driver.

## hush-am 0.34.0 - 2026-11-16

### Changed

- bump the app version to `v0.33.0`.

  - a MongoDB Atlas privilege can grant built-in roles, such as
    `clusterMonitor@admin`. A role that an older hush-am created without
    them gets them the next time a credential of that privilege is granted,
    and so does every user holding it.
  - Go and glibc security fixes.

- bump the default spire-agent image to `v0.33.0`, which keeps SPIRE 1.15.5
  and brings the same Go and glibc security fixes. The upgrade restarts
  spire-agent on every node.

## hush-am 0.33.2 - 2026-11-12

### Changed

- bump the app version to `v0.32.0`.

  - credentials for Redis Cloud: a database user, created through the Redis
    Cloud API on grant and deleted on revoke. The access manager must reach
    `api.redislabs.com`, and must be admitted by the IP allow list of the API
    user key when the key has one. The database must run Redis 6.2 or later.
  - the gh setup for GitHub App tokens keeps the `GH_PROMPT_DISABLED` or
    `GH_NO_UPDATE_NOTIFIER` a container sets in `env`.

## hush-am 0.33.1 - 2026-11-10

### Changed

- bump the app version to `v0.31.0`, which delivers GitHub App installation
  tokens to pods: the token file is named by `HUSH_GITHUB_TOKEN_FILE`, and gh
  and git are set up to use it. The git setup needs git 2.31 or later, and
  is skipped in a container that takes env through `envFrom`. The access
  manager must reach `api.github.com`.

  - a policy that keeps failing is reported in the activity log once every
    10 minutes rather than on every retry.
  - the access manager keeps a credential it cannot revoke yet, rather than
    drop it unrevoked: one in a secret store that failed to load, or of a
    kind only a newer hush-am or hush-agw knows.

## hush-am 0.33.0 - 2026-11-05

### Changed

- bump the app version to `v0.30.0`, which issues credentials for Apache
  Pinot: a broker user that reads only the privilege's tables, created on
  grant and deleted on revoke. The Pinot controller must run ZooKeeper basic
  auth access control, and a privilege that excludes tables needs Pinot 1.4
  or later.

  - `kubectl cp` works again on the hush-am images.

- bump the default spire-agent image to `v0.30.0`, which keeps SPIRE 1.15.5
  and moves to the base of the other images, so `kubectl cp` works on it
  again too.

## hush-am 0.32.3 - 2026-11-02

### Changed

- bump the app version to `v0.29.0`, whose access manager and api-controller
  reconnect promptly when their connection to the Hush API dies silently, for
  example after the cluster's egress IP changes.

## hush-am 0.32.2 - 2026-11-01

### Changed

- bump the app version to `v0.28.0`, which brings security fixes.

## hush-am 0.32.1 - 2026-10-26

### Changed

- remove annotations that were interfering with the release workflow.

## hush-am 0.32.0 - 2026-10-26

### Changed

- bump the app version to `v0.27.0`, whose images are rebuilt on minimal
  bases free of the operating system packages, and their CVEs, that
  scanners reported in earlier images. It also brings Go and SPIRE 1.15.5
  security fixes.

  - every x86-64 node now needs an x86-64-v2 CPU to run the hush-am pods,
    spire-agent included, and the pods the injector adds secrets to. On an
    older CPU such an injected pod does not start, whatever
    `admissionController.injectorFailureStrategy` says.
  - a credential that keeps failing to be delivered shows as failed after a
    few retries, and again when retries run out two hours later, for every
    kind of credential. Its activity log shows the failure at those two
    points instead of at every retry.
  - a target that cannot be reached, such as a database that is still
    starting, is now retried, instead of left without its credential until
    the access policy changes or the access manager restarts. A wrong host
    is retried too, so it shows as failed after a few retries instead of at
    once.

- bump the default spire-agent image to `v0.27.0`, which brings SPIRE 1.15.5
  on the same minimal base.

- a pre-created Secret (`hushDeployment.secretKeyRef`) now takes precedence
  over the inline `hushDeployment.token`/`password`, as the comments on
  those two values said; the overridden inline value is no longer stored in
  the chart's Secret.
- under `hushDeployment.authMode: oidc` an inline `hushDeployment.password`
  is no longer stored in the chart's Secret.
- an empty `hushDeployment.sensorDeploymentSecretName` now requires the
  chart's own credentials instead of referencing a Secret with no name.
- the next upgrade restarts every workload once, including the spire-agent
  DaemonSet on each node: the deployment identity env entries moved to the
  front of each container's env, which changes the pod templates.

### Fixed

- `accessManager.annotations` and `spireAgent.annotations` failed to render
  when set as a map ("wrong type for value; expected string"). A block
  string, the one form that did render, still does.
- a numeric `hushDeployment.token` or `hushDeployment.password` given with
  `--set` failed the render ("wrong type for value; expected string; got
  int64"); it is now stored as given. A bare number in a values file is
  refused with a message to quote it.

## hush-am 0.31.0 - 2026-10-21

### Changed

- bump the app version to `v0.26.0`.

  - a MongoDB privilege whose grants apply to every database needs a
    credential whose `auth_source` is `admin`, since MongoDB allows such a
    resource only in a role scoped to `admin`. On any other `auth_source` it
    now fails at once as a configuration error, instead of being retried
    for up to two hours.

## hush-am 0.30.0 - 2026-10-20

### Added

- `secretStore.kind` accepts `az_key_vault`, storing secrets in an Azure Key Vault.
  Configure it under `secretStore.azKeyVault`:

      secretStore:
        kind: "az_key_vault"
        prefix: "acme-prod"
        azKeyVault:
          vaultUrl: "https://acme-prod.vault.azure.net"
          auth:
            method: "default"

  Two auth methods. `default` uses the pod's own identity, which on AKS means
  workload identity: set `accessManager.workloadIdentity.azure.clientId` and
  nothing secret is configured in the chart. `client_secret` uses a service
  principal, taking the secret inline or from a Secret that already exists.

  The vault must **not** have purge protection enabled. A deleted Key Vault
  secret keeps its name reserved for the vault's retention period, 7 to 90
  days, and a write to that name is refused until it is purged, so the access
  manager purges on delete. This is not housekeeping: relocating a secret
  deletes a name and creates it again in the same operation, and a reserved
  name refuses the create. A vault that forbids purging leaves every deleted
  name unusable for the retention period and the store never becomes ready.

  The identity needs four permissions on the vault's secrets -- get, set,
  delete and purge -- in whichever permission model the vault uses;
  `Key Vault Secrets Officer` covers all four.

  The prefix cap for this kind is **32 characters**, not the 80 the others
  carry: a Key Vault secret name is limited to 127, and the namespace and key
  take the rest. Its alphabet allows no punctuation but `-`.

  `azKeyVault.auth.clientSecret` and `azKeyVault.timeout` are carried whatever
  `secretStore.kind` is, so a store created through the Hush API takes them
  from this deployment as well.

### Changed

- bump the app version to `v0.25.0`, which supports the `az_key_vault` secret
  store and brings security fixes and SPIRE 1.15.4.

  - access policies that deliver the same environment variable, file or cloud
    identity to a workload at equal priority, where only one of them takes
    effect, now get a warning in their activity log. Set `spec.priority` to
    decide which wins.
  - a dynamic credential whose rotation stalled when the access manager
    replica handling it stopped is now rotated. A rotation that keeps failing
    is retried by every replica, so its failures appear once per replica in
    the activity log.
  - an Elasticsearch node that never answers no longer holds up the delivery
    of other credentials.

- bump the default spire-agent image to `v0.25.0`, which brings SPIRE 1.15.4.
  The first upgrade after this restarts spire-agent pods once to roll out the
  new image.

- `secretStore.gcp.credentials_json` now applies whatever `secretStore.kind`
  is, so a `gcpsm` store created through the Hush API can use the key from a
  deployment of any kind. Before, it was used only under `kind: gcpsm`; a
  deployment that set it under another kind had it ignored, and uses it from
  this version.

## hush-am 0.29.0 - 2026-10-08

### Added

- add `spec.priority` to the `AccessPolicy` CRD, to decide which policy wins
  when several deliver the same environment variable, file or cloud identity
  to a workload: the higher priority wins. It takes a value from 0 to 1000
  and defaults to 0, so existing policies behave as before until one is
  given a priority.

  ```yaml
  apiVersion: am.hush.security/v1alpha1
  kind: AccessPolicy
  spec:
    priority: 10
  ```

  As with `enabled`, a manifest that omits `priority` leaves the value set in
  Hush UAM unchanged, so removing it from a manifest does not reset it to 0.

  **Apply the CRDs before upgrading**, as described under Upgrading in this
  chart's README -- `helm upgrade` never updates them. Until they are
  applied, `kubectl apply` refuses a manifest that sets `priority`, and a
  client that skips field validation stores the manifest without it.

  **Add `priority` to a manifest only after the upgrade has finished.** A
  priority set earlier can be dropped from the stored policy, or never reach
  Hush UAM, and nothing reports it. To recover one, re-apply the manifest
  after the upgrade together with another change to the policy's spec, such
  as its `description`.

### Changed

- bump the app version to `v0.24.0`, which applies `spec.priority` and fixes
  concurrent requests to a Vault secret store failing when its token expires.

  A `kubernetes` or `jwt` login to Vault now needs the token this chart
  projects for Vault, and no longer falls back to the access manager's own
  service account token. The chart projects it when `secretStore.kind` is
  `hc_vault` with one of those methods, or when
  `secretStore.hcVault.auth.audience` is set to an audience the Vault role
  binds. Without either, such a store stops working.

## hush-am 0.28.0 - 2026-09-25

### Added

- `secretStore.kind` accepts `hc_vault`, storing secrets in a HashiCorp Vault
  KV version 2 mount. Configure it under `secretStore.hcVault`:

      secretStore:
        kind: "hc_vault"
        prefix: "hush"
        hcVault:
          address: "https://vault.example.com:8200"
          mount: "hush-kv"
          auth:
            method: "kubernetes"
            role: "hush-access-manager"

  `address` is required and must be https; a plaintext address is refused at
  install. `mount` defaults to `secret` and must be KV version 2, which the
  access manager checks at startup and refuses version 1. `namespace` names
  a Vault Enterprise namespace and stays empty on Community Edition.
  `caCert` takes the PEM bundle of a private CA, and is not needed for a
  certificate that chains to a CA the container already trusts.

  `auth.method` is one of three:

  - `kubernetes` (the default) presents the pod's service account token, which
    Vault validates by calling the cluster's TokenReview API. Vault must be
    able to reach the API server.
  - `jwt` presents the same token, whose signature Vault verifies against the
    cluster's public keys, set on its jwt auth mount either as static keys or
    as the cluster's OIDC discovery or JWKS URL. With static keys Vault needs
    no network access to the cluster, but the keys must be updated when the
    cluster rotates them.
  - `token` uses a token given in `auth.token`, or taken from a pre-existing
    Kubernetes Secret named by `auth.tokenSecretRef`. Nothing renews it, so it
    stops working when it expires; intended for testing.

  `kubernetes` and `jwt` need `auth.role`, and mount a service account token
  projected for Vault alone, separate from the one the Hush OIDC assertion
  uses -- the audience a Vault role accepts is the operator's choice and has no
  reason to match the one Hush issues against. Set `auth.audience` to an
  audience the role binds: `audience` on an `auth/kubernetes` role,
  `bound_audiences` on an `auth/jwt` role. Left empty, the token carries the
  cluster's default audience, and a `jwt` role must bind that default: it
  refuses every token when it binds none.

  The Vault role must bind the access manager's service account and the
  namespace the chart is installed in, and grant a policy carrying at least:

      path "<mount>/data/<prefix>/*"     { capabilities = ["create", "update", "read"] }
      path "<mount>/metadata/<prefix>/*" { capabilities = ["read", "delete"] }

  No `list` is needed. A policy missing the metadata grants yields a store
  that reads and writes but can never delete.

  Set `max_versions=1` on a mount holding dynamic credentials. A dynamic
  credential is refreshed in place at the same key, so every refresh leaves the
  one it replaced as a retained version, readable under the same `read` this
  policy grants: a policy matches a path, and the version is a query parameter.

  Leave the role's default policy in place too: `renew-self`
  rides on it, so a role with `token_no_default_policy=true` cannot renew its
  token and falls back to logging in again whenever a request is denied.

  `caCert`, `timeout`, `auth.audience`, `auth.token` and `auth.tokenSecretRef`
  also apply to the `hc_vault` secret stores created through the Hush
  platform, whatever `secretStore.kind` is, and are shared by all of them. A
  deployment keeping its default store in Kubernetes Secrets can still serve a
  Vault store whose role binds the `vault` audience:

      secretStore:
        kind: "kubesecrets"
        hcVault:
          auth:
            audience: "vault"

  This needs an access manager that supports the `hc_vault` secret store. An
  older image installs and then fails to start, reporting an unknown secret
  store kind.

  `secretStore.prefix` takes the same per-kind treatment the other kinds
  got in 0.27.0. For `hc_vault` the punctuation is `- _ .` with `/`
  separating segments, since the prefix is a KV v2 path under the mount.

### Changed

- bump the app version to `v0.23.0`, which supports the `hc_vault` secret
  store and applies access policies granting Snowflake `IMPORTED PRIVILEGES`,
  which failed before.

- bump the default spire-agent image to `v0.23.0`, which brings security
  fixes. The first upgrade after this restarts spire-agent pods once to roll
  out the new image.

## hush-am 0.27.0 - 2026-09-20

### Added

- `accessManager.workloadIdentity.aws.oidc.role` names an AWS IAM role the access
  manager assumes with its own Kubernetes service account token. This reaches an
  AWS secret store, and an ECR registry, from a cluster that has no IRSA, with no
  AWS access key kept in the cluster.

  Enable the cluster OIDC issuer, register it as an IAM OIDC identity provider,
  and let the role be assumed over that provider by the access manager's service
  account. Its subject is `system:serviceaccount:<namespace>:<account>`, where
  `<account>` is the service account name the chart derives from the release,
  `hush-am-access-manager` for a release named `hush-am`.

  `accessManager.workloadIdentity.aws.oidc.audience` is the audience the identity
  provider is registered with. It defaults to `sts.amazonaws.com`, the audience
  IRSA uses on EKS.

  The role is an AWS identity like `irsa`, so setting it also takes the access
  manager pod off the host network, where it no longer reaches the node's own
  cloud credentials. Reading image manifests from the registry of the cloud the
  cluster runs in may then need that cloud's workload identity configured
  alongside the role:

  ```yaml
  accessManager:
    workloadIdentity:
      aws:
        oidc:
          role: "arn:aws:iam::000000000000:role/access-manager"
      # On AKS, for an Azure container registry
      azure:
        clientId: "00000000-0000-0000-0000-000000000000"
      # On GKE, for a Google container registry
      gcp:
        sa: "access-manager@my-project.iam.gserviceaccount.com"
  ```

  It cannot be combined with any other AWS credential:
  `accessManager.workloadIdentity.aws.irsa`, `secretStore.aws.irsa`,
  `containerRegistry.aws.irsa` or `secretStore.aws.access_key`.

### Changed

- bump the app version to `v0.22.0`, which brings security fixes and SPIRE
  1.15.3.

  With `accessManager.kind` set to `statefulset`, the upgrade migrates the
  SPIRE datastore and cannot be rolled back without restoring it from a backup
  taken beforehand.

- bump the default spire-agent image to `v0.22.0`. The first upgrade after this
  restarts spire-agent pods once to roll out the new image.

- the api controller role now grants `events` in the `events.k8s.io` API group
  beside the core one. From the paired app version on, the controller records
  its `AccessPolicy`, `AccessCredential` and `AccessPrivilege` events through
  `events.k8s.io/v1`, and RBAC matches on the API group, so without this rule
  the api server refuses every one of them.

- `secretStore.prefix` was validated by one pattern for every backend,
  `^[a-z][a-z0-9]{0,9}$`: ten characters, lowercase, no punctuation. It may now
  be up to **80 characters** and carry the punctuation the backend named by
  `secretStore.kind` accepts.

      kind         punctuation      notes
      awssm        - _ . + = @ /
      awsssm       - _ . /          at most 9 '/'-separated segments in the
                                    prefix; may not start with "aws" or "ssm"
      gcpsm        - _
      kubesecrets  - .              a Kubernetes Secret name

  Lowercase, and a leading digit is now allowed. Punctuation separates segments
  and may not lead or trail one, so `acme/prod/secrets` is accepted while
  `/acme` and `acme/` are not. It may sit next to itself where the kind's
  charset allows the character -- `acme__prod` on `awsssm` -- except the
  separator, and except `.`, which may not repeat for any kind: `acme..prod`
  is an empty label in a Kubernetes Secret name. Each malformation says which
  it is rather than reporting a generic invalid prefix. A prefix cannot be
  changed once secrets exist under it.

  Every value the old pattern accepted still passes, with one exception: for
  `awsssm`, a prefix beginning "aws" or "ssm" is now refused, because Parameter
  Store reserves both and the prefix is the first path element of every
  parameter name. Such an install could never write a secret, so it now fails
  the install rather than every write.

  **A prefix outside the path the access manager's credential covers installs
  cleanly, then fails every write and stays in `error` with a config that
  cannot be edited.** For AWS that credential is an IRSA policy naming
  `secret:<prefix>/*`, and the boundary is a path: under `acme/*`, `acme/prod`
  works and `acme_prod` does not. For `kubesecrets` it is this chart's own
  namespace plus `secretStore.k8s.additionalNamespaces`.

- the vector sidecars now request `96Mi` of memory instead of `64Mi`, under
  `accessManager.vectorResources`, `apiController.vectorResources` and
  `diagnostics.vectorResources`: their resting usage grew past the old
  request. The `256Mi` limit is unchanged. An install that pins these values
  itself should raise them:

  ```yaml
  accessManager:
    vectorResources:
      requests:
        memory: "96Mi"
  ```

## hush-am 0.26.0 - 2026-09-08

### Changed

- bump the app version to `v0.21.0`

  This simplifies `Azure Redis` connector logic, and includes internal improvements.

  The chart is changed to fulfill the new env var contract.

## hush-am 0.25.1 - 2026-09-03

### Changed

- bump the app version to `v0.20.2`.

  This contains a fix for Temporal Cloud connector to issue credentials with maximal
  allowed expiration of 2 years, instead of previous 30 days. This allows workloads
  receiving credentials via env vars to run without restart up to that longer period.

## hush-am 0.25.0 - 2026-08-30

### Added

- `admissionController.failurePolicy` selects what happens to a pod when
  admission does not complete. The default is `Ignore`: the pod is admitted
  without injection, and because Kubernetes never re-runs admission on an
  existing pod, it stays uninjected until something recreates it. `Fail` rejects
  the creation instead, and the controller owning the pod retries it, so the pod
  appears once admission succeeds. This covers every way the call itself can
  fail, not only a controller that is not running, so a cause which does not
  clear keeps the pod rejected.

  That retry is the client issuing the CREATE again; nothing in Kubernetes
  re-runs admission. ReplicaSets, StatefulSets, DaemonSets and Jobs retry
  indefinitely, but a pod created with no owning controller gets one error, a
  static pod runs anyway because only its mirror pod is admitted, and a Job past
  `activeDeadlineSeconds` or a CronJob run missed past `startingDeadlineSeconds`
  stops retrying. Both values also decide only what happens when the webhook
  cannot be called: if it answers but its patch cannot be applied to the pod,
  the creation is rejected either way.

  `Fail` blocks the creation of every pod the webhook is invoked on for as long
  as admission keeps failing, so scope the webhook to the workloads that need
  Hush Access Management:

  ```yaml
  admissionController:
    failurePolicy: "Fail"
    objectSelector:
      type: "labels"
      labels:
        am.hush.security/admission: "true"
  ```

  The label `am.hush.security/admission: "true"` is the installation's own and
  nothing sets it, so with this pairing every workload that needs Hush Access
  Management must carry it. Put it on the **pod template** --
  `spec.template.metadata.labels` of a Deployment, StatefulSet, DaemonSet or
  Job, not the workload's own labels -- because the object the selector matches
  is the pod. A pod without the label is never sent to the webhook, so it is
  admitted without injection and without any rejection to notice.

  The release namespace must stay outside the webhook's scope. With it in scope,
  `Fail` rejects the creation of the access manager's own pod, which is the pod
  that serves the webhook, so the release cannot start and no retry recovers it;
  the chart refuses to render that combination. The default `not_names`
  namespace selector keeps the webhook out of the release namespace,
  kube-system, kube-public and kube-node-lease; workloads in any other namespace
  are gated like the rest.

### Changed

- shutting down the access manager now keeps within
  `accessManager.terminationGracePeriodSeconds` while it finishes the admission
  calls it is already serving, so lowering that value shortens the time those
  calls are given rather than letting them be cut off. A cut-off call counts as
  a failed admission, and under the default `failurePolicy` of `Ignore` that
  starts the pod without injection. Nothing to configure, though the behaviour
  needs an app version that reads the value; an older one shuts down as before.

## hush-am 0.24.0 - 2026-08-18

### Changed

- the admission controller no longer uses a certificate authority baked into
  its image. It now generates a CA per cluster, stored in a secret in the
  release namespace, and publishes that CA into the webhook's `caBundle` itself,
  re-checking on a timer so a cleared or drifted `caBundle` self-heals. The
  chart and image must be upgraded together.

  Publishing is the running controller's own work, so it needs nothing
  configured and behaves the same under every delivery tool (helm, ArgoCD, Flux,
  and raw `kubectl`/kustomize applies).

  During the first upgrade there is a short window, bounded by the rollout, in
  which pods may be created without injection. Prefer a low-churn period. The CA
  secret is not tracked by helm and is not to be deleted; to replace the CA
  deliberately, contact Hush support.

- the chart now requires an app version that ships the admission controller
  which generates and publishes the CA. The chart and image are a matched pair
  and neither half works alone. Both mismatches fail loudly rather than
  degrading: the admission controller exits at startup and the pod
  restart-loops. Do not pin `image.tag` across this upgrade.

- rolling back to an earlier chart version is not supported across this
  upgrade. The previous chart and image restore the certificate authority whose
  private key ships inside the image, which is exactly what this release
  removes, so a rollback reinstates that exposure. If an upgrade has to be
  reversed, contact Hush support.

- a new ClusterRole, `<release>-hush-am-access-manager-webhook-publisher-cluster-role`,
  grants `patch` on the mutating webhook configuration, restricted by name to
  this release's own object, so the controller can keep its `caBundle`
  published. It is bound to the access-manager ServiceAccount alone rather than
  added to the common ClusterRole, which the spire-agent DaemonSet also uses.
  The chart always renders both, so a normal upgrade grants it. If RBAC is
  instead managed out of band --
  a policy engine that rejects the rule, or a ClusterRole edited or pruned
  outside helm -- the grant is the one prerequisite whose absence is quiet: the
  controller starts, serves, and stays ready, but every publish is denied, so
  `caBundle` is never written and the webhook admits pods without injection.
  `patch` on the named object is the whole grant; the controller never reads,
  lists or watches it. The `webhook-cert` diagnostic check reports this state.

### Added

- `admissionController.caBundleRepatchInterval` (default `2m`), the steady-state
  interval at which the controller re-publishes its CA. Install, upgrade and CA
  changes publish promptly regardless; this is the drift-repair backstop and it
  sets the audit-log volume at one write per webhook entry per interval.
  Shorten it on high-churn clusters.

## hush-am 0.23.0 - 2026-08-06

### Added

- `status.foreignId` on `AccessCredential`, `AccessPrivilege` and `AccessPolicy`.
  The api-controller records here the identifier by which this cluster knows the
  resource, so a cluster rebuilt from scratch recognises the entities its
  predecessor created instead of creating a second set.

  Nothing in a manifest changes: the field is written by the controller only, and
  it is additive, so existing custom resources stay valid.

  **Apply the CRDs before upgrading**, as described under Upgrading in this
  chart's README -- `helm upgrade` never updates them. Skipping it leaves the
  field undeclared; the api-controller detects that and keeps its previous
  behaviour, so nothing breaks, but a rebuilt cluster goes on duplicating
  entities until the CRDs are applied.

### Changed

- bump the app version to `v0.19.0`. This adds support for taking over gitops-managed
  objects by their K8S unique identifier (requires CRD additions above) when no
  status is found in (possibly re-created from scratch) cluster.

## hush-am 0.22.1 - 2026-08-03

### Changed

- bump the app version to `v0.18.0`. This adds support for AMR (Azure Managed Redis).
  The chart itself remains unchanged.

## hush-am 0.22.0 - 2026-07-23

### Added

- `accessManager.forcePodNetwork` to keep the access-manager Pod on the Pod
  network even when the chart would otherwise place it on the host network to
  reach cloud instance metadata. Use on installations that do not rely on
  instance-profile credentials (e.g. on-prem), where node-to-node connectivity
  to the SPIRE server port may be blocked by a firewall. `false` by default,
  which keeps the current auto-detection (backward compatible). When enabled,
  the Pod can no longer reach node-local instance metadata and cannot use
  instance-profile credentials, so cloud access must use workload identity
  (IRSA on AWS, a GCP service account, or an Azure client ID); the admission
  controller correspondingly stops authenticating to the container registry
  through the EC2 instance role. Example:

  ```yaml
  accessManager:
    forcePodNetwork: true
  ```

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

## hush-am 0.21.0 - 2026-07-19

### Added

- `secretStore.k8s.additionalNamespaces` to grant the access manager write
  access to secrets in namespaces other than its own, for k8s secret stores
  placed there via the Secret Store API. The grant is scoped to each listed
  namespace (which must already exist), never cluster-wide. Example:

  ```yaml
  secretStore:
    k8s:
      additionalNamespaces:
        - team-a
        - team-b
  ```

### Changed

- the access manager no longer gets cluster-wide write access to Secrets. When
  the k8s secret store uses a namespace other than its own, write access is
  granted only in that namespace (a namespaced RoleBinding). Cluster-wide
  access to Secrets is now read-only, as needed for reading image-pull secrets.

## hush-am 0.20.0 - 2026-07-06

### Added

- add a PodDisruptionBudget for the access manager so that voluntary node
  disruptions (drain, autoscaler consolidation) evict at most one
  access-manager pod at a time. Created only when `accessManager.replicas`
  is greater than 1. Disable with
  `accessManager.podDisruptionBudget.enabled: false`.

## hush-am 0.19.1 - 2026-07-05

### Changed

- bump `appVersion` from `v0.15.0` to `v0.16.0`. No chart-template changes.

## hush-am 0.19.0 - 2026-06-25

### Added

- `admissionController.injectorSpireAgentWaitDuration` /
  `injectorSpireAgentWaitStep` to control how long an injected workload waits
  for the node's SPIRE agent before starting. Unset by default (the injector's
  built-in 30s timeout, after which the workload starts without its injected
  secrets if the agent is not ready). Set `injectorSpireAgentWaitDuration` to
  `"-1s"` to wait indefinitely (recommended where nodes scale up, e.g.
  Karpenter) or to a bounded duration like `"300s"`.
- `admissionController.injectorFailureStrategy` to choose what happens when the
  injector cannot fetch a workload's secrets: unset keeps the default
  (`continue` -- the workload starts without its injected secrets); `"abort"`
  fails the workload so it never starts without them.

### Changed

- bump `appVersion` from `v0.14.0` to `v0.15.0`, which ships the injector
  image that reads the new `injectorSpireAgentWaitDuration` /
  `injectorSpireAgentWaitStep` knobs, so the wait knob now functions.
- bump the default spire-agent image to `v0.14.0`. The first upgrade after this
  restarts spire-agent pods once to roll out the new image.
- spire-agent pods no longer restart on every chart upgrade, but only when
  their actual configuration changes. As part of this, spire-agent pods no
  longer carry the `helm.sh/chart` and `app.kubernetes.io/version` labels
  (the spire-agent DaemonSet object still does).

## hush-am 0.18.1 - 2026-06-12

### Changed

- bump `appVersion` from `v0.13.0` to `v0.14.0`. No chart-template changes.

## hush-am 0.18.0 - 2026-06-09

### Added

- add a `diagnostics` Deployment that runs `diag` in daemon mode, performing
  periodic health checks from inside the cluster. Controlled by
  `diagnostics.enabled` (default `true`).
- add a healthcheck webhook entry to the MutatingWebhookConfiguration,
  gated on `diagnostics.enabled`.

### Changed

- add `namespaces:get` permission to api-controller's ClusterRole to allow it
  query `kube-system` namespace UID as cluster identifier

## hush-am 0.17.0 - 2026-05-25

### Added

- add support for a custom KMS key id in AWS Secrets Manager and AWS SSM
  secret stores via `secretStore.aws.kmsKeyId`.
- add `livenessProbe` and `readinessProbe` to the API Controller Deployment,
  configurable under `apiController.livenessProbe` and
  `apiController.readinessProbe`.

### Changed

- document in the README how to install CRDs from the `oci://` registry
  (`helm pull --untar` + `kubectl apply -f hush-am/crds/`) instead of from a
  local checkout.

## hush-am 0.16.1 - 2026-05-19

### Changed

- bump `appVersion` from `v0.11.0` to `v0.11.1`. No chart-template changes.

## hush-am 0.16.0 - 2026-05-15

### Added

- add `remoteName` + `type` option on `accessCredentialRef` and
  `accessPrivilegeRefs` in the `AccessPolicy` CRD. The API Controller
  resolves the pair to an id via Hush UAM, alongside the existing `name`
  (in-cluster CR) and `id` (externally-managed) options.

## hush-am 0.15.1 - 2026-05-10

### Changed

- bump `appVersion` from `v0.10.0` to `v0.10.1`. No chart-template changes.

## hush-am 0.15.0 - 2026-05-10

### Added

- deploy an API Controller (Deployment, Role, ServiceAccount) and the
  supporting "electric" infrastructure used to sync CRD status from the
  cluster to Hush UAM.
- grant the API Controller cluster-wide `get` on
  `customresourcedefinitions` so it can observe schema changes.
- add `modifiedAt` and other status-related fields to the status of all
  CRDs (`AccessPolicy`, `AccessCredential`, `AccessPrivilege`).
- document the CRD upgrade procedure in the chart README.

### Changed

- drop the `Enabled` printer column from the `AccessPolicy` CRD and remove
  the default for `spec.enabled`.
