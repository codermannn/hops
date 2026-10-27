# crictl

Talk to the container runtime on a node, with no API server involved.

**Mode:** changes state

## Reach for it when

- `kubectl` is useless (API server down) and you need to see containers.
- Finding a Pod's sandbox, logs or network namespace on a node.

## Examples

```bash
crictl ps -a          # all containers, including exited ones
crictl pods           # Pod sandboxes
crictl logs <id>      # logs straight from the runtime
crictl inspectp <id>  # sandbox config, including the network namespace path
```

## Flags that matter

| Flag | Means |
|---|---|
| `ps -a` | containers |
| `pods` | sandboxes |
| `logs` | container logs |
| `inspect / inspectp` | container / sandbox details |
| `images` | images on the node |

## Watch out

- Run it on the node, as root. It talks to the runtime socket, set in `/etc/crictl.yaml`.
- IDs are long. Any unique prefix works.
- It shows Kubernetes-managed containers, not Docker-managed ones. Use `docker ps` for those.

## In containers and Kubernetes

On a kind node: `docker exec -it <node> crictl ps -a`.

## See also

[`nsenter`](nsenter.md) · [`kubectl`](kubectl.md) · [Kubernetes network debugging cheat sheet](../cheatsheets/kubernetes-debugging.md)
