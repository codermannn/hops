# Kubernetes network debugging

From "the Service does not answer" to the layer that broke.

## What exists and where

```bash
kubectl get pods -o wide                                    # Pod IPs and nodes
kubectl api-resources                                       # every resource type
kubectl explain pod.spec.containers --recursive             # any field, documented
kubectl get endpointslices -l kubernetes.io/service-name=<svc>  # what a Service points at
```

## Why is it unhealthy

```bash
kubectl describe pod <p>                     # events at the bottom
kubectl get events --sort-by=.lastTimestamp  # events in order
kubectl get pod <p> -o yaml                  # the whole object
kubectl diff -f manifest.yaml                # what apply would change
```

## Test from inside

```bash
kubectl run tmp --rm -it --image=nicolaka/netshoot -- bash  # a throwaway debug Pod
kubectl debug <pod> -it --image=nicolaka/netshoot --target=<c>  # an ephemeral container in a Pod
kubectl exec <pod> -- cat /etc/resolv.conf                  # the Pod's DNS config
kubectl port-forward svc/<svc> 8080:80                      # reach a Service from your laptop
```

## When the API server is down

```bash
crictl ps -a                            # containers on the node
crictl logs <id>                        # a container's logs
etcdctl endpoint health --cluster       # is etcd healthy
journalctl -u kubelet -n 50 --no-pager  # the kubelet's log
```

## Helm releases

```bash
helm get manifest <rel>    # what is installed
helm history <rel>         # revisions
helm rollback <rel> <rev>  # go back
```
