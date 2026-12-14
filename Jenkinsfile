// ShopApp CI/CD pipeline
// Before the first run: change DOCKERHUB_USER below, and add the 'dockerhub' credential in Jenkins.
pipeline {
    agent any

    triggers {
        githubPush()   // run automatically when GitHub sends a push webhook
    }

    parameters {
        booleanParam(name: 'RUN_CLEANUP', defaultValue: true,
                     description: 'Remove everything at the end. Untick to keep the app running for demos.')
        string(name: 'CLEANUP_DELAY_MINUTES', defaultValue: '15',
               description: 'Minutes to wait before cleanup, so you can check the app and Grafana.')
    }

    options {
        disableConcurrentBuilds()
        timestamps()
        buildDiscarder(logRotator(numToKeepStr: '10'))
    }

    environment {
        DOCKERHUB_USER       = 'enhacfe'                 
        DOCKERHUB_CREDS      = 'dockerhub'                 // Jenkins credential ID
        IMAGE_TAG            = "${BUILD_NUMBER}"
        SERVICES             = 'product-service order-service frontend'
        K8S_NAMESPACE        = 'shopapp'
        COMPOSE_PROJECT_NAME = 'shopapp-ci'
        COMPOSE_FILES        = '-f docker-compose.yml -f docker-compose.test.yml'
        FRONTEND_PORT        = '8090'                      // host port used only during functional tests
    }

    stages {

        // ---------------- 1. Code Fetch ----------------
        stage('Code Fetch') {
            steps {
                checkout scm
                sh '''
                    echo "===== Repository information ====="
                    echo "Repository URL : $(git config --get remote.origin.url)"
                    echo "Branch         : ${GIT_BRANCH}"
                    echo "Commit         : ${GIT_COMMIT}"
                    echo "Last commit    :"; git log -1 --pretty=format:'  %h  %an  %ad%n  %s' --date=local
                    echo ""
                    echo "===== Checkout status ====="
                    git status
                    ls -la
                '''
            }
        }

        // ---------------- 2. Code Build (Docker build agent) ----------------
        stage('Code Build') {
            agent {
                docker {
                    image 'python:3.12-slim'
                    args '-e HOME=/tmp'
                    reuseNode true
                }
            }
            steps {
                sh '''
                    set -e
                    for svc in $SERVICES; do
                        echo "===== Building $svc ====="
                        cd "$svc"
                        python -m venv .venv
                        . .venv/bin/activate
                        pip install --quiet --upgrade pip
                        pip install --quiet -r requirements.txt
                        python -m compileall -q .
                        SKIP_DB_INIT=1 DATABASE_URL=sqlite:////tmp/build-check.db python -c "import app; print('$svc imports OK')"
                        deactivate
                        cd ..
                    done
                '''
            }
            post {
                failure { echo 'Build failed: later stages will not run.' }
            }
        }

        // ---------------- 3. Unit Testing ----------------
        stage('Unit Tests') {
            agent {
                docker {
                    image 'python:3.12-slim'
                    args '-e HOME=/tmp'
                    reuseNode true
                }
            }
            steps {
                sh '''
                    set -e
                    mkdir -p reports
                    for svc in $SERVICES; do
                        echo "===== Testing $svc ====="
                        cd "$svc"
                        . .venv/bin/activate
                        python -m pytest -v --junitxml=../reports/unit-$svc.xml tests/
                        deactivate
                        cd ..
                    done
                '''
            }
            post {
                always { junit 'reports/unit-*.xml' }
                failure { echo 'Unit tests failed: stopping the pipeline.' }
            }
        }

        // ---------------- 4. Docker Image Creation ----------------
        stage('Docker Images') {
            steps {
                script {
                    docker.withRegistry('https://index.docker.io/v1/', env.DOCKERHUB_CREDS) {
                        env.SERVICES.split(' ').each { svc ->
                            def image = docker.build("${env.DOCKERHUB_USER}/shopapp-${svc}:${env.IMAGE_TAG}", "./${svc}")
                            image.push()          // tag = build number
                            image.push('latest')  // tag = latest
                        }
                    }
                }
                sh 'docker images | grep shopapp- || true'
            }
        }

        // ---------------- 5. Functional Testing (Selenium) ----------------
        stage('Functional Tests') {
            steps {
                sh '''
                    set -e
                    export HOST_UID=$(id -u) HOST_GID=$(id -g)
                    rm -rf functional-tests/reports
                    mkdir -p functional-tests/reports/screenshots
                    docker compose $COMPOSE_FILES run --rm functional-tests
                '''
            }
            post {
                always {
                    junit allowEmptyResults: true, testResults: 'functional-tests/reports/functional-results.xml'
                    publishHTML(target: [
                        reportName : 'Selenium Functional Report',
                        reportDir  : 'functional-tests/reports',
                        reportFiles: 'functional-report.html',
                        keepAll    : true,
                        alwaysLinkToLastBuild: true,
                        allowMissing: true
                    ])
                    archiveArtifacts allowEmptyArchive: true, artifacts: 'functional-tests/reports/screenshots/*.png'
                    sh 'docker compose $COMPOSE_FILES down -v --remove-orphans || true'
                }
                failure { echo 'Functional tests failed: see the screenshots in Build Artifacts.' }
            }
        }

        // ---------------- 6. Kubernetes Deployment ----------------
        stage('Deploy to Kubernetes') {
            steps {
                sh '''
                    set -e
                    kubectl config use-context minikube
                    # Put the DockerHub user and this build's tag into the manifests, then apply them in order
                    for f in k8s/*.yaml; do
                        sed -e "s|DOCKERHUB_USER|${DOCKERHUB_USER}|g" -e "s|IMAGE_TAG|${IMAGE_TAG}|g" "$f"
                        echo "---"
                    done | kubectl apply -f -

                    for d in postgres product-service order-service frontend; do
                        kubectl rollout status deployment/$d -n $K8S_NAMESPACE --timeout=300s
                    done

                    echo "===== Deployed resources ====="
                    kubectl get deployments,pods,services,hpa,pvc -n $K8S_NAMESPACE -o wide
                    kubectl get pv

                    echo "===== Smoke test ====="
                    curl -sf http://$(minikube ip):30080/health
                    curl -sf http://$(minikube ip):30080/ | grep -q "ShopApp" && echo "Frontend is serving pages"
                '''
            }
        }

        // ---------------- 7. Prometheus / Grafana ----------------
        stage('Monitoring') {
            steps {
                sh '''
                    set -e
                    helm repo add prometheus-community https://prometheus-community.github.io/helm-charts || true
                    helm repo update
                    helm upgrade --install monitoring prometheus-community/kube-prometheus-stack \
                        -n monitoring --create-namespace \
                        -f monitoring/values.yaml --wait --timeout 15m

                    kubectl apply -f monitoring/servicemonitor.yaml
                    kubectl apply -f monitoring/grafana-dashboard-configmap.yaml
                    kubectl get pods -n monitoring

                    # Make the app, Grafana and Prometheus reachable from your browser
                    JENKINS_NODE_COOKIE=dontKillMe BUILD_ID=dontKillMe bash scripts/port-forward.sh
                '''
                echo 'App: http://<EC2-IP>:5000   Grafana: http://<EC2-IP>:3000 (admin / admin123)   Prometheus: http://<EC2-IP>:9090'
            }
        }

        // ---------------- 8. Cleanup ----------------
        stage('Cleanup') {
            when { expression { return params.RUN_CLEANUP } }
            steps {
                echo "Waiting ${params.CLEANUP_DELAY_MINUTES} minutes before cleanup, so you can verify the app and dashboards..."
                sleep(time: params.CLEANUP_DELAY_MINUTES.toInteger(), unit: 'MINUTES')
                sh 'bash scripts/cleanup.sh'
            }
        }
    }

    post {
        success { echo "Pipeline finished. Images: ${DOCKERHUB_USER}/shopapp-*:${IMAGE_TAG}" }
        failure { echo 'Pipeline failed. Check the stage logs above.' }
    }
}
