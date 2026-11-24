# Logging in to the cluster

An engineer leaves the company on a Friday. On Monday someone asks the obvious question: what can they still do?

The honest answer is "we do not know", because everyone on the platform team logs in to the production cluster with the **same admin certificate**. It came out of the cluster's setup, it was copied into a shared vault, and it is valid for a year. Ask the cluster who is calling and it gives one answer, whoever it is. You will run this yourself on the cluster built below; this is what it prints:

```
ATTRIBUTE                                           VALUE
Username                                            kubernetes-admin
Groups                                              [kubeadm:cluster-admins system:authenticated]
Extra: authentication.kubernetes.io/credential-id   [X509SHA256=4ce27319aa9e0b304a3d7d506ecbb3502a8cc5be5225224083512ca2b85de434]
```

That is every engineer (the `credential-id` value will differ on your cluster). The API server can keep a record of every request and who made it, which [Act X](../act-10-cluster-security/README.md) turns on, and that record would name this one user for every action. There is no per-person switch to turn off, only a file that has already been copied. Lesson 05 built the other half: an **identity provider** (IdP), a service that owns the passwords and mints signed tokens. Lesson 04 showed that a Kubernetes API server can verify a signed token against a published key. What you have not done is point the second at the first.

> **Predict first —** you will make the API server trust an IdP, and put one person in a group there. Commit to an answer for each.
> (a) The IdP signs a token for `rahul`. What does `kubectl auth whoami` say?
> (b) Can he list Pods?
> (c) The IdP also has a group literally named `system:masters`, and `rahul` is in it. What does he get?
> (d) You disable `rahul` in the IdP. How long does the token he already holds keep working?

### The bench

Three pieces: a CA and certificate for the IdP, a cluster that trusts it, and the IdP itself. The API server insists on **HTTPS** for the issuer's address, so you need Act VIII's certificate skills before you need any Kubernetes. Everything below is a lab: the passwords are `admin` and `rahul-pw`, and the key file is world-readable.

```bash
# [mac]
mkdir -p "${TMPDIR:-/tmp}/authlab/authn" && cd "${TMPDIR:-/tmp}/authlab"
openssl genpkey -algorithm ED25519 -out ca.key
openssl req -new -x509 -key ca.key -out ca.crt -days 365 \
  -subj "/CN=Lab Root CA" -addext "basicConstraints=critical,CA:TRUE"
openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 -out idp.key
openssl req -new -key idp.key -out idp.csr -subj "/CN=idp"
printf 'subjectAltName=DNS:idp\nbasicConstraints=CA:FALSE\n' > idp.ext
openssl x509 -req -in idp.csr -CA ca.crt -CAkey ca.key -out idp.crt \
  -days 90 -extfile idp.ext 2>/dev/null
mkdir certs && cp idp.crt idp.key certs/ && chmod 644 certs/idp.key
```

The IdP's key is **P-256 elliptic-curve, not Ed25519**, because Keycloak refuses an Ed25519 key with `Unsupported algorithm identifier`. `basicConstraints=CA:FALSE` marks it as a leaf (lesson 05's second rule), and `2>/dev/null` hides `openssl`'s progress lines. `chmod 644` lets the container's non-root user read the key, and only `certs/` is shared with the container, so the CA's private key stays out of it. The certificate is for the name `idp`, which is how containers on Docker's `kind` network will find the IdP.

Now the setting that makes this lesson work. Since Kubernetes 1.34 (check yours with `kubectl version`) the API server can read its login rules from one file, an `AuthenticationConfiguration`, passed with `--authentication-config`. This is **structured authentication**, which replaces a pile of `--oidc-*` flags with a file that can say more:

```bash
# [mac]
{ cat <<'EOF'
apiVersion: apiserver.config.k8s.io/v1
kind: AuthenticationConfiguration
jwt:
  - issuer:
      url: https://idp:8443/realms/lab
      audiences: [kube]
      certificateAuthority: |
EOF
sed 's/^/        /' ca.crt
cat <<'EOF'
    claimMappings:
      username: { claim: preferred_username, prefix: "oidc:" }
      groups:   { claim: groups,             prefix: "oidc:" }
EOF
} > authn/authn.yaml
```

Read it as three questions. **Which issuer do you trust?** `url` is the name that must appear in a token's `iss` claim, and the API server fetches that issuer's published keys from there. **Which tokens are for you?** the token's `aud` claim must be one of the `audiences`, so a token minted for another application is refused. **What do the claims become?** `claimMappings` turns the token's `preferred_username` into the Kubernetes username and its `groups` claim into Kubernetes groups, and `prefix: "oidc:"` is put in front of both. You will see in a moment why the prefix matters.

Give the kind node that file and the flag:

```bash
# [mac]
cat > kind-authlab.yaml <<EOF
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
nodes:
  - role: control-plane
    extraMounts:
      - hostPath: $PWD/authn
        containerPath: /etc/kubernetes/authn
    kubeadmConfigPatches:
      - |
        kind: ClusterConfiguration
        apiServer:
          extraArgs:
            authentication-config: /etc/kubernetes/authn/authn.yaml
          extraVolumes:
            - name: authn
              hostPath: /etc/kubernetes/authn
              mountPath: /etc/kubernetes/authn
              readOnly: true
              pathType: DirectoryOrCreate
EOF
kind create cluster --name authlab --config kind-authlab.yaml --kubeconfig "$PWD/authlab.kubeconfig"
```

`--kubeconfig` writes the new cluster's credentials to a file of its own, so your other clusters' configs are untouched. The cluster comes before the IdP because creating it is what makes the `kind` Docker network the IdP will join. The API server will keep retrying to reach the issuer until the IdP is up.

Now the IdP, on the same network as the node. It is Keycloak, the one from lesson 05, over HTTPS this time, and the version this lesson was run with is 26.8.1:

```bash
# [mac]
docker run -d --name idp --network kind -v "$PWD/certs":/certs:ro \
  -e KC_BOOTSTRAP_ADMIN_USERNAME=admin -e KC_BOOTSTRAP_ADMIN_PASSWORD=admin \
  -e KC_HOSTNAME=https://idp:8443 \
  -e KC_HTTPS_CERTIFICATE_FILE=/certs/idp.crt -e KC_HTTPS_CERTIFICATE_KEY_FILE=/certs/idp.key \
  quay.io/keycloak/keycloak:26.8.1 start-dev
for i in $(seq 60); do docker logs idp 2>&1 | grep -q "started in" && break; sleep 2; done; docker logs idp 2>&1 | grep "started in"
```

`KC_HOSTNAME` is what Keycloak writes into every token's `iss`, so it must equal the `url` above to the character. Then one realm with one person, one group and one client, set up the way lesson 05 did it. The extra piece is a **mapper** that copies the user's group names into a `groups` claim:

```bash
# [mac]
KC(){ docker exec idp /opt/keycloak/bin/kcadm.sh "$@"; }
KC config credentials --server http://localhost:8080 --realm master --user admin --password admin
KC create realms -s realm=lab -s enabled=true >/dev/null
KC update realms/lab -s accessTokenLifespan=60
KC create groups -r lab -s name=platform-eng >/dev/null
KC create users -r lab -s username=rahul -s enabled=true -s email=rahul@example.test \
  -s emailVerified=true -s firstName=Rahul -s lastName=L >/dev/null
KC set-password -r lab --username rahul --new-password rahul-pw
UID_=$(KC get users -r lab -q username=rahul --fields id --format csv --noquotes)
GRP_=$(KC get groups -r lab --fields id,name --format csv --noquotes | grep platform-eng | cut -d, -f1)
KC update users/$UID_/groups/$GRP_ -r lab -s realm=lab -s userId=$UID_ -s groupId=$GRP_ -n
KC create clients -r lab -s clientId=kube -s publicClient=true -s directAccessGrantsEnabled=true >/dev/null
CID=$(KC get clients -r lab -q clientId=kube --fields id --format csv --noquotes)
KC create clients/$CID/protocol-mappers/models -r lab -s name=groups -s protocol=openid-connect \
  -s protocolMapper=oidc-group-membership-mapper -s consentRequired=false \
  -s config.'"claim.name"'=groups -s config.'"full.path"'=false \
  -s config.'"id.token.claim"'=true -s config.'"access.token.claim"'=true >/dev/null
```

`UID_` and `GRP_` end in an underscore because zsh reserves `UID` and `GID`. `-n` on `update` means "send exactly these fields", which membership needs. `accessTokenLifespan=60` makes tokens live 60 seconds so the last experiment takes a minute, not an afternoon. The functions `KC` and `tokreq`, and the variables, live only in this terminal: in a new one, redefine them before going on. `directAccessGrantsEnabled` lets this lesson fetch a token with a password from a script; a real login is the browser flow of lesson 05. Your laptop cannot resolve the name `idp`, only containers on the `kind` network can, so every request to the IdP runs inside the node, using the CA you made:

```bash
# [mac]
docker exec -i authlab-control-plane sh -c 'cat > /tmp/lab-ca.crt' < ca.crt
tokreq(){ docker exec authlab-control-plane curl -sS --cacert /tmp/lab-ca.crt \
  -X POST https://idp:8443/realms/lab/protocol/openid-connect/token \
  -d grant_type=password -d client_id=kube -d username=rahul -d password=rahul-pw -d scope=openid; }
tokreq | python3 -c '
import json,sys,base64
t=json.load(sys.stdin)["id_token"]; p=t.split(".")[1]; p+="="*(-len(p)%4)
c=json.loads(base64.urlsafe_b64decode(p))
print({k:c[k] for k in ("iss","aud","preferred_username","groups")})'
```

```
{'iss': 'https://idp:8443/realms/lab', 'aud': 'kube', 'preferred_username': 'rahul', 'groups': ['platform-eng']}
```

That is lesson 03's token, with the four claims the cluster's configuration reads:

| Token claim | Checked or mapped by | Becomes |
|---|---|---|
| `iss` | `issuer.url` | must be equal |
| `aud` | `audiences` | must be listed |
| `preferred_username` | `claimMappings.username` | `oidc:rahul` |
| `groups` | `claimMappings.groups` | `oidc:platform-eng` |

The `groups` value is a name that only the IdP knows about.

### The login

A token goes into your kubeconfig as one more credential, next to the admin certificate. `settok` fetches a fresh one and stores it, and you will call it again because tokens here live a minute:

```bash
# [mac]
export KUBECONFIG="$PWD/authlab.kubeconfig"
settok(){ kubectl config set-credentials rahul \
  --token="$(tokreq | python3 -c 'import json,sys;print(json.load(sys.stdin)["id_token"])')" >/dev/null; }
settok
kubectl config set-context rahul --cluster=kind-authlab --user=rahul
kubectl --context rahul auth whoami
kubectl --context rahul get pods -A
```

```
ATTRIBUTE                                           VALUE
Username                                            oidc:rahul
Groups                                              [oidc:platform-eng system:authenticated]
Error from server (Forbidden): pods is forbidden: User "oidc:rahul" cannot list resource "pods" in API group "" at the cluster scope
```

That answers (a) and (b). The cluster now knows who is calling, `oidc:rahul`, and a group it never created. It also refuses to let him do anything, which is Act IX's first lesson again: **authentication is a different step from authorization**. The login proved who he is and handed over names; no rule mentions them yet. Write the rule against the **group** and not the person:

```bash
# [mac]
kubectl --context kind-authlab create clusterrolebinding platform-eng-view \
  --clusterrole=view --group=oidc:platform-eng
kubectl --context rahul get pods -n kube-system | head -2
kubectl --context rahul delete pod -n kube-system etcd-authlab-control-plane
```

```
clusterrolebinding.rbac.authorization.k8s.io/platform-eng-view created
NAME                                            READY   STATUS    RESTARTS   AGE
coredns-559f6c778d-r9bcj                        1/1     Running   0          112m
Error from server (Forbidden): pods "etcd-authlab-control-plane" is forbidden: User "oidc:rahul" cannot delete resource "pods" in API group "" in the namespace "kube-system"
```

Lesson 06's RBAC, with a subject that comes from outside. `view` can read, not delete. Who may read is now decided by **membership of a group in the IdP**: add a person there and they can read, remove them and they cannot, and no rule in the cluster has to be edited.

### Why the prefix is there

Predict (c). Put `rahul` in an IdP group named `system:masters`, which is the name Act VI found hard-wired to full power, and fetch a fresh token:

```bash
# [mac]
KC create groups -r lab -s name=system:masters >/dev/null
GRP_=$(KC get groups -r lab --fields id,name --format csv --noquotes | grep system:masters | head -1 | cut -d, -f1)
KC update users/$UID_/groups/$GRP_ -r lab -s realm=lab -s userId=$UID_ -s groupId=$GRP_ -n
settok
kubectl --context rahul auth whoami
kubectl --context rahul get secrets -A
```

```
ATTRIBUTE                                           VALUE
Username                                            oidc:rahul
Groups                                              [oidc:platform-eng oidc:system:masters system:authenticated]
Error from server (Forbidden): secrets is forbidden: User "oidc:rahul" cannot list resource "secrets" in API group "" at the cluster scope
```

The group arrived as **`oidc:system:masters`**, a name nothing is bound to. Without a prefix, the group would reach RBAC under exactly the name Act VI found hard-wired to full power, and anyone who can create a group in the IdP could be a cluster admin. (This lesson did not run the unprefixed case, which would need a second cluster; the prefixed case above is what you measured.) **The prefix is how the cluster keeps names it owns apart from names someone else can type.**

### The engineer leaves

Now (d). Disable the person in the IdP and watch three things: a new login, the token already in hand, and the shared certificate for comparison:

The token from the last step is older than 60 seconds by now, so fetch a fresh one first. The 15 s and 65 s below are measured from that `settok`:

```bash
# [mac]
settok
KC update users/$UID_ -r lab -s enabled=false
echo "new login:"; tokreq | python3 -c 'import json,sys;d=json.load(sys.stdin);print(d["error"],"-",d["error_description"])'
sleep 15; echo "old token, 15 s later:"; kubectl --context rahul auth whoami 2>&1 | sed -n 2p
sleep 50; echo "old token, 65 s later:"; kubectl --context rahul auth whoami 2>&1 | head -1
echo "the shared certificate:"; kubectl --context kind-authlab auth whoami | sed -n 2p
```

```
new login:
invalid_grant - Account disabled
old token, 15 s later:
Username                                            oidc:rahul
old token, 65 s later:
error: You must be logged in to the server (Unauthorized)
the shared certificate:
Username                                            kubernetes-admin
```

A disabled account **cannot get a new token** at once, and **the token he holds keeps working** until it expires, which here is 60 seconds. This is lesson 05's gap between a revoked grant and a verified signature, now measured against a cluster: the API server verifies a signature offline and never asks the IdP about that token. So the real guarantee is a time bound, and **you choose it** with the token lifespan. The shared certificate is the same story with a bound of a year and no name on it. The answer for it is not to revoke it, which you cannot, but to stop handing it out: keep it for an emergency, and replace it as the way people log in.

### The plugin that does the browser part

You fetched that token by password from inside a container. In real use, the person runs `kubectl`, and a small program called **`kubelogin`** does lesson 05's browser flow for them: it opens the IdP's login page, receives the code on `localhost`, trades it for a token, caches it, and hands it to `kubectl` whenever it asks. It plugs in through one stanza in the kubeconfig, which tells `kubectl` to run a command to get its credential:

```yaml
users:
  - name: rahul-login
    user:
      exec:
        apiVersion: client.authentication.k8s.io/v1
        command: kubectl
        args:
          - oidc-login
          - get-token
          - --oidc-issuer-url=https://idp:8443/realms/lab
          - --oidc-client-id=kube
          - --certificate-authority=authlab/ca.crt
```

This lesson did **not** run that step. It needs a browser, an address your laptop can resolve (`idp` is only a Docker network name), and a client registered with a `redirectUris` entry, which the `kube` client here lacks. `kubelogin` installs as a `kubectl` plugin (`kubectl oidc-login`), and the `--certificate-authority` path above is relative to where you run it. The part to remember is where it sits: `kubelogin` is not part of the cluster and not part of the IdP, only the thing that turns a login page into the token you have just built by hand.

### Clean up

```bash
# [mac]
docker rm -f idp
kind delete cluster --name authlab --kubeconfig "$PWD/authlab.kubeconfig"
cd "${TMPDIR:-/tmp}" && rm -rf authlab
unset KUBECONFIG
```

<!-- figure -->

```
   BEFORE   one admin cert, kept in a vault
              whoami -> kubernetes-admin   (everyone)   lifetime: a year
   AFTER    person --login--> IdP --signed token--> kubectl --> API server
              API server holds: issuer URL + audience + CA + claim mappings
              whoami -> oidc:rahul   groups: oidc:platform-eng

   authentication  =  who:  the token's claims, mapped and PREFIXED
   authorization   =  what: a (Cluster)RoleBinding naming the GROUP (lesson 06)
   offboarding     =  remove from the group; the old token lives to its expiry
```

> **Check yourself —** the platform team asks the IdP admin to add a group called `cluster-admin` in the IdP, and binds the Kubernetes `cluster-admin` role to the group name `cluster-admin`. They forgot the prefix in the binding. Who gets cluster-admin, and what should the binding have said?

<details>
<summary>Answer</summary>

Nobody. The API server turns the IdP's `cluster-admin` into `oidc:cluster-admin` before RBAC sees it, so a binding to `cluster-admin` matches no one. Fix the binding to name `oidc:cluster-admin`. The failure is quiet, an unbound group and not an error, so test with `kubectl auth can-i ... --as=oidc:rahul --as-group=oidc:cluster-admin` or a real token.

</details>

> **You understand this when you can** say what the API server needs in order to trust an IdP (issuer URL, audience, the CA, claim mappings); explain why a login does not give any permission until a binding names the group; say what the `oidc:` prefix protects against; and say how long a token keeps working after the account is disabled, and which setting decides it.

**New words:** structured authentication · identity provider · `kubelogin` · groups claim

**Not in this lesson:** the browser login itself (it is the capstone's first step), refresh tokens in a kubeconfig, and the older `--oidc-*` flags.

**Where you are now** — For the people who log in through the IdP, the cluster can tell them apart and taking access away is a change in one place. The shared certificate still works until you stop using it.

**Which raises:** every mechanism in this act is now something you have built or measured — an identity, a token, a signature you checked by hand, a delegation, rules in both shapes, and a cluster that trusts a provider you control. Each of those was a choice you made here: an issuer, an audience, a prefix, a lifespan. **What does the cluster do when nobody made the choice, and what does it record about who did what?** That is **[Act X](../act-10-cluster-security/README.md)**.

---

↑ **[Act IX overview](README.md)** · Prev: **[Two ways to write down a permission](06-rbac-and-abac.md)** · Next: **[Test yourself](test-yourself.md)** →
