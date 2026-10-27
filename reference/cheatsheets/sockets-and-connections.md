# Sockets and connections

Who is listening, who is connected, and in what state.

## What is listening

```bash
ss -tuln                      # TCP and UDP listeners, numeric
lsof -nP -i TCP -sTCP:LISTEN  # listeners and their processes
lsof -i :443                  # who holds this port
```

## What is connected

```bash
ss -tanp                                                    # all TCP with the owning process
ss -s                                                       # counts by state
ss -tan state established '( dport = :443 or sport = :443 )'  # established connections on port 443
ss -tan 'dst 10.0.0.0/8'                                    # connections to a network
```

## Why is it slow

```bash
ss -ti  # RTT, cwnd and retransmits per socket
ss -tm  # buffer usage
ss -E   # watch connections as they close
```

## Which container owns it

```bash
ss --cgroup -tanp         # the cgroup of each socket
nsenter -t 1 -n ss -tanp  # the host's sockets, from inside a privileged container
```

## Test a port

```bash
nc -z -v -w 2 <host> 443  # can I connect?
nc -l -p 9000             # listen so something can connect to me
```
