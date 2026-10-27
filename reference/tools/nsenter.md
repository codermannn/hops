# nsenter

Run a command inside another process's namespaces.

**Mode:** changes state

## Reach for it when

- A container has no tools and you want to use yours inside its network.
- Getting from a privileged container to the host's namespaces.

## Examples

```bash
nsenter -t <pid> -n ip addr             # run in that process's network namespace
nsenter -t <pid> -n -- tcpdump -i eth0  # capture inside a container that has no tcpdump
nsenter -t <pid> -a bash                # enter all its namespaces
nsenter -t 1 -n ss -tanp                # the host's network namespace
```

## Flags that matter

| Flag | Means |
|---|---|
| `-t PID` | target process |
| `-n` | network namespace |
| `-m / -p / -u` | mount / PID / UTS namespaces |
| `-a` | all namespaces |

## Watch out

- Needs root. Entering only `-n` keeps your own filesystem, so your tools are available.
- Get the PID from `docker inspect -f '{{.State.Pid}}' <c>` or `crictl inspect`.
- Named namespaces (`ip netns`) are bind mounts. Container namespaces are not named, so use their PID.

## In containers and Kubernetes

On a node: find the Pod's sandbox PID with `crictl`, then `nsenter -t <pid> -n …`.

## See also

[`docker`](docker.md) · [`crictl`](crictl.md) · [`tcpdump`](tcpdump.md) · [Containers and namespaces cheat sheet](../cheatsheets/containers-and-namespaces.md)
