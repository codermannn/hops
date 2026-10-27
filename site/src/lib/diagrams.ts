/**
 * Declarative specs for the built diagrams (`<kz-diagram spec="…">`).
 *
 * Why a registry here rather than data in the lesson Markdown: the course files in
 * `course/` are the single source of truth and have to stay readable as plain
 * Markdown on GitHub. So a lesson only ever *names* a figure — `<!-- figure: tcp-handshake -->` —
 * and keeps its ASCII diagram directly underneath. GitHub renders the ASCII; the site renders the
 * built diagram and uses the ASCII as its no-JS fallback. Neither surface loses anything, and the
 * course source stays prose, commands and ASCII.
 *
 * Two kinds, because the lessons draw two genuinely different things:
 *
 *   'walk'  a time–space diagram — two parties, messages crossing between them in time order.
 *           The idiom is Kurose–Ross, not UML: arrows slope downward because a packet takes real
 *           time to cross a wire, which is the whole reason a handshake costs a round trip.
 *   'path'  a single packet's journey through a stack of stages, top to bottom. No second party;
 *           the interesting content is *what each stage does to the packet*.
 *
 * Diagrams that are neither — containment (a Pod holding three containers), side-by-side comparison
 * (before/after a NetworkPolicy), state machines — stay as framed ASCII. Forcing them into a
 * pipeline would throw away the very structure that makes them legible.
 *
 * No colours in this file. Same rule as astro.config.mjs's Mermaid block: the builders emit classed
 * elements only and `global.css` owns every colour, so diagrams follow the theme without a second
 * palette to keep in sync.
 */

/** One row of a walk: either a packet crossing between lanes, or a phase marker spanning them. */
export type WalkStep =
  | {
      kind: 'msg';
      /** Index into `lanes` — who sends. */
      from: number;
      /** Index into `lanes` — who receives. */
      to: number;
      /** The wire-level label: what a sniffer would show you. */
      label: string;
      /** Optional gloss — what the packet *means*, in the sender's voice. */
      says?: string;
    }
  | { kind: 'band'; label: string };

export interface WalkDiagram {
  kind: 'walk';
  /** Column headers, left to right. Two is the common case; three works (client, NAT, server). */
  lanes: string[];
  steps: WalkStep[];
  /** Rendered under the diagram. Say what the *shape* teaches, not what the arrows already say. */
  caption?: string;
}

/**
 * Official Kubernetes icons, served from `public/icons/k8s/`. Apache-2.0 / CC-BY-4.0 — see ASSETS.md.
 * Only used on Act V figures, where the boxes really are these named API objects.
 */
export type IconName = 'pod' | 'svc' | 'ing' | 'node';

export interface PathStage {
  icon?: IconName;
  /** Kept short — SVG text does not wrap, so a long title would run off the diagram. */
  title: string;
  /** Mono lines under the title: the concrete addresses, rules and rewrites. */
  detail?: string[];
  /** Label on the arrow leading *into* this stage — what moves the packet on. */
  via?: string;
}

export interface PathDiagram {
  kind: 'path';
  stages: PathStage[];
  caption?: string;
}

export type Diagram = WalkDiagram | PathDiagram;

export const DIAGRAMS: Record<string, Diagram> = {
  'tcp-handshake': {
    kind: 'walk',
    lanes: ['CLIENT', 'SERVER'],
    caption:
      'Every arrow slopes because a packet takes real time to cross the wire. Read the vertical ' +
      'distance before ESTABLISHED as one full round trip — the price TCP pays before it will ' +
      'carry a single byte of your data.',
    steps: [
      { kind: 'msg', from: 0, to: 1, label: 'SYN · seq=X', says: 'I start at X' },
      {
        kind: 'msg',
        from: 1,
        to: 0,
        label: 'SYN, ACK · seq=Y, ack=X+1',
        says: 'I start at Y, and I saw your X',
      },
      { kind: 'msg', from: 0, to: 1, label: 'ACK · ack=Y+1', says: 'saw your Y — go' },
      { kind: 'band', label: 'connection ESTABLISHED' },
      {
        kind: 'msg',
        from: 0,
        to: 1,
        label: 'data · seq=X+1 (PSH, ACK)',
        says: 'the first real byte',
      },
    ],
  },

  /** act-3/05-tls.md — TLS 1.2, because 1.3 folds these into fewer trips but the events are the same. */
  'tls-handshake': {
    kind: 'walk',
    lanes: ['CLIENT', 'SERVER'],
    caption:
      'Count the direction changes: four before any key material moves. This is the cost TLS 1.2 pays ' +
      'on top of the TCP handshake that had to finish first — and the reason TLS 1.3 exists is to ' +
      'collapse it.',
    steps: [
      { kind: 'band', label: 'TCP already ESTABLISHED' },
      {
        kind: 'msg',
        from: 0,
        to: 1,
        label: 'ClientHello',
        says: 'versions and ciphers I offer, a random, SNI: example.com',
      },
      {
        kind: 'msg',
        from: 1,
        to: 0,
        label: 'ServerHello',
        says: 'the version and cipher I chose, my random',
      },
      { kind: 'msg', from: 1, to: 0, label: 'Certificate', says: 'my leaf cert + chain' },
      { kind: 'msg', from: 1, to: 0, label: 'ServerHelloDone', says: 'your turn' },
      { kind: 'band', label: 'client verifies the chain to a trusted root' },
      {
        kind: 'msg',
        from: 0,
        to: 1,
        label: 'ClientKeyExchange',
        says: 'key material, encrypted to the server’s public key',
      },
      {
        kind: 'msg',
        from: 0,
        to: 1,
        label: 'ChangeCipherSpec · Finished',
        says: 'everything after this is encrypted',
      },
      { kind: 'msg', from: 1, to: 0, label: 'ChangeCipherSpec · Finished' },
      { kind: 'band', label: 'encrypted channel ready — HTTP can flow' },
    ],
  },

  /**
   * act-5/05-coredns.md — why an unqualified name is expensive. The four NXDOMAINs are the lesson,
   * so they are drawn one at a time rather than summarised: the waste is the point.
   */
  'coredns-ndots': {
    kind: 'walk',
    lanes: ['POD', 'CoreDNS'],
    caption:
      '“api” has zero dots, which is fewer than ndots:5 — so the resolver walks the whole search ' +
      'list before trying the name as given. Four wasted round trips, doubled again because each is ' +
      'sent for A and AAAA. Naming the namespace (api.shop) is the fix.',
    steps: [
      { kind: 'msg', from: 0, to: 1, label: 'api.default.svc.cluster.local' },
      { kind: 'msg', from: 1, to: 0, label: 'NXDOMAIN' },
      { kind: 'msg', from: 0, to: 1, label: 'api.svc.cluster.local' },
      { kind: 'msg', from: 1, to: 0, label: 'NXDOMAIN' },
      { kind: 'msg', from: 0, to: 1, label: 'api.cluster.local' },
      { kind: 'msg', from: 1, to: 0, label: 'NXDOMAIN' },
      { kind: 'msg', from: 0, to: 1, label: 'api.', says: 'tried as absolute' },
      { kind: 'msg', from: 1, to: 0, label: 'NXDOMAIN' },
      { kind: 'band', label: 'name the namespace: api.shop' },
      { kind: 'msg', from: 0, to: 1, label: 'api.shop.svc.cluster.local' },
      { kind: 'msg', from: 1, to: 0, label: 'A 10.96.210.2', says: 'the ClusterIP' },
    ],
  },

  /**
   * act-3/04-http.md — one request, one response. Modelled as two arrows rather than one per header
   * line, because the client writes the whole request with a single `write()`: drawing the headers as
   * separate messages would invent round trips that never happen. What the shape has to teach is that
   * the blank line, not any header, is what ends the headers.
   */
  'http-exchange': {
    kind: 'walk',
    lanes: ['CLIENT', 'SERVER'],
    caption:
      'One round trip, two text blocks. Notice that nothing in the protocol counts the headers — the ' +
      'blank line is the only thing that ends them, and Content-Length is the only thing that ends ' +
      'the body. Get either wrong and the parser reads your body as headers.',
    steps: [
      { kind: 'band', label: 'TCP already ESTABLISHED' },
      {
        kind: 'msg',
        from: 0,
        to: 1,
        label: 'request line · headers · BLANK LINE',
        says: 'GET /get HTTP/1.1, then Host:, then nothing at all',
      },
      {
        kind: 'msg',
        from: 1,
        to: 0,
        label: 'status line · headers · BLANK LINE · body',
        says: 'HTTP/1.1 200 OK, then Content-Length: 257, then 257 bytes',
      },
    ],
  },

  /**
   * act-2/03-icmp-and-udp.md — TTL as a hop budget. Drawn as a path because that is literally what
   * the field measures: one stage per router, one decrement each.
   */
  'ttl-decrement': {
    kind: 'path',
    caption:
      'The counter is the whole mechanism. It is not a clock and not a distance — it is a budget of ' +
      'hops, and the router that spends the last one is obliged to say so. Traceroute is that ' +
      'obligation turned into a mapping tool.',
    stages: [
      { title: 'sender', detail: ['sets TTL = 64', '(Linux default)'] },
      { via: 'forwarded', title: 'router R1', detail: ['TTL 64 → 63'] },
      { via: 'forwarded', title: 'router R2', detail: ['TTL 63 → 62'] },
      { via: 'forwarded', title: 'router R3', detail: ['TTL 62 → 61'] },
      {
        via: 'if the packet is looping, this keeps going',
        title: 'TTL reaches 0',
        detail: [
          'the router DROPS it',
          'and sends ICMP time-exceeded',
          '(type 11) back to the sender',
        ],
      },
    ],
  },

  /**
   * act-4/03-iptables-and-nat.md — the five hooks, drawn for a *forwarded* packet.
   *
   * The source ASCII shows the full branching diagram, which is the right reference. A path can only
   * show one route through it, so this draws the forwarding case — the one Kubernetes cares about —
   * and the caption names the local-delivery variant rather than pretending the fork isn't there.
   *
   * Deliberately carries NO DNAT/SNAT annotation. Lesson 03 stops at "where may a packet be touched";
   * naming the two edits here would hand over the answer to the question 03a is built to make the
   * reader want. The NAT-annotated version of this same path is the ASCII figure in 03a itself.
   */
  'iptables-hooks': {
    kind: 'path',
    caption:
      'This is the route a *forwarded* packet takes. A packet addressed to the machine itself turns ' +
      'left after the routing decision into INPUT, and one born on the machine starts at OUTPUT — ' +
      'which is why the chain whose counters move tells you which of the three a packet was.',
    stages: [
      { title: 'packet arrives', detail: ['on some interface'] },
      {
        via: 'before any routing decision',
        title: 'PREROUTING',
        detail: ['raw, mangle, nat — no filter', 'the first hook any', 'arriving packet reaches'],
      },
      {
        via: 'the fork: whose packet is this?',
        title: 'routing decision',
        detail: ['for me → INPUT', 'for someone else → FORWARD', 'born here → started at OUTPUT'],
      },
      {
        via: '"for someone else"',
        title: 'FORWARD',
        detail: [
          'mangle, filter, security',
          'accept or drop happens HERE',
          'ip_forward=0 stops it here',
        ],
      },
      {
        via: 'the path is chosen; last chance to edit',
        title: 'POSTROUTING',
        detail: ['mangle, nat — no filter', 'the last hook before', 'the packet is on the wire'],
      },
      { via: 'out', title: 'packet leaves' },
    ],
  },

  /**
   * act-4/04-overlay-vxlan.md — a packet inside a packet. The point of drawing it as a path is that
   * encapsulation is a *stage*, not a diagram of nesting: the same bytes acquire a wrapper, travel as
   * something else, and have it removed.
   */
  'vxlan-encap': {
    kind: 'path',
    caption:
      'The physical network never learns a Pod IP exists — it only ever sees 192.168.1.10 → ' +
      '192.168.1.11. That is the whole trick, and the ~50 bytes of wrapper is its price: the reason ' +
      'an overlay Pod MTU must be set below the node MTU, exactly as Act II warned.',
    stages: [
      {
        icon: 'pod',
        title: 'Pod 10.244.1.5 on node A',
        detail: ['inner packet:', 'src 10.244.1.5 → dst 10.244.2.7'],
      },
      {
        via: 'the CNI hands it to the vxlan device',
        title: 'ENCAPSULATE',
        detail: [
          'outer UDP: 192.168.1.10 → 192.168.1.11',
          'dport 8472 (VXLAN)',
          '+ VXLAN header, inner frame inside',
          '≈ 50 bytes added',
        ],
      },
      {
        icon: 'node',
        via: 'routed by the OUTER header',
        title: 'physical network',
        detail: ['sees only node A → node B', 'knows no Pod IPs at all'],
      },
      {
        via: 'arrives on node B port 8472',
        title: 'DECAPSULATE',
        detail: ['strip outer UDP + VXLAN', 'recover the inner packet unchanged'],
      },
      {
        icon: 'pod',
        via: 'delivered into the Pod netns',
        title: 'Pod 10.244.2.7 on node B',
        detail: ['read() — it never knew it was wrapped'],
      },
    ],
  },

  /**
   * act-5/03b-pod-to-pod.md — the cross-node hop on kindnet, one stage per device the packet crosses.
   *
   * Every address is the lesson's own, measured on netlab. The point is what is *missing*: no bridge
   * and no tunnel device, because both nodes share one network and a plain route is enough.
   */
  'cni-cross-node': {
    kind: 'path',
    caption:
      "Nothing wraps the packet: tcpdump on the worker's eth0 shows 10.244.1.60 → 10.244.0.6 as it " +
      'is, and no UDP 8472. That works only because the nodes share one network. Put a router ' +
      'between them and a plugin must wrap it (VXLAN), teach the router (BGP), or use addresses the ' +
      'network already knows (cloud VPC IPs).',
    stages: [
      { icon: 'pod', title: 'Pod web 10.244.1.60 · eth0', detail: ['default via 10.244.1.1'] },
      {
        via: 'its veth, to the node',
        title: 'netlab-worker',
        detail: ['route: 10.244.0.0/24 via 172.19.0.3', 'written by kindnet from the Node podCIDR'],
      },
      {
        icon: 'node',
        via: 'out eth0, unwrapped',
        title: 'the Docker network 172.19.0.0/16',
        detail: ['one hop: node to node', 'carries Pod addresses as they are'],
      },
      {
        via: 'arrives on eth0',
        title: 'netlab-control-plane',
        detail: ['route: 10.244.0.6 dev veth…', "down the Pod's own cable"],
      },
      { icon: 'pod', via: 'delivered', title: 'Pod far 10.244.0.6 calls read()' },
    ],
  },

  /**
   * act-5/08-debugging.md — the five questions as a descent.
   *
   * The source ASCII is a list, and a list is exactly the wrong shape for it: the method's entire
   * claim is that these are *ordered*, because a lie at a lower layer makes every higher layer look
   * broken. Drawn as a path, the order is the diagram.
   */
  'debug-five-questions': {
    kind: 'path',
    caption:
      'Read top to bottom and stop at the first lie. The order is not a style preference — a wrong ' +
      'answer at any stage makes every stage below it look broken, so checking TCP before DNS tells ' +
      'you nothing you can trust.',
    stages: [
      {
        title: '1 · Does the name resolve?',
        detail: ['/etc/resolv.conf', 'dig @<CoreDNS ClusterIP>', '(Act II · CoreDNS)'],
      },
      {
        via: 'the name gave you an address — is it reachable?',
        title: '2 · Is there a route?',
        detail: ['ip route get <addr>', '(Act II · CNI)'],
      },
      {
        via: 'a route exists — is the packet rewritten or dropped?',
        title: '3 · NAT and firewall',
        detail: [
          'iptables-save -t nat · -t filter',
          'EndpointSlice · conntrack -L',
          'NetworkPolicy',
          '(Act IV · Services)',
        ],
      },
      {
        via: 'the packet is leaving — does anything answer?',
        title: '4 · Does TCP connect?',
        detail: [
          'tcpdump: SYN / SYN-ACK / RST',
          'RST = refused · silence = dropped',
          '(Act II–III)',
        ],
      },
      {
        via: 'it arrived — is anyone home?',
        title: '5 · Is the app listening?',
        detail: ['ss -tlnp inside the Pod', 'bound to 0.0.0.0 or just 127.0.0.1?', '(Act I)'],
      },
    ],
  },

  /** act-5/04-services.md — the chain walk that turns a ClusterIP into a real Pod address. */
  'k8s-service-path': {
    kind: 'path',
    caption:
      'Nothing owns 10.96.81.171 — it is on no interface in the cluster. It works because every node ' +
      'carries iptables rules that rewrite it before the packet is routed, and conntrack remembers ' +
      'the rewrite so the reply can be un-rewritten on the way back.',
    stages: [
      {
        icon: 'pod',
        title: 'client calls connect()',
        detail: ['10.96.81.171:80 — the api ClusterIP', 'that exists on no interface'],
      },
      {
        via: "into the node's nat table, PREROUTING (OUTPUT if the node itself sends)",
        title: 'KUBE-SERVICES',
        detail: ['match dst 10.96.81.171 dpt 80', '→ jump KUBE-SVC-BL4V…'],
      },
      {
        icon: 'svc',
        via: 'one chain per Service',
        title: 'KUBE-SVC-BL4V…',
        detail: [
          'probability 0.333 → SEP for .66',
          'probability 0.500 → SEP for .68',
          '(fallthrough)     → SEP for .69',
        ],
      },
      {
        via: 'the statistic module picks one endpoint',
        title: 'KUBE-SEP-…',
        detail: ['DNAT --to-destination', '10.244.1.68:8080 ← the rewrite'],
      },
      {
        icon: 'pod',
        via: 'conntrack records orig ↔ reply, then normal routing',
        title: 'Pod 10.244.1.68 calls read()',
        detail: ['reached down its veth (lesson 03)'],
      },
    ],
  },

  /** act-5/06-ingress.md — where TLS stops, and where the packet becomes plain HTTP. */
  'k8s-ingress-path': {
    kind: 'path',
    caption:
      'The single most useful fact on this page is where the TLS handshake from Act III terminates: at ' +
      'the controller Pod, not at the backend. The controller reads the name twice (SNI for the ' +
      'certificate, Host: for the route), then opens plain HTTP straight to a Pod it found in the ' +
      "Service's EndpointSlice — the access log names 10.244.1.81:8080, not a ClusterIP.",
    stages: [
      { title: 'client', detail: ['HTTPS to api.example.test'] },
      {
        via: 'one address, port 443',
        title: '127.0.0.1:443 on your Mac',
        detail: ["kind's port mapping", '(a cloud LoadBalancer elsewhere)'],
      },
      {
        icon: 'ing',
        via: 'hostPort 443 on the control-plane node',
        title: 'Ingress controller Pod',
        detail: [
          'SNI picks the certificate',
          'TLS TERMINATES HERE (key from a Secret)',
          'Host: picks the backend',
        ],
      },
      {
        icon: 'pod',
        via: 'plain HTTP, straight to a Pod from the EndpointSlice',
        title: 'backend Pod 10.244.1.81:8080',
        detail: ['read() — no certificate here'],
      },
    ],
  },
};
