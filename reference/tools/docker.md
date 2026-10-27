# docker

Build and run containers; inspect their networks and processes.

**Mode:** changes state · live

## Reach for it when

- Find a container's PID, network or namespace.
- Running a throwaway container with the tools you need.

## Examples

```bash
docker inspect -f '{{.State.Pid}}' <c>                 # the container's PID: the handle for nsenter
docker network inspect bridge                          # subnet and attached containers, as JSON
docker exec -it <c> sh                                 # a shell inside a running container
docker run --rm -it --privileged --network host <img>  # share the host's network namespace
docker events                                          # stream container lifecycle events
```

## Flags that matter

| Flag | Means |
|---|---|
| `inspect -f` | extract one field with a Go template |
| `exec -it` | run inside a container |
| `--network host` | use the host's network |
| `--privileged` | all capabilities and devices |
| `--rm` | delete on exit |

## Watch out

- `--privileged` and `--network host` remove most isolation. Use them for debugging only.
- On Docker Desktop for Mac or Windows, the "host" is a Linux VM, not your laptop.
- `docker exec` is a convenience around `nsenter`: both end up inside the same namespaces.

## See also

[`nsenter`](nsenter.md) · [`kind`](kind.md)
