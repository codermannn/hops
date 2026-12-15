# Pick up your kind lab in an Ubuntu VM

You have a lesson open halfway through the course. It says to inspect `netlab-worker`, but this laptop has no such machine. You can build the two nodes without starting the course over. Give Docker a disposable Ubuntu virtual machine (VM) of its own. Later, when a drill changes the Docker host's routes, it changes the guest's routing table.

| Where you are | What lives there | How to recognise it |
|---|---|---|
| Xubuntu laptop | Your browser, checkout and Multipass, the VM manager | `multipass list` lists the guest |
| Ubuntu guest | Docker Engine, kind and kubectl | `hostname` prints `hops-lab` |
| Inside the guest | Two Docker containers acting as Kubernetes nodes | `kind get nodes --name netlab` lists both |
| Inside a node | Pods managed by its kubelet and container runtime | `kubectl get pods -A -o wide` shows their placement |

**Predict first —** how many VMs will you see on the laptop once both nodes are Ready? Keep your answer until you can list the machines from each shell.

## Give the lab a machine

In the **Xubuntu laptop** terminal, check what is already available:

```bash
# [laptop]
command -v multipass
dpkg --print-architecture
free -h
df -h /
```

**Already installed Multipass?** Run `multipass list` and go straight to the launch command below. On a fresh installation, first check `command -v snap`. If it prints a path, install just Multipass with `sudo snap install multipass`. If snap is missing, install it with `sudo apt-get update && sudo apt-get install snapd` before installing Multipass.

Look at **available** memory and free disk. For this laptop, start with four virtual CPUs, 8 GiB of guest memory and a 40 GiB disk. Leave room for Xubuntu and your browser. If launch reports unavailable hardware acceleration, run `sudo kvm-ok` to diagnose it. The optional `cpu-checker` package provides that command. If firmware virtualization is disabled, enable Intel VT-x or AMD-V/SVM in firmware, reboot, and repeat the check. [Ubuntu virtualization guide](https://ubuntu.com/server/docs/how-to/virtualisation/libvirt/)

If `hops-lab` already exists, use `multipass start hops-lab` and skip creation. For a new guest, Multipass downloads Ubuntu 24.04 LTS and attaches it to a private network. The first boot needs an internet connection. [Multipass installation](https://documentation.ubuntu.com/multipass/latest/how-to-guides/install-multipass/)

```bash
# [laptop]
multipass launch 24.04 --name hops-lab --cpus 4 --memory 8G --disk 40G
multipass info hops-lab
```

The lab only needs a few small files — the setup script, the kind cluster definition, and optionally the course code for the netlab image. Mount the `vm-setup/` folder from your checkout instead of copying the whole repository. The mount survives guest reboots and reflects local edits immediately. Your laptop's kubeconfig stays on the laptop.

```bash
# [laptop]
multipass mount ./vm-setup hops-lab:/home/ubuntu/vm-setup
multipass shell hops-lab
```

The mount makes `vm-setup/` appear at `/home/ubuntu/vm-setup` inside the guest. If you need the full course for site development, you can mount more directories the same way (`multipass mount ./course hops-lab:/home/ubuntu/hops/course`). To transfer the lab code directory for the netlab image build, copy just that folder:

```bash
# [laptop]
multipass transfer -r ./course/code hops-lab:/home/ubuntu/
```

If you're reading the published course and have no checkout, enter the guest with `multipass shell hops-lab`, install Git with `sudo apt-get install -y git` and clone the course with `git clone https://github.com/codermannn/hops.git ~/hops`. Use the revision containing this primer, then run `ln -s ~/hops/vm-setup ~/vm-setup` so the guest commands below use the same path.

## Give the guest its tools

```bash
# [guest]
hostname
cd ~/vm-setup
./setup-lab.sh
```

For a step-by-step explanation of the installer and permissions, read `vm-setup/README.md` in your checkout.

Docker runs the node containers. Kind builds the cluster. Kubectl sends requests to its API. The installer picks Linux clients for the guest's architecture and verifies their downloaded checksums. It adds you to the `docker` group automatically if needed — but group membership only takes effect after a fresh login.

If setup says you were added to the docker group, exit the guest and re-enter it:

```bash
# [laptop]
# (after the script says to re-login)
multipass shell hops-lab
```

Then re-run the setup and verify. [Docker group access](https://docs.docker.com/engine/install/linux-postinstall/)

```bash
# [guest]
cd ~/vm-setup
./setup-lab.sh
./setup-lab.sh --check
docker info --format '{{.ServerVersion}}'
kind version
kubectl version --client
kind get clusters
```

## Build it once

If `kind get clusters` lists `netlab`, go straight to the readiness checks below. If it is absent, read the shared cluster file. Each `role` line requests one node. The image digest selects the version recorded in the course. The control plane's port mappings reserve the guest's loopback ports 80 and 443 for the ingress lesson.

```bash
# [guest]
cd ~/vm-setup
cat kind-netlab.yaml
kind create cluster --name netlab --config kind-netlab.yaml --wait 3m
```

Use the guest's normal login shell for the next commands. Kind writes the API address and client credentials into the guest's kubeconfig. If the file is missing in this guest, `kind export kubeconfig --name netlab` restores the entry from the existing cluster.

```bash
# [guest]
kubectl config use-context kind-netlab
kind get nodes --name netlab
kubectl wait --for=condition=Ready nodes --all --timeout=180s
kubectl get nodes -L ingress-ready,kubernetes.io/arch
kubectl -n kube-system rollout status deployment/coredns --timeout=180s
docker port netlab-control-plane
```

Look for `netlab-control-plane` and `netlab-worker`, both Ready. Compare their `kubernetes.io/arch` labels with `dpkg --print-architecture` in the guest. On your x86-64 laptop all three should say `amd64`. The pinned digest contains both native Linux variants. Setup pulls the matching variant and checks the cached image architecture. Only the control plane needs the ingress label. Its published ports should include `127.0.0.1:80` and `127.0.0.1:443`. In another laptop terminal, run `multipass list`. There is one lab VM. Docker inside it supplied both machines Kubernetes sees.

Can a workload look up a Service? This short-lived Pod asks cluster DNS for the Kubernetes API's internal name. In the amd64 verification guest it returned `10.96.0.1`. Your Service address can differ. The command removes the Pod when the lookup finishes.

```bash
# [guest]
kubectl --context kind-netlab run hops-dns-check --image=busybox:1.36 --restart=Never \
  --rm -i --command -- nslookup kubernetes.default.svc.cluster.local
```

In the Xubuntu verification run, Docker and Kubernetes agreed on both machines:

```
netlab-control-plane image linux/amd64
netlab-worker image linux/amd64
```

You can read the same value from each running container's image ID:

```bash
# [guest]
for node in netlab-control-plane netlab-worker; do
  image_id=$(docker inspect --format '{{.Image}}' "$node")
  printf '%s image ' "$node"
  docker image inspect --format '{{.Os}}/{{.Architecture}}' "$image_id"
done
```

## Return to your open lesson

A fresh cluster has system Pods. Your earlier Deployments, controllers, namespaces and files belong to your previous lab. Open the setup block of the lesson you were reading and identify its first named object. For example, if it starts by querying an Ingress, inspect `kubectl get ingress -A`. If the controller or route is missing, replay the controller and example-app setup in [Ingress](06-ingress.md). For a local manifest you wrote earlier, transfer that file from the laptop with `multipass transfer ./app.yaml hops-lab:/home/ubuntu/app.yaml`. Check the current context before applying it.

Keep reading in your existing laptop browser tab to retain its progress. For a local copy of the site, mount the full checkout and run the full setup script from the repo root:

```bash
# [laptop]
multipass mount . hops-lab:/home/ubuntu/hops
```

```bash
# [guest]
cd ~/hops
./setup-linux.sh
cd site
guest_ip=$(ip -4 route get 1.1.1.1 | awk '{for(i=1;i<=NF;i++) if($i=="src") print $(i+1)}')
npm run dev -- --host "$guest_ip"
```

Open `http://<guest-ip>:4321` in the laptop's browser. Browser progress is scoped to the site's origin. Keep the same address for subsequent sessions. For ingress exercises, run the lesson's `curl` commands **inside the guest**, where its loopback address reaches the mapped ports.

## Stop for today and come back tomorrow

Exit the guest shell, then stop the VM. Store manifests you want to keep under your guest home directory. Files in `/tmp`, including scratch kubeconfigs made by some lessons, can disappear at boot. Re-run the lesson's kubeconfig setup block when that happens. The VM disk retains Docker's cluster data.

```bash
# [laptop]
multipass stop hops-lab
# Next session
multipass start hops-lab
multipass shell hops-lab
```

```bash
# [guest]
kind get clusters
kubectl --context kind-netlab get --raw=/readyz
kubectl --context kind-netlab get nodes
```

The guest login can become available before Kubernetes finishes restarting. If the API is still starting, repeat the readiness request until it returns `ok`, then list the nodes.

**If a check fails**, find the first layer that failed. If Docker cannot answer, check `systemctl status docker` and `id -nG` in the guest. If creation reports a port conflict, inspect `sudo ss -ltnp` and `docker ps` there. If nodes exist but stay unready, inspect `kubectl describe node netlab-worker`, `kubectl -n kube-system get pods -o wide`, and `free -h`. Save kind's logs with `kind export logs --name netlab` before replacing a failed cluster. Permanent cleanup, when you intend to erase your cluster work, is `kind delete cluster --name netlab` **in the guest**.

**Check yourself.** A lesson can curl its ingress from the guest. Why does the same localhost URL in your laptop browser reach a different place?

<details>
<summary>Answer</summary>

Each machine has its own loopback interface. The port mapping belongs to the guest's Docker engine. The laptop browser connects to the laptop's loopback interface.

</details>

**You understand this when you can** stop the VM, start it again, identify the two nodes from inside it and locate the first object your current lesson needs.

**New words:** guest · Multipass · kubeconfig

**Where you are now** — Your guest owns the course network and your cluster has a known context. Return to your open lesson, or use the [Act V lesson list](README.md) to find your place.
