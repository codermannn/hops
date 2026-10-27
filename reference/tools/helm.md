# helm

Render, install and roll back Kubernetes packages (charts).

**Mode:** changes state

## Reach for it when

- See what a chart will install before you install it.
- A release is stuck, failed or needs rolling back.

## Examples

```bash
helm template <rel> <chart> -f values.yaml   # render the manifests locally, no cluster needed
helm template <rel> <chart> --include-crds   # include the CRDs too (omitted by default)
helm install <rel> <chart> --dry-run=server  # render with the cluster visible to `lookup`
helm get manifest <rel>                      # what is actually installed
helm history <rel>                           # revisions you can roll back to
helm rollback <rel> <rev>                    # return to a stored revision
helm status <rel> -o json                    # the release's own status word
```

## Flags that matter

| Flag | Means |
|---|---|
| `template` | render locally |
| `install / upgrade` | apply a chart |
| `get manifest / values` | what is deployed |
| `rollback` | return to a revision |
| `-f / --set` | supply values |

## Watch out

- `helm template` does not talk to the cluster and omits CRDs unless you add `--include-crds`.
- A release in `pending-upgrade` is a lock: a stuck or interrupted operation. `helm rollback` clears it.
- Helm does not upgrade or delete CRDs in `crds/` after the first install.

## In containers and Kubernetes

Release state is stored as Secrets labelled `owner=helm` in the release namespace.

## See also

[`kubectl`](kubectl.md) · [Kubernetes network debugging cheat sheet](../cheatsheets/kubernetes-debugging.md)
