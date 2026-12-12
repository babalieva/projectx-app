# investment-app

Helm chart for the ProjectX investment app (Flask + gunicorn, backed by PostgreSQL) on EKS.

| | |
|---|---|
| Chart version | `0.1.0` |
| App version (default image tag) | `projectx-opening-candidate-50966fab3140` |
| Kubernetes | `>= 1.27` |

## What it deploys

| Resource | Notes |
|---|---|
| Deployment | Karpenter `general` node pool, soft pod anti-affinity, liveness `/health`, readiness `/`, hardened security context |
| ConfigMap | Non-secret settings (`TICKER`, `DB_*`, `PGSSLMODE`); changing it rolls the pods |
| Service | `ClusterIP` by default |
| ServiceAccount | Token not mounted (the app never calls the Kubernetes API) |
| HTTPRoute | Gateway API route to the Service; optional, off by default. Requires an existing Gateway |
| HorizontalPodAutoscaler | Optional, off by default |

## Secrets: not part of this chart

The chart **never creates or stores credentials**. It only references a Secret that must already exist in the
target namespace, with keys `DB_PASSWORD` and `FINNHUB_KEY`. Default name: `<release>-secret`
(`investment-app-secret` for a release named `investment-app`); override with `secret.existingSecret`.

Create it out of band, for example:

```bash
kubectl create secret generic investment-app-secret -n <namespace> \
  --from-literal=DB_PASSWORD='<password>' \
  --from-literal=FINNHUB_KEY='<key>'
```

Never put real values in `values*.yaml` or commit a Secret manifest. `secret.yaml` and `*-secret.yaml` are gitignored.
For anything beyond a sandbox, prefer External Secrets Operator or Sealed Secrets over `kubectl create secret`.

## Install / upgrade

From the repo root:

```bash
# Check before touching a cluster
helm lint charts/investment-app --strict -f charts/investment-app/values-dev.yaml
helm template investment-app charts/investment-app -f charts/investment-app/values-dev.yaml

# Deploy
helm upgrade --install investment-app charts/investment-app \
  --namespace <namespace> --create-namespace \
  -f charts/investment-app/values-<dev|staging|production>.yaml \
  --atomic --timeout 5m
```

Roll out a new image with `--set image.tag=<tag>`.

### Migrating from the raw manifests

The raw manifests created a Deployment named `investment-app-deployment` with `app: investment-app` labels.
This chart uses standard `app.kubernetes.io/*` labels and names the Deployment `investment-app`, and Deployment
selectors are immutable, so Helm will not adopt the old one. Delete the manifest-created Deployment, ConfigMap
and Service in that namespace first (keep the Secret), then install the chart.

## Environments

Overrides live next to `values.yaml`: `values-dev.yaml`, `values-staging.yaml`, `values-production.yaml`.
They are excluded from the packaged chart via `.helmignore`.

`config.DB_HOST` / `DB_NAME` default to the sandbox RDS instance in every environment. Override them in the staging
and production files before those environments hold real data.

## Values

`values.schema.json` validates input at lint, template and install time (for example, an invalid `service.type` fails fast).
Every key is documented inline in [`values.yaml`](values.yaml). The most commonly changed ones:

| Key | Default | Description |
|---|---|---|
| `replicaCount` | `2` | Pod count (ignored if `autoscaling.enabled`) |
| `image.repository` | ECR `investment-app` | Image repository |
| `image.tag` | `""` | Defaults to chart `appVersion` |
| `config.*` | sandbox DB settings | Non-secret env vars |
| `secret.existingSecret` | `""` | Pre-existing Secret name |
| `service.type` | `ClusterIP` | `ClusterIP`, `NodePort` or `LoadBalancer` |
| `httpRoute.enabled` | `false` | Create a Gateway API HTTPRoute |
| `httpRoute.parentRefs` | `[]` | Gateway to attach to (required when enabled) |
| `httpRoute.hostnames` | `[]` | Hostnames to match |
| `autoscaling.enabled` | `false` | Create an HPA (needs metrics-server) |
| `resources` | 500m CPU / 50Mi-100Mi mem | Requests and limits |
| `nodeSelector` | `karpenter.sh/nodepool: general` | Node placement |
