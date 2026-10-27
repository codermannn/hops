# jq

Query and reshape JSON on the command line.

**Mode:** read-only

## Reach for it when

- A tool prints JSON and you want one field.
- Turning `kubectl -o json` or `ip -j` into columns.

## Examples

```bash
ip -j addr | jq '.[].addr_info[].local'                   # every address, as data
kubectl get pods -o json | jq -r '.items[].status.podIP'  # one field across a list
docker inspect <c> | jq '.[0].NetworkSettings'            # drill into an object
jq -r '.[] | [.a,.b] | @tsv'                              # back to columns for a shell loop
```

## Flags that matter

| Flag | Means |
|---|---|
| `-r` | raw strings (no quotes) |
| `-c` | compact, one object per line |
| `.a.b[]` | path and iterate |
| `-e` | exit non-zero on null or false |

## Watch out

- Quote the filter with single quotes so the shell leaves it alone.
- `jq -r` for values you will use in a shell; without it strings arrive wrapped in quotes.
- For one-off Kubernetes lookups, `kubectl get -o jsonpath` needs no extra tool.

## See also

[`kubectl`](kubectl.md) · [`ip`](ip.md)
