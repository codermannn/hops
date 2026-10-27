# etcdctl

Read and back up etcd, the key-value store behind every Kubernetes object.

**Mode:** changes state · live

## Reach for it when

- The API server is unhealthy and you need to know if etcd is.
- Taking or checking a backup.

## Examples

```bash
etcdctl endpoint health --cluster                # quorum health
etcdctl member list -w table                     # who is in the cluster
etcdctl get /registry/pods --prefix --keys-only  # raw keys: the object graph as storage
etcdctl snapshot save snap.db                    # a backup
etcdctl watch /registry/services --prefix        # stream changes
```

## Flags that matter

| Flag | Means |
|---|---|
| `--endpoints` | where to connect |
| `--cacert / --cert / --key` | TLS client credentials |
| `-w table|json` | output form |
| `--prefix` | match a key prefix |

## Watch out

- On a kubeadm cluster etcd requires client certificates, usually under `/etc/kubernetes/pki/etcd/`. Without them every command is refused.
- Values may contain Secrets in plain form unless encryption at rest is on. Treat the output as sensitive.
- Restoring needs `etcdutl snapshot restore` and a plan, not just a command.

## See also

[`kubectl`](kubectl.md)
