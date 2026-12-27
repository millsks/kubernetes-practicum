/* Curriculum manifest. The object below must stay valid JSON: practicum check-site parses it. */
window.CURRICULUM = {
  "title": "Kubernetes Practicum",
  "python": "3.14",
  "badge": "kind on your Mac",
  "parts": [
    {
      "id": "part0",
      "number": 0,
      "title": "Orientation",
      "level": "Start here",
      "summary": "Install the toolchain, start Colima, create a three-node kind cluster, and see where Docker ends and containerd begins.",
      "modules": [
        {
          "id": "m00",
          "title": "Your Mac Lab: Colima and kind",
          "href": "modules/m00-mac-lab.html",
          "minutes": 90,
          "summary": "How this practicum works, the toolchain, Colima and kind, Docker vs containerd, the primer cluster, and keeping it healthy."
        }
      ],
      "projects": []
    },
    {
      "id": "part1",
      "number": 1,
      "title": "Stage 1 · Foundations",
      "level": "Level 1 · Novice",
      "summary": "How Kubernetes thinks, the Pod, and the controllers that keep Pods running: Deployments, rollouts, and the other workload kinds.",
      "modules": [
        {
          "id": "m01",
          "title": "How Kubernetes Thinks",
          "href": "modules/m01-how-kubernetes-thinks.html",
          "minutes": 120,
          "summary": "The control plane and nodes, the API and its objects, desired vs actual state, controllers and reconciliation, and the kubectl verbs you use daily."
        },
        {
          "id": "m02",
          "title": "Pods",
          "href": "modules/m02-pods.html",
          "minutes": 150,
          "summary": "Pod anatomy, the lifecycle, probes, requests and limits and QoS, init containers and native sidecars, security context, and debugging a Pod."
        },
        {
          "id": "m03",
          "title": "Deployments and Workloads",
          "href": "modules/m03-deployments-and-workloads.html",
          "minutes": 150,
          "summary": "ReplicaSets and Deployments, label selectors, rolling updates and rollbacks, maxSurge and maxUnavailable, and when to use a StatefulSet, DaemonSet, Job, or CronJob."
        }
      ],
      "projects": []
    },
    {
      "id": "internals1",
      "number": "I1",
      "title": "Cluster Internals · See the parts",
      "level": "Internals 1 · Novice",
      "summary": "A clean lab of its own, then every component of a real cluster found, probed, and switched off, and a container built by hand from kernel features.",
      "modules": [
        {
          "id": "i00",
          "title": "A Clean Lab",
          "href": "modules/i00-a-clean-lab.html",
          "minutes": 45,
          "summary": "A dedicated Colima profile, Docker context, and kubeconfig, and a two-node cluster you can break and delete freely."
        },
        {
          "id": "i01",
          "title": "Map the Cluster",
          "href": "modules/i01-map-the-cluster.html",
          "minutes": 150,
          "summary": "Processes, ports, files, and certificates of every component, who starts whom, and what still works when each one stops."
        },
        {
          "id": "i02",
          "title": "Containers Without Kubernetes",
          "href": "modules/i02-containers-without-kubernetes.html",
          "minutes": 150,
          "summary": "Namespaces, a root filesystem, and cgroups by hand, then runc, containerd, shims, and the pause container behind a real Pod."
        }
      ],
      "projects": []
    },
    {
      "id": "internals2",
      "number": "I2",
      "title": "Cluster Internals · Control plane by hand",
      "level": "Internals 2 · Intermediate",
      "summary": "Send requests with curl, read and restore etcd, and write a controller for a resource type you invented.",
      "modules": [
        {
          "id": "i03",
          "title": "The API Server, by Hand",
          "href": "modules/i03-the-api-server.html",
          "minutes": 180,
          "summary": "Requests, authentication, RBAC, admission, your own policy, and an API server that won't start."
        },
        {
          "id": "i04",
          "title": "etcd: The Cluster's Memory",
          "href": "modules/i04-etcd.html",
          "minutes": 180,
          "summary": "Keys, revisions, readable Secrets, and a real backup and restore."
        },
        {
          "id": "i05",
          "title": "Controllers and Watches",
          "href": "modules/i05-controllers.html",
          "minutes": 210,
          "summary": "List and watch, ownership, finalizers, garbage collection, CRDs, and a controller of your own."
        }
      ],
      "projects": []
    },
    {
      "id": "internals3",
      "number": "I3",
      "title": "Cluster Internals · The nodes",
      "level": "Internals 3 · Advanced",
      "summary": "Place Pods by hand, do the kubelet's job, wire up a Pod network, and follow a Service through the kernel's rules.",
      "modules": [
        {
          "id": "i06",
          "title": "The Scheduler",
          "href": "modules/i06-the-scheduler.html",
          "minutes": 180,
          "summary": "Binding, filtering and scoring, taints, FailedScheduling, and a scheduler you write yourself."
        },
        {
          "id": "i07",
          "title": "The Kubelet",
          "href": "modules/i07-the-kubelet.html",
          "minutes": 180,
          "summary": "The sync loop, CRI by hand, node conditions, and what happens when a node goes silent."
        },
        {
          "id": "i08",
          "title": "Pod Networking and CNI",
          "href": "modules/i08-pod-networking.html",
          "minutes": 180,
          "summary": "veth pairs, a CNI plugin run by hand, routes between nodes, and how each failure looks."
        },
        {
          "id": "i09",
          "title": "Services, kube-proxy, and DNS",
          "href": "modules/i09-services-and-dns.html",
          "minutes": 180,
          "summary": "ClusterIPs as kernel rules, stale rules, selectors and ports, CoreDNS, and ndots."
        }
      ],
      "projects": []
    },
    {
      "id": "internals4",
      "number": "I4",
      "title": "Cluster Internals · The whole system",
      "level": "Internals 4 · Pro",
      "summary": "Three control-plane nodes, quorum lost and regained, and ten broken clusters to diagnose from symptoms alone.",
      "modules": [
        {
          "id": "i10",
          "title": "High Availability and Quorum",
          "href": "modules/i10-high-availability.html",
          "minutes": 180,
          "summary": "Raft in plain words, leader election, losing one node and then quorum, and the right recovery."
        },
        {
          "id": "i11",
          "title": "The Final Exam",
          "href": "modules/i11-final-exam.html",
          "minutes": 240,
          "summary": "Ten faults, one complaint each. Diagnose, prove, and repair."
        }
      ],
      "projects": []
    }
  ],
  "reference": [
    {
      "id": "ref-roadmap",
      "title": "Roadmap",
      "href": "reference/roadmap.html",
      "summary": "Stages 2-4 (networking, packaging and scaling, production) and the GitOps capstone."
    },
    {
      "id": "ref-kubelab",
      "title": "kubelab Reference",
      "href": "reference/kubelab.html",
      "summary": "Every kubelab helper used in lessons and lab checks: manifests, quantities, selectors, validation, workloads, kind configs, and lint."
    },
    {
      "id": "ref-cheatsheet",
      "title": "kubectl and kind Cheat Sheet",
      "href": "reference/cheatsheet.html",
      "summary": "The commands, fields, and Pod states from Stage 1 on one page."
    },
    {
      "id": "ref-glossary",
      "title": "Glossary",
      "href": "reference/glossary.html",
      "summary": "Terms used in the course, with links to where each is taught."
    }
  ]
};
