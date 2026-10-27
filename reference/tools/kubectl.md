# kubectl

Talk to the Kubernetes API: read, change and debug cluster objects.

**Mode:** changes state · live

## Reach for it when

- See what runs where, and why it is not healthy.
- Debug networking from inside the cluster.

## Examples

```bash
kubectl get pods -o wide                                    # adds node and Pod IP: the two columns you always want
kubectl describe pod <p>                                    # events at the bottom hold the real reason
kubectl get endpointslices -l kubernetes.io/service-name=<svc>  # which Pods a Service really points at
kubectl exec <pod> -- cat /etc/resolv.conf                  # the Pod's resolver configuration
kubectl debug <pod> -it --image=nicolaka/netshoot --target=<c>  # an ephemeral container sharing the target's namespaces
kubectl port-forward svc/<svc> 8080:80                      # a tunnel from your laptop into the cluster
kubectl get events --sort-by=.lastTimestamp                 # events in time order
kubectl auth can-i --list --as system:serviceaccount:default:my-sa  # what a service account may do
```

## Flags that matter

| Flag | Means |
|---|---|
| `-n NS / -A` | namespace / all namespaces |
| `-o wide|yaml|json` | output form |
| `-w` | watch |
| `-l KEY=VAL` | label selector |
| `--context` | which cluster |
| `explain` | document any field: `kubectl explain pod.spec` |

## Watch out

- Check the context before you change anything: `kubectl config current-context`.
- A Service with no endpoints usually means the selector matches nothing or the Pods are not Ready.
- `kubectl exec` fails on minimal images that have no shell or tools. Use `kubectl debug` with an ephemeral container.
- `kubectl get events` is not time-ordered by default. Add `--sort-by=.lastTimestamp`.
- `-o yaml` includes controller-written fields. That is useful when debugging and noisy when copying.

## See also

[`crictl`](crictl.md) · [`jq`](jq.md) · [Kubernetes network debugging cheat sheet](../cheatsheets/kubernetes-debugging.md)
