# Release notes

After a chart release is published, post a note in Slack's #internal-release-notes
(`C08F1FHHL93`). Customer-facing teams follow that channel to learn what a release
offers their on-prem customers.

Use the same format as the other posts in that channel: `<!here>`, a headline naming the
chart and version, the app version if the release bumps it, then one bullet for each
change in the chart's CHANGELOG entry. Phrase each bullet as what an operator or user
sees, and keep the ticket number at the front, as the other posts do:

```
<!here> Released `hush-agw` `0.14.0` (app `v0.22.0`):

• HUSH-9783: agentgateway no longer samples memory for a heap profile, which saves CPU. Set `agw.agentgateway.heapProfiling: true` to turn it back on.
• HUSH-9636 (fix): An MCP server that checks the protocol version header first now accepts the gateway's connection.

https://github.com/hushsecurity/helm-charts/blob/main/charts/hush-agw/CHANGELOG.md
```
