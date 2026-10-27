# kind

Run a local multi-node Kubernetes cluster where each node is a Docker container.

**Mode:** changes state

## Reach for it when

- You want a throwaway real cluster on your laptop, with nodes you can get inside.

## Examples

```bash
kind create cluster --config cfg.yaml  # multi-node, with port mappings
kind get nodes                         # the node containers
docker exec -it <node> bash            # get a shell on a node
kind load docker-image <img>           # put a local image on the nodes, no registry
```

## Flags that matter

| Flag | Means |
|---|---|
| `create cluster --name N` | new cluster |
| `--config FILE` | node roles and mappings |
| `get nodes / clusters` | list |
| `delete cluster --name N` | tear it down |

## Watch out

- The default cluster is named `kind`. Pass `--name` and `--context kind-<name>` when you have more than one.
- Nodes are containers: `docker exec <node> …` is how you reach a "node".

## See also

[`docker`](docker.md) · [`kubectl`](kubectl.md)
