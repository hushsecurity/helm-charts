<!-- markdownlint-configure-file { "MD024": { "siblings_only": true } } -->

# Changelog

All notable changes to this project will be documented in this file.

## Unreleased

### Added

- `agw.networkPolicy.enabled`, off by default: a NetworkPolicy that lets other
  pods and load balancers connect to the Hush AGW pods on port 3001 for clients,
  15021 for health checks and 15020 for metrics, and on no other port. It takes
  effect only where the cluster's network plugin enforces NetworkPolicies. For
  example:

  ```yaml
  agw:
    networkPolicy:
      enabled: true
  ```

### Changed

- port 18000 of the Hush AGW pod, from which `agw-agentgateway` reads its
  configuration, accepts connections from within the pod only. Until now other
  pods in the cluster could connect to it. The container port `xds` is gone, so
  a NetworkPolicy or other object that names it must drop it.

## hush-agw 0.19.0 - 2026-12-30

### Added

- `agw.vector.eventBufferSize`, `32Mi` by default: the size of the buffer that
  holds activity events until they are sent to Hush in batches, about 25 seconds
  of 500 tool calls per second. Until now it held 250 events, and a busy gateway
  could lose activity events. A gateway under a heavier load can hold more, with
  the memory limit raised along with it:

  ```yaml
  agw:
    vector:
      eventBufferSize: 64Mi
      resources:
        limits:
          memory: 512Mi
  ```

### Changed

- the default memory limit of the `agw-vector` container is `256Mi` instead of
  `128Mi`, to fit the larger buffer. An install that sets
  `agw.vector.resources.limits.memory` below `256Mi`, or upgrades with
  `--reuse-values`, keeps its lower limit and should raise it to `256Mi`.
- bump the app version to v0.27.0. The release asks nothing of the chart beyond
  the `agw-vector` memory limit above.

  - only the users and agents an app is assigned to can list and open its
    prompts and resources.
  - the activity log shows the prompts, resources and skills that agents open.
  - a tool call in the first minute after the user's token expired no longer
    fails.
  - calls to AWS's MCP server recover when AWS drops the user's session.
  - ChatGPT users can connect an app from the link the gateway gives them, see
    a readable notice when a call is blocked, and get fewer "Suspicious
    Instruction" warnings.
  - the consent prompt names the requested tools first and keeps the reason in
    view in Claude Code.
  - a Postgres credential with `ssl_mode: verify-ca` connects only to a server
    whose certificate covers the credential's host. Check the certificate
    before you upgrade: until now one issued for another host worked.

  The rest of the release is internal improvements.

## hush-agw 0.18.0 - 2026-12-27

### Added

- `agw.workloadIdentity.azure.scanner`, off by default: with it and
  `agw.workloadIdentity.azure.clientId` set, a Microsoft Purview scan engine
  whose credential is `entra_identity` calls Purview as that identity. For it,
  the identity needs the Microsoft Graph application permission
  `Content.Process.All` and must be a location of the Purview DLP policy the
  scans apply. For example:

  ```yaml
  agw:
    workloadIdentity:
      azure:
        clientId: <client-id>
        scanner: true
  ```

### Changed

- bump the app version to v0.26.0. The release asks nothing of the chart
  beyond the `agw.workloadIdentity.azure.scanner` value above, which only a
  Microsoft Purview engine with an `entra_identity` credential needs.

  - the activity log says why a tool call failed, such as an app that is down,
    a token the app rejected, or an app the user never connected.
  - the activity log names more AI agents, by the name they registered with.
  - AI clients get their lists of prompts and resources without waiting for
    every app to answer.
  - tool results can be scanned with Google DLP by a service account key, or
    by the gateway's own Google identity.
  - Lua scans get the app, tool and group of the call, and the caller's email
    and name.
  - the gateway issues Unit dynamic credentials.
  - MongoDB and Atlas dynamic credentials for different databases no longer
    share a role.
  - the images take security fixes in their base packages (glibc, PCRE2).

  The rest of the release is internal improvements.

## hush-agw 0.17.0 - 2026-12-14

### Added

- the gateway pod runs an `agw-scanner` container, which scans tool results
  for the apps that configure scans. It uses the `agw-scanner` image from the
  chart's registry, and its resources are the new `agw.scanner.resources`
  value; an upgrade with `--reuse-values` runs it without requests or limits
  until it is set. A starting gateway pod takes traffic only once it has
  received its apps' scans from Hush.

### Changed

- bump the app version to v0.25.0. The release asks nothing of the chart
  beyond the `agw-scanner` image above.

  - tool results can be scanned with Microsoft Purview, by the caller's
    Entra object ID.
  - Lua scans get the caller as their IdP knows them.
  - the `agw-genai-toolbox` container no longer calls api.github.com when it
    starts.

## hush-agw 0.16.0 - 2026-12-13

### Added

- the new `agw.agentgateway.podMonitor` creates a Prometheus Operator
  PodMonitor that scrapes the gateway's metrics from every gateway pod. It is
  off by default; turn it on where the Prometheus Operator runs, with the
  label your Prometheus selects its monitors by, for example:

  ```yaml
  agw:
    agentgateway:
      podMonitor:
        enabled: true
        labels:
          release: prometheus
        interval: 30s
  ```

### Changed

- bump the app version to v0.24.0. The release asks nothing of the chart.

  - the gateway serves Prometheus metrics of its requests and tool calls:
    how many it handles, how they end and how long they take. The Agentic
    Gateway Metrics page of the Hush documentation lists them and shows how
    to scrape them.
  - the activity log shows how long each tool call took.
  - AI clients that use MCP server discovery connect without waiting for the
    apps the gateway has already discovered.
  - a gateway with many apps takes much less CPU and memory when AI clients
    open many short sessions. It refreshes a user's tool lists at most once a
    minute, so a change to an app's tools may take up to a minute longer to
    reach the user.
  - on a gateway with more than one replica, an AI client that supports
    consent in the chat gets the prompt there whichever replica it reaches.
  - a consent prompt in the chat for several tools lists them one per line,
    and says how much longer each tool the user already approved stays
    approved.
  - a user is no longer asked twice to approve the same tool when the AI
    client refreshes its sign-in while the consent prompt is open.
  - the `agw-controller` image moves to Go 1.27.5, for its CVE fixes.

  The rest of the release is internal improvements.

## hush-agw 0.15.0 - 2026-12-08

### Changed

- the `agw-vector` container keeps the Hush token on a memory-backed volume
  of its own, so that the token never reaches the node's disk, and the
  container writes nothing to its root filesystem and runs where a policy
  requires a read-only root filesystem.

- bump the app version to v0.23.0. It needs the `agw-vector` token volume
  above, and asks nothing else of the chart.

  - on an Okta gateway, an admin can let users reach apps that support Cross
    App Access with their Okta sign-in, without connecting to each app.
  - after an org switches its sign-in app, users connect to their apps right
    away instead of failing for up to an hour.
  - agents that support the MCP Skills extension get the org's skills through
    it, once Hush enables it for the organization.
  - the gateway issues Cloudflare API token dynamic credentials.
  - tool calls are faster and take less CPU on a gateway with many apps.
  - the `agw-vector` container runs as a non-root user, and the images take
    security fixes in their base packages (OpenSSL).

  The rest of the release is internal improvements.

## hush-agw 0.14.0 - 2026-12-03

### Changed

- the `agw-agentgateway` container no longer samples its memory allocations
  for a heap profile, which saves CPU on every request. Hush support may ask
  you to turn the profile back on to investigate the gateway's memory use:

  ```yaml
  agw:
    agentgateway:
      heapProfiling: true
  ```

- bump the app version to v0.22.0. The release asks nothing of the chart.

  - an MCP server that checks the protocol version header before anything
    else, as servers built on the Go SDK do, now accepts the gateway's
    connection instead of refusing it.
  - an agent asking a user for consent can say why, and the user sees the
    reason in the consent prompt.
  - tool search and tool calls are faster and take less CPU on a gateway
    with many apps.
  - the gateway issues Redis Cloud, Statsig and Cloudflare R2 dynamic
    credentials, and reads a MySQL credential's `ssl_mode` as MySQL's
    `--ssl-mode` does.

  The rest of the release is internal improvements.

## hush-agw 0.13.2 - 2026-11-29

### Changed

- bump the app version to v0.21.1. The release asks nothing of the chart.

  - an agent that calls a tool by the name a consent request gave it, such
    as Slack's `slack_send_message` rather than `slack_slack_send_message`,
    now reaches the tool instead of getting "unknown tool".
  - the images take security fixes in their base packages (glibc, expat).

  The rest of the release is internal improvements.

## hush-agw 0.13.1 - 2026-11-25

### Changed

- bump the app version to v0.21.0. The release asks nothing of the chart.

  - agents name each app by the name an admin gave it in the Hush console,
    with its gateway name beside it, rather than by the gateway name alone,
    and `hush_list_apps` returns each app's display name and description.
  - a user no longer assigned to an app is no longer shown as connected to
    it.
  - a block notice names the blocked tool and app as users know them, and
    tells the user an admin can change the policy.
  - Copilot CLI users now see why a call was blocked.
  - a tool call no longer waits for every other app to list its tools.
  - Detect Tools on a custom MCP app with no scopes asks for the scopes the
    app's server advertises, and the Hush console shows them as the app's
    scopes once detection succeeds.

  The rest of the release is internal improvements.

## hush-agw 0.13.0 - 2026-11-19

### Added

- the new `agw.ingress` creates an Ingress that sends every path of
  `agw.hostname` to Hush AGW. `agw.ingress.controller` sets it up for an AWS
  Application Load Balancer (`aws-alb`), GKE Ingress (`gke-ingress`) or Azure
  Application Gateway for Containers (`azure-agc`): the health check, a
  timeout long enough for MCP streams, and the certificate, with the objects
  GKE and Azure Application Gateway for Containers take them from. The
  controller itself must already run in the cluster.

  On AWS, through the AWS Load Balancer Controller, which finds the ACM
  certificate for the hostname:

  ```yaml
  agw:
    ingress:
      enabled: true
      controller: aws-alb
  ```

  On GKE, where Google issues the certificate once the hostname's DNS record
  points at the Ingress:

  ```yaml
  agw:
    ingress:
      enabled: true
      controller: gke-ingress
  ```

  On AKS, through the ALB Controller and the ApplicationLoadBalancer it
  manages, with the certificate in a Secret:

  ```yaml
  agw:
    ingress:
      enabled: true
      controller: azure-agc
      tls:
        secretName: <secret-name>
      azureAgc:
        albName: <alb-name>
        albNamespace: <alb-namespace>
  ```

  Azure Application Gateway for Containers closes a connection idle for 5
  minutes, whatever the timeout, so an MCP session idle for longer has to
  reconnect.

  For any other controller, leave `agw.ingress.controller` empty and set
  `agw.ingress.className` and `agw.ingress.annotations`. What the controller
  must do for Hush AGW is listed under `agw.service`.

- `agw.service.loadBalancer: aws-nlb` makes the Hush AGW Service an AWS
  Network Load Balancer that terminates TLS on port 443. It closes a
  connection idle for 350 seconds, and cannot send all of a client's
  connections to the same Hush AGW pod; where either matters, use
  `agw.ingress` instead. For example:

  ```yaml
  agw:
    service:
      loadBalancer: aws-nlb
      awsNlb:
        certificateArn: <certificate-arn>
  ```

  Another load balancer that terminates TLS itself can be set up through
  `agw.service.type: LoadBalancer`, which listens on port 443, and
  `agw.service.annotations`.

- the new `agw.httpRoute` creates an HTTPRoute of the Gateway API that sends
  every path of `agw.hostname` to Hush AGW, in place of `agw.ingress`. It
  attaches to the Gateways named in `agw.httpRoute.parentRefs`, or to a
  Gateway of the chart's own through `agw.httpRoute.gateway`.
  `agw.httpRoute.controller` sets it up for the AWS Load Balancer Controller
  (`aws-alb`), GKE Gateway (`gke-gateway`) or Azure Application Gateway for
  Containers (`azure-agc`): the health check and a timeout long enough for MCP
  streams, and on the chart's own Gateway the certificate. On AWS the timeout
  belongs to the load balancer, so it is set on the chart's own Gateway only.
  The Gateway API implementation must already run in the cluster.

  On AWS, through the GatewayClass the cluster admin creates for the AWS Load
  Balancer Controller, which finds the ACM certificate for the hostname:

  ```yaml
  agw:
    httpRoute:
      enabled: true
      controller: aws-alb
      gateway:
        enabled: true
        className: <gateway-class>
  ```

  On GKE, with a Google-managed Compute Engine SSL certificate created for the
  hostname:

  ```yaml
  agw:
    httpRoute:
      enabled: true
      controller: gke-gateway
      gateway:
        enabled: true
      gkeGateway:
        preSharedCertificate: <certificate-name>
  ```

  On AKS, through the ALB Controller and the ApplicationLoadBalancer it
  manages, with the certificate in a Secret:

  ```yaml
  agw:
    httpRoute:
      enabled: true
      controller: azure-agc
      gateway:
        enabled: true
        tls:
          secretName: <secret-name>
      azureAgc:
        albName: <alb-name>
        albNamespace: <alb-namespace>
  ```

  As with `agw.ingress`, Azure Application Gateway for Containers closes a
  connection idle for 5 minutes.

  To attach to a shared Gateway instead, set `agw.httpRoute.parentRefs` and
  leave `agw.httpRoute.gateway.enabled` off.

- the new `agw.replicas` runs Hush AGW on several pods, which keeps it up when
  a pod or a node goes down. Several pods need `agw.persistence.enabled:
  false`, since they cannot share the volume claim; turn it off only as the
  deprecation of `agw.persistence` below says. The pods spread across
  zones and across the nodes of each zone, which
  `agw.topologySpreadConstraints` changes; on a cluster whose nodes carry no
  `topology.kubernetes.io/zone` label, set its `type` to `nodes`. A
  PodDisruptionBudget lets a node drain stop one pod at a time, which
  `agw.podDisruptionBudget.enabled: false` turns off. For example:

  ```yaml
  agw:
    replicas: 3
    persistence:
      enabled: false
  ```

  The `agw.ingress` and `agw.httpRoute` presets keep a client on the pod that
  served it before, which answers it faster, for clients that send back the
  cookie the load balancer sets. `stickiness.enabled: false` turns it off on
  AWS, where `crossZone: false` needs it off, and a null `sessionAffinity` on
  GKE and Azure.

- the new `agw.dataVolume` sets the volume each Hush AGW pod keeps its local
  copy of the state on when `agw.persistence.enabled` is false, created with
  the pod and deleted with it. By default it is an emptyDir of 1Gi on the
  node's disk. `type: ephemeral` gives each pod a volume of its own from a
  StorageClass instead, with the capacity and IOPS of the class, at the cost
  of a slower pod start. An emptyDir larger than 1Gi needs an ephemeral
  storage request at least as large in `agw.controller.resources`, and the
  ephemeral storage limits of the Hush AGW containers must add up to more
  than it, or the chart fails to render. Turn the claim off only as the
  deprecation of `agw.persistence` below says. For example:

  ```yaml
  agw:
    persistence:
      enabled: false
    dataVolume:
      type: ephemeral
      storageClassName: gp3
  ```

### Changed

- the port of the `agw-agentgateway` container is named `gateway-http` rather
  than `gateway`, so that it no longer shares the name of the Service port. A
  NetworkPolicy or other object that names the container port has to name
  `gateway-http`.
- with `agw.persistence.enabled: false`, an upgrade starts the new Hush AGW
  pod before it stops the old one, so Hush AGW stays up through it. With the
  volume claim it still stops the old pod first.
- the `agw-controller` container requests 1Gi of ephemeral storage instead of
  128Mi, so that its node has room for the data volume when
  `agw.persistence.enabled` is false.
- with `agw.persistence.enabled: false`, a stopping Hush AGW pod, during an
  upgrade or a node drain, keeps accepting connections for 30 seconds while
  the load balancer stops sending them, and finishes the requests in flight,
  MCP streams included, for up to two minutes.
  `agw.terminationGracePeriodSeconds` sets how long all of it takes, and its
  default rises from 30 to 150. An upgrade with `--reuse-values` keeps 30,
  under which a pod stops within seconds as before. To drain, set:

  ```yaml
  agw:
    persistence:
      enabled: false
    terminationGracePeriodSeconds: 150
  ```

  With the volume claim a pod stops within seconds as before, since its
  replacement starts only once it is gone. On Kubernetes before 1.30 the
  pod's other containers stop at once, so the requests that need them fail.
- bump the app version to v0.20.0. The release asks nothing of the chart.

  - users consent only to the scopes of the applications they are assigned.
    Applications of the same name with different scopes used to share the
    scopes of the first of them.
  - a user who lost scopes of an application is blocked until they connect
    it again, and one who gained scopes keeps working and is offered them.
  - an agent whose assignments give it other scopes of an application than
    its user's other agents connects a token of its own scopes, rather than
    blocking or reconnecting the token the others use.
  - an OAuth client that an older Hush AGW registered with an application's
    scopes is replaced on the application's next scope change, when its
    users connect again.
  - a Hush AGW pod that starts without the volume claim no longer makes Hush
    re-encrypt every application of the deployment, which could undo an
    edit to an application made at that moment.
  - the agw-controller image moves to Go 1.27.4 and the agw-genai-toolbox
    image to Go 1.26.11, and agw-controller and agw-vector move to newer
    minimal bases, for their CVE fixes.

  The rest of the release is internal improvements.

### Deprecated

- `agw.persistence`, to be removed in a future release: Hush AGW keeps its
  state in Hush and each pod rebuilds it when it starts, so it no longer
  needs the PersistentVolumeClaim. The claim stays on by default. Turn it off
  only after Hush AGW has started at least once with the claim on chart
  0.11.0 or later, which uploads the tokens and OAuth clients kept on it to
  Hush. Turning it off leaves the chart's claim behind, unless
  `agw.persistence.retainOnDelete` is false, and stops using a claim named in
  `agw.persistence.existingClaim`; remove either by hand. For a volume from a
  StorageClass, as `agw.persistence.storageClassName` gives, set
  `agw.dataVolume.type` to `ephemeral` and `agw.dataVolume.storageClassName`.

## hush-agw 0.12.1 - 2026-11-15

### Changed

- bump the app version to v0.19.0. The release asks nothing of the chart.

  - when a tool needs the user's approval in the browser, the agent gives the
    user the approval link and stops, and carries on once the user says they
    approved. Agents on newer models used to wait for the approval without
    showing the link, so the request expired unapproved.
  - a custom MCP app whose tool detection fails is shown in error in the Hush
    console, or in warning when it keeps the tools found before.
  - the activity log shows a call that a rate limit let through with a warning
    as a warning rather than a pass, a call it refused as blocked, and a call
    that failed at the app as failed rather than passed.

  The rest of the release is internal improvements.

## hush-agw 0.12.0 - 2026-11-12

### Added

- the new `agw.secretStore.k8s.additionalNamespaces` lets the gateway manage
  Secrets in namespaces other than its own, for the Kubernetes secret stores
  created through the Hush platform in those namespaces, as hush-am's
  `secretStore.k8s.additionalNamespaces` does. Each namespace must already
  exist, and access is granted in each listed namespace only, never
  cluster-wide. A gateway that shares its Hush deployment with hush-am must be
  installed in hush-am's namespace and needs the same list as hush-am. For
  example:

  ```yaml
  agw:
    secretStore:
      k8s:
        additionalNamespaces:
          - team-a
          - team-b
  ```

### Changed

- whatever the `agw.secretStore` kind, the chart lets the gateway manage
  Secrets in its own namespace, where a Kubernetes secret store created
  through the Hush platform without a namespace keeps them. Until now only a
  `kubesecrets` store got that access, in the store's own namespace. Whoever
  installs the chart has to hold that permission to grant it.
- bump the app version to v0.18.0. The Secret access above is what the
  release asks of the chart.

  - a database application can connect through credentials Hush issues to
    the gateway on demand, in place of a stored password, and keeps working
    as they rotate.
  - an admin can mark an app as shared and connect it once from the Hush
    console for all its users and for agents acting on their own. This
    serves apps, such as QuickBooks, that only their own admins can
    authorize. Users of a shared app are told to ask an admin instead of
    being sent to sign in, and cannot disconnect it.
  - an app defined by an OpenAPI 3.1 spec gets its tools, where it used to
    get none.
  - connect links stay valid for an hour instead of ten minutes, and a tool
    detection or shared connection link can be used only once.
  - the in-chat approval prompt names the tools in one sentence, which reads
    right in clients that collapse line breaks, such as claude.ai.
  - the gateway moves to agentgateway v1.7.0: an agent's session with an
    app's server is closed when the agent ends its own, and idle sessions
    time out.

  The rest of the release is internal improvements.

## hush-agw 0.11.0 - 2026-11-05

### Changed

- bump the app version to v0.17.0. The release asks nothing of the chart.

  - agents can use the skills their organization assigns them: the gateway
    lists the caller's skills, and `hush_get_skill` loads a skill's
    `SKILL.md` or any file it references. A caller sees only the skills its
    token grants.
  - users can approve a tool call right in the agent's chat, when the
    organization offers that way and the client speaks the 2026-07-28 MCP
    protocol and can show a form. The prompt names the app and its tools the
    way users know them. Agents acting on behalf of a user keep the other
    ways.
  - agents ask the user which way to approve instead of picking one, and
    offer the other ways when an in-chat prompt is dismissed, goes
    unanswered or its answer cannot be recorded.
  - the OAuth clients the gateway registers with apps' servers are kept in
    Hush, their secrets sealed under the deployment's access manager keys,
    instead of in plaintext on the gateway's disk. On the first start after
    the upgrade, the gateway uploads the clients it registered, so users do
    not have to connect their apps again.
  - an app whose server the gateway has not probed yet reads as unavailable
    instead of as needing no sign-in, which sent its calls without the
    user's token.
  - an agent is told the current reason an app is unavailable, not the first
    one seen.
  - a token refresh waits up to 30s instead of 10s, so users of an app that
    rotates refresh tokens, such as Notion or Coralogix, no longer lose their
    connection when its token endpoint is slow.
  - users can sign in to a custom app behind the Microsoft Entra ID v2
    endpoint, which refused the sign-in before.
  - an agent refers to a database app by its engine and tool instead of by
    its connection name, so a user without access no longer learns what the
    connection is called.
  - audit events carry a service agent's name and whether the agent acts for
    a user or as a service, so activity and the SIEM stream show which
    service agent acted.
  - `kubectl cp` works again on the agw-controller and agw-vector images.

  The rest of the release is internal improvements.

## hush-agw 0.10.0 - 2026-11-02

### Changed

- bump the app version to v0.16.0. The release asks nothing of the chart.

  - Apache Pinot is supported as a database application, queried directly
    through its broker, with no, basic or bearer authentication, optional
    TLS verified against an admin-supplied CA (or unverified without one),
    and an opt-in multi-stage engine.
  - an application can authenticate to its server with the OAuth client
    credentials grant, such as Hush's own API or CrowdStrike Falcon; the
    gateway fetches and renews the token itself, and no user connects the
    app.
  - users' upstream tokens are kept in Hush, sealed under the deployment's
    access manager keys, instead of in plaintext on each replica's disk, so a
    user connected through one replica is connected on all of them. On the
    first start after the upgrade, a gateway uploads the tokens it already
    holds, so users do not have to connect their apps again. Tokens still
    under an older key are re-encrypted daily, so an idle connection no
    longer breaks after a key rotation.
  - an agent waiting for a user's consent decision can wait up to 45s per
    check, and picks the task back up once the user approves.
  - agents no longer ask the user how to approve before every gated call:
    the user is reached the way they approved last time, and is asked only
    when they have never chosen, with plain names such as "Approve from a
    Slack message".
  - the gateway's instructions list the caller's apps and whether each is
    connected, so agents need fewer calls to find them.
  - `hush_search_tools` returns its hits under a `tools` key instead of as a
    bare list, which Gemini CLI reported as an error.
  - an agent is told why an upstream refused its tool call.
  - an app URL's query string is kept on the requests the gateway sends to
    the app's server.
  - an app whose server requires the client to name itself, such as PostHog,
    lists its tools instead of showing none.
  - a connection to the Hush API that dies silently, for example after an
    egress IP change, is detected and replaced instead of timing out every
    later request.
  - the agw-controller and agw-vector images are built on new minimal base
    images, to reduce their exposure to security vulnerabilities, with
    vector moving from 0.49 to 0.60. Both images need an x86-64-v2 CPU on
    amd64, and agw-controller an arm64 CPU with the CRC and crypto
    extensions; `kubectl cp` no longer works on either.

  The rest of the release is internal improvements.

## hush-agw 0.9.0 - 2026-10-28

### Added

- the new `agw.secretStore` values choose where the gateway keeps its private
  keys, with the same settings as hush-am's `secretStore`: `kubesecrets` (the
  default), `awssm`, `awsssm`, `gcpsm`, `hc_vault` or `az_key_vault`. With
  the default, the gateway keeps them as Secrets in its own namespace, and the
  chart lets it manage Secrets there. A gateway that shares its Hush
  deployment with hush-am must use the same secret store as hush-am. An Azure
  Key Vault must not have purge protection enabled, and the gateway's identity
  needs get, set, delete and purge on its secrets. For example:

  ```yaml
  agw:
    secretStore:
      kind: awssm
      prefix: hush
      aws:
        region: eu-central-1
  ```

  Upgrading an existing release with `--reuse-values` fails, because that flag
  drops the new chart's defaults; upgrade with explicit values or
  `--reset-then-reuse-values` (Helm 3.14+) instead.

- the new `agw.workloadIdentity` values give the gateway the cloud identity an
  `awssm`, `awsssm`, `gcpsm` or `az_key_vault` secret store is reached with,
  as hush-am's `accessManager.workloadIdentity` does: `aws.irsa` on EKS,
  `aws.oidc.role` to assume an AWS role with the gateway's service account
  token outside EKS, `gcp.sa` on GKE, or `azure.clientId` on AKS. Only the
  gateway's controller containers get the AWS role or the Azure identity.
  Annotations set by hand in `agw.serviceAccount.annotations` and
  `agw.annotations` win over the ones these set. For example:

  ```yaml
  agw:
    workloadIdentity:
      aws:
        irsa: arn:aws:iam::123456789012:role/hush-agw
  ```

### Changed

- bump the app version to v0.11.0. The gateway now generates the
  deployment's private keys, as hush-am does, and keeps them in the secret
  store `agw.secretStore` chooses, and refuses to start without one; this
  release of the chart always configures one. A gateway whose secret store
  differs from that of the hush-am in the same Hush deployment fails to
  start. With `kubesecrets` the namespace is part of the store: a gateway
  installed in another namespace than hush-am sets
  `agw.secretStore.k8s.namespace` to hush-am's.

  - a mongodb application gains a tool that lists the database's
    collections. A mongodb read, update or delete tool given a collection
    that does not exist now fails instead of returning an empty result.
  - a mongodb user created in another database than the one the tools run
    against, such as `admin`, now authenticates. A database name containing
    `%` or `+` now works.
  - an application whose server does not answer is reported as unavailable,
    instead of every tool call waiting out a connect timeout.
  - the gateway images carry the latest CA trust store.

  The rest of the release is internal improvements.

- the Kubernetes API token is mounted only into the gateway containers that
  call the API, no longer into the client-facing gateway container or the
  toolbox.
- a pre-created Secret (`hushDeployment.secretKeyRef`) now takes precedence
  over the inline `hushDeployment.token`/`password`, as the comments on
  those two values said; the overridden inline value is no longer stored in
  the chart's Secret.
- under `hushDeployment.authMode: oidc` an inline `hushDeployment.password`
  is no longer stored in the chart's Secret.
- an empty `hushDeployment.sensorDeploymentSecretName` now requires the
  chart's own credentials instead of referencing a Secret with no name.
- the `hushDeployment.sensorDeploymentSecretName` fallback applies only to a
  chart named hush-agw. Pulled into an umbrella chart under an alias, the
  chart must be given its own credentials; the render fails with
  "'hushDeployment.token' is undefined" otherwise.

### Fixed

- a numeric `hushDeployment.token` or `hushDeployment.password` given with
  `--set` failed the render ("wrong type for value; expected string; got
  int64"); it is now stored as given. A bare number in a values file is
  refused with a message to quote it.

## hush-agw 0.8.0 - 2026-10-18

### Changed

- bump the app version to v0.10.0. The release asks nothing of the chart.

  - a mongodb application can connect over TLS, verifying the server against
    a CA bundle the admin supplies or, without one, skipping certificate
    checks. This is what AWS DocumentDB needs. Direct mongodb connections no
    longer use retryable writes, which DocumentDB rejects.
  - a mongodb password containing a space now authenticates.
  - admins can rate limit tool calls per user or agent, on one tool, a tool
    class or a whole app, either blocking calls past the limit or flagging
    them in the activity log.
  - an MCP server whose provider has switched it off is reported as
    unavailable, with the server's reason, instead of answering every call
    with a bare refusal.
  - a call to an MCP server that answers with plain JSON is now cut off after
    55s; before, it had no limit. A streaming response is not cut off once it
    has started.
  - a single SSE event larger than 16 MiB is refused instead of being buffered
    whole, which could run the gateway out of memory.

  The rest of the release is internal improvements.

- raise the default `agw.genaiToolbox.configSizeLimit` from `2Mi` to `16Mi`.
  Gateways that support TLS for mongodb applications also keep each
  application's CA bundle on this volume, up to 200 KiB apiece. The volume is
  in memory, so the higher limit uses memory only for what is written.

## hush-agw 0.7.1 - 2026-10-09

### Changed

- bump the app version to v0.9.1. The release asks nothing of the chart.

  - a service agent can call the gateway with its own platform token, such as
    a Foundry agent's Entra token.
  - a tool call on an app whose connection has expired or was revoked asks the
    agent to reconnect instead of asking the user for consent.
  - an expired or answered consent request is no longer reported as pending.
  - `hush_search_tools` takes an optional `app` argument.

## hush-agw 0.7.0 - 2026-10-08

### Added

- run a genai-toolbox sidecar in the gateway pod, so the gateway can serve
  database-backed tools. Its resources and config-volume size are the new
  `agw.genaiToolbox.resources` and `agw.genaiToolbox.configSizeLimit` values.

  Upgrading an existing release with `--reuse-values` fails, because that flag
  drops the new chart's defaults; upgrade with explicit values or
  `--reset-then-reuse-values` (Helm 3.14+) instead.

## hush-agw 0.6.1 - 2026-10-05

### Changed

- bump the app version to v0.8.0. The release asks nothing of the chart.

  The Kiro CLI, the Kiro IDE and Amazon Quick Suite are now recognised as the
  agent types `kiro` and `amazon-quick` instead of appearing under the raw
  names they report, so they can be named in an application's allowed agent
  types and show as themselves in the activity log. Upgrading is required
  before those agent types can be used.

  Consent status messages no longer name an empty tool. A status poll used to
  read like a broken request to the agent relaying it to the user.

  `hush_list_apps` reports a `user_required` state, and `hush_connect`, the
  connect-start endpoint and token exchange refuse with that reason rather
  than handing a service agent a sign-in link whose tokens would land under
  the agent. A service agent can still use these apps when acting for a user.

  An upstream that answers with an empty tool list is no longer cached as
  authoritative. Before, if a user's first listing of an app came back empty
  because they could not see its tools, that app stayed empty for them until
  the gateway restarted.

  The rest of the release is internal improvements.

## hush-agw 0.6.0 - 2026-09-22

### Changed

- bump the app version to v0.7.0. The release asks nothing of the chart.

  `hush_connect` and `hush_disconnect`, each taking the app as an argument,
  replace the per-application `hush_<app>_connect` and `hush_<app>_disconnect`
  tools. The rest of the release is internal improvements.

## hush-agw 0.5.0 - 2026-09-18

### Changed

- drop the `HUSH_HIDE_UPSTREAM_TOOLS` variable from the gateway's Deployment.

  It has had no effect since app version v0.3.0, where hiding the upstream tools
  stopped being optional. The gateway behaves the same without it.

- bump the app version to v0.6.0.

  The gateway serves the 2026-07-28 MCP protocol as well as the older one, so
  an agent that has moved to it works. Consent cannot be asked in-band there,
  so such a client is sent to the browser to approve a call.

  A tool an application does not catalogue now takes the default of the class
  the server's own description puts it in, where it used to take the
  application's separate default for uncatalogued tools. Under the shipped
  defaults a tool marked read-only now runs without asking, one marked
  destructive is now refused where it used to ask the user, and one that says
  nothing still asks. An application whose uncatalogued default an administrator
  had changed loses that setting: the read, write and destructive defaults now
  govern catalogued and uncatalogued tools alike.

  A custom application whose server speaks only the 2026-07-28 protocol
  registers with its real tool set instead of failing detection.

  The hush_* tools answer on a deployment with no application registered, where
  every call to them used to fail as if the tool did not exist.

  An application that refuses a tool call no longer ends the agent's session,
  and the refusal names its cause: a missing permission, a login the
  application declined, or a tool it does not have.

  An application whose stored login stops being accepted is reported
  disconnected, so the user is asked to reconnect instead of every call to it
  failing.

  Codex connects applications again and shows why a policy blocked a call,
  where it used to fail with an unexpected-response error and show the user
  nothing.

## hush-agw 0.4.0 - 2026-09-09

### Changed

- raise the default of `agw.dynamicOAuthRegistrationTTL` from 600 to 3600.

  Ten minutes proved too short to finish a connect, so the Hush authorization
  server now holds an unconsented registration for an hour and gives the user
  that long to log in. This value has to match the server, and an installation
  that overrides it in its own values file raises it too.

- bump the app version to v0.5.0.

  A tool an application does not catalogue is now gated by that application's
  default for uncatalogued tools, so it can be blocked or ask for consent.
  Until now such a tool was let through, leaving an uncatalogued destructive
  tool less protected than a catalogued read-only one.

  An agent that connects an application receives a short link it can render as
  a clickable one, instead of the provider's raw authorize URL. A connection
  still waiting for consent is reported as a normal answer rather than as an
  error.

  Agent type policies and the audit trail now cover clients speaking the
  2026-07-28 MCP protocol as well, and a client of either protocol generation
  reaches an application of either.

  An application connected before 2026-08-29 and not used since shows as
  disconnected after the upgrade. Connecting it once restores it; an
  application used since then is unaffected.

## hush-agw 0.3.0 - 2026-08-31

### Added

- report which cluster the gateway runs in.

  The chart now creates a ClusterRole and a ClusterRoleBinding granting the
  gateway `get` on the `kube-system` namespace and nothing else, so its reports
  say which cluster they came from. Installing or upgrading the chart now needs
  permission to create cluster-scoped RBAC.

### Changed

- add an `app.kubernetes.io/component` label to the gateway's Deployment,
  Service, ServiceAccount and PersistentVolumeClaim, naming the role each plays,
  and to the Deployment and Service selectors, so the objects can be selected by
  role rather than by name.

  Upgrading a release installed with an earlier version fails with
  `spec.selector: Invalid value: ...: field is immutable`, because a Deployment's
  selector cannot change once the Deployment exists. Delete the Deployment and
  run the upgrade again, or uninstall and install again under the same release
  name and namespace. The volume claim survives either way, so no state is lost.

- bump the app version to v0.4.1.

  The gateway reports the cluster and the helm context the chart passes it. On
  v0.4.0 it collected them and reported neither.

## hush-agw 0.2.0 - 2026-08-31

### Changed

- pass Hush standard environment variables to vector.

- bump the app version to v0.4.0.

  Consent methods work again against the current Hush backend; on v0.3.0 the
  user is offered nonsense choices. Tool definitions are cached per user, so one
  user's identity can no longer reach another's. A token that expires within the
  minute the gateway still honours is no longer refused, removing a common
  spurious 401.

## hush-agw 0.1.1 - 2026-08-13

### Changed

- bump the app version to v0.3.0. The chart remains otherwise unchanged.

## hush-agw 0.1.0 - 2026-08-13

### Added

- initial release of the Hush Security Agent Gateway chart
