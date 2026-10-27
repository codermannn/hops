# Containers and namespaces

Getting inside a container's network without installing anything in it.

## Find the container

```bash
docker inspect -f '{{.State.Pid}}' <c>  # its PID
crictl pods                             # Pod sandboxes on a node
crictl inspectp <id>                    # sandbox config and namespace path
crictl ps -a                            # containers on a node
```

## Enter it

```bash
nsenter -t <pid> -n ip addr             # its network namespace
nsenter -t <pid> -n -- tcpdump -i eth0  # capture there
nsenter -t <pid> -a bash                # all its namespaces
nsenter -t 1 -n ss -tanp                # the host's namespace
ip -n blue addr                         # a named namespace
```

## Docker's view

```bash
docker network inspect bridge  # the bridge and its containers
docker exec -it <c> sh         # a shell inside
docker events                  # lifecycle events
```

## kind

```bash
kind get nodes                # node containers
docker exec -it <node> bash   # shell on a node
kind load docker-image <img>  # load a local image
```
