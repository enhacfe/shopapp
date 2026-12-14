# ShopApp: microservices DevOps project

A small online shop made of **3 Python/Flask microservices + PostgreSQL**, ready for a
Jenkins → Docker → Kubernetes (Minikube) → Prometheus/Grafana pipeline.

```
Browser ──> frontend (5000) ──> product-service (5001) ──> PostgreSQL (5432)
                   │                    ▲
                   └──> order-service (5002) ──┘ (checks + reserves stock), also stores orders in PostgreSQL
```

| Service | What it does | Key endpoints |
|---|---|---|
| `frontend` | Web UI: product list, order form, orders page | `/`, `/orders`, `/order` (POST), `/stress`, `/health`, `/metrics` |
| `product-service` | Product catalogue and stock, stored in PostgreSQL | `/api/products`, `/api/products/<id>`, `/api/products/<id>/reserve`, `/api/cpu`, `/health`, `/metrics` |
| `order-service` | Creates orders; calls product-service to check and reserve stock | `/api/orders` (GET/POST), `/health`, `/metrics` |
| `postgres` | Database for products and orders | 5432 |

Every service exposes Prometheus metrics at `/metrics`: request count and response-time histograms.

## Repository layout
```
frontend/ product-service/ order-service/   app.py, requirements.txt, Dockerfile, tests/ (pytest)
functional-tests/      Selenium tests (screenshots saved on failure)
k8s/                   Namespace, Secret, PV/PVC, Deployments, Services, HPA
monitoring/            Helm values, ServiceMonitor, Grafana dashboard
load/locustfile.py     Locust load test
scripts/               load-hpa, stop-load, kill-pod, check-availability, run-locust, port-forward, cleanup
docker-compose.yml     Runs the whole app with Docker (also used for the functional tests)
Jenkinsfile            The 8-stage pipeline
```

## Run it locally (optional)
```bash
docker compose up --build        # open http://localhost:5000
```

---

## 1. EC2 setup (Ubuntu 24.04, t3.large or bigger, 30 GB disk)
Security group: allow inbound **22, 8080, 5000, 3000, 9090**.

```bash
# Java + Jenkins
sudo apt update && sudo apt install -y fontconfig openjdk-17-jre curl git
sudo wget -O /etc/apt/keyrings/jenkins-keyring.asc https://pkg.jenkins.io/debian-stable/jenkins.io-2023.key
echo "deb [signed-by=/etc/apt/keyrings/jenkins-keyring.asc] https://pkg.jenkins.io/debian-stable binary/" | sudo tee /etc/apt/sources.list.d/jenkins.list
sudo apt update && sudo apt install -y jenkins

# Docker + compose plugin
sudo apt install -y docker.io docker-compose-v2
sudo usermod -aG docker jenkins && sudo usermod -aG docker ubuntu

# kubectl, Minikube, Helm
curl -LO "https://dl.k8s.io/release/$(curl -Ls https://dl.k8s.io/release/stable.txt)/bin/linux/amd64/kubectl" && sudo install kubectl /usr/local/bin/
curl -LO https://storage.googleapis.com/minikube/releases/latest/minikube-linux-amd64 && sudo install minikube-linux-amd64 /usr/local/bin/minikube
curl https://raw.githubusercontent.com/helm/helm/main/scripts/get-helm-3 | bash

sudo systemctl restart jenkins

# Start Minikube AS THE JENKINS USER so the pipeline can use kubectl
sudo su - jenkins -s /bin/bash
minikube start --driver=docker --cpus=2 --memory=6g
minikube addons enable metrics-server     # needed for the HPA
kubectl get nodes
exit
```

> Run the demo scripts below as the jenkins user too (`sudo su - jenkins -s /bin/bash`, then `cd ~/workspace/<job-name>`).
> Locust: `pip install locust` (or `sudo apt install python3-pip && pip install --break-system-packages locust`).

## 2. Jenkins setup
1. Open `http://<EC2-IP>:8080`. Unlock it with `sudo cat /var/lib/jenkins/secrets/initialAdminPassword` and install the suggested plugins.
2. **Manage Jenkins → Plugins**: install **Docker Pipeline, GitHub, HTML Publisher, Pipeline: Stage View, Timestamper**. Git, Pipeline and JUnit come with the suggested plugins.
3. **Manage Jenkins → Credentials**: add *Username with password*, ID **`dockerhub`** (your DockerHub username + an access token).
4. In the `Jenkinsfile`, set `DOCKERHUB_USER = 'your-dockerhub-username'`, then commit.
5. **New Item → Pipeline**:
   - Build Triggers: tick **GitHub hook trigger for GITScm polling**.
   - Pipeline: **Pipeline script from SCM** → Git → your repo URL → branch `*/main` → Script Path `Jenkinsfile`.
6. **GitHub repo → Settings → Webhooks → Add webhook**:
   Payload URL `http://<EC2-IP>:8080/github-webhook/`, content type `application/json`, *Just the push event*.
7. Click **Build Now** once. This first run registers the parameters and the webhook trigger. After that, every `git push` starts the pipeline.

## 3. What each pipeline stage does
| # | Stage | Details |
|---|---|---|
| 1 | Code Fetch | `checkout scm`, prints repo URL, branch, commit and `git status` |
| 2 | Code Build | Inside a `python:3.12-slim` **Docker agent**: creates a venv per service, installs dependencies, compiles, import check |
| 3 | Unit Tests | `pytest` for each service (24 tests), published with `junit` |
| 4 | Docker Images | Builds 3 images, tags `:<build number>` and `:latest`, pushes to DockerHub |
| 5 | Functional Tests | `docker compose` starts the app + Selenium Chrome; 6 Selenium tests; JUnit + HTML report; screenshots of failures archived |
| 6 | Deploy | Fills in the image user and tag, `kubectl apply -f k8s/`, waits for rollouts, smoke test |
| 7 | Monitoring | Helm installs kube-prometheus-stack, applies the ServiceMonitor and dashboard, starts port-forwards |
| 8 | Cleanup | Waits `CLEANUP_DELAY_MINUTES` (default 15), then removes Kubernetes resources, monitoring, containers and images |

A failed stage stops the pipeline, so nothing after it runs.

Open after stage 7: App `http://<EC2-IP>:5000` · Grafana `http://<EC2-IP>:3000` (admin / admin123) → dashboard **ShopApp Monitoring** · Prometheus `http://<EC2-IP>:9090` (Status → Targets shows the shopapp targets).

**Tip:** for the demos below, run **Build with Parameters** and untick `RUN_CLEANUP` so the app stays up. Run cleanup at the end with a normal build, or with `bash scripts/cleanup.sh`.

## 4. Demos for the report

### HPA / autoscaling (6b)
```bash
kubectl get hpa -n shopapp -w          # terminal 1
kubectl get pods -n shopapp -w         # terminal 2
./scripts/load-hpa.sh 4                # terminal 3: adds one load pod per minute
./scripts/stop-load.sh                 # then watch it scale back down
```
CPU requests are 100m and the target is 50%, so product-service scales from 1 up to 5 pods.

### Fault tolerance (6c)
```bash
./scripts/check-availability.sh        # terminal 1: keeps calling the app
./scripts/kill-pod.sh frontend         # terminal 2: deletes a pod, shows its replacement
```

### Rolling update (6d)
1. Start `./scripts/check-availability.sh` and leave it running.
2. In `frontend/app.py`, change `VERSION = os.getenv("APP_VERSION", "1.0")` to `"2.0"`, commit and push.
3. The webhook builds a new image tag and Kubernetes replaces the pods one at a time (`maxUnavailable: 0`).
4. The availability script shows the version change from 1.0 to 2.0 with no failed requests. Also try:
   `kubectl rollout history deployment/frontend -n shopapp` and `kubectl rollout undo deployment/frontend -n shopapp`.

### Load testing: before vs after scaling (7c)
```bash
# Before: autoscaling off, 1 pod each
kubectl delete hpa --all -n shopapp
kubectl scale deployment product-service frontend --replicas=1 -n shopapp
./scripts/run-locust.sh before-hpa

# After: autoscaling on
kubectl apply -f k8s/07-hpa.yaml
./scripts/run-locust.sh after-hpa
```
Each run tests 10, 50 and 150 users for 3 minutes each, saving CSV files in `load/results/`. Compare average and p95 response time, req/s and failures, and take Grafana screenshots of CPU, replicas and latency during each run.
Interactive Locust UI instead: `locust -f load/locustfile.py --host http://$(minikube ip):30080` → `http://<EC2-IP>:8089` (open port 8089).

## Useful PromQL (already on the dashboard)
```
sum(rate(container_cpu_usage_seconds_total{namespace="shopapp",container!=""}[1m])) by (pod)
kube_deployment_status_replicas_available{namespace="shopapp"}
sum(kube_pod_container_status_restarts_total{namespace="shopapp"}) by (pod)
sum(rate(flask_http_request_total{namespace="shopapp"}[1m])) by (service)
histogram_quantile(0.95, sum(rate(flask_http_request_duration_seconds_bucket{namespace="shopapp"}[1m])) by (le, service))
```

## Troubleshooting
- **`permission denied ... docker.sock`**: you didn't restart Jenkins after `usermod -aG docker jenkins`.
- **kubectl in Jenkins can't find the cluster**: Minikube was started as another user. Start it as `jenkins`.
- **HPA shows `<unknown>` targets**: run `minikube addons enable metrics-server` and wait a minute.
- **Pods stuck `ImagePullBackOff`**: check `DOCKERHUB_USER` in the Jenkinsfile, and that the images are public on DockerHub.
- **Monitoring stage is slow or pods Pending**: the instance is too small. Use t3.large (8 GB) or bigger.
- **PVC stays Pending on a rerun**: the old PV is still *Released*. Run `kubectl delete pv shopapp-postgres-pv` and redeploy.
