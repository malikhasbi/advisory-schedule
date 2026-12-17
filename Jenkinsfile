pipeline {
    agent any
    options { timestamps(); disableConcurrentBuilds() }
    triggers { }
    environment {
        COMPOSE_PROJECT_NAME = 'advisory-schedule'
    }
    stages {
        stage('Checkout SCM') {
            steps { checkout scm }
        }
        stage('Syntax & Integrity Test') {
            steps {
                sh '''
                    python3 -m pip install --disable-pip-version-check -r backend/requirements.txt
                    python3 -m py_compile backend/app.py tests/test_api.py
                    docker compose config --quiet
                    python3 -m unittest discover -s tests -p 'test_*.py' -v
                '''
            }
        }
        stage('Build & Scale Deploy') {
            steps {
                sh 'docker compose up -d --build --scale backend=2'
            }
        }
        stage('Health Check Verification') {
            steps {
                sh '''
                    for attempt in $(seq 1 20); do
                      if curl -fsS http://localhost:${APP_PORT:-8080}/health; then exit 0; fi
                      sleep 3
                    done
                    echo "Health check gagal" >&2
                    exit 1
                '''
            }
        }
    }
    post {
        always { sh 'docker compose ps || true' }
    }
}
