
pipeline {
    agent any

    options {
        timestamps()
        disableConcurrentBuilds()
    }

    environment {
        COMPOSE_PROJECT_NAME = 'advisory-schedule'
        APP_PORT = '8090'
    }

    stages {
        stage('Checkout SCM') {
            steps {
                checkout scm
            }
        }

        stage('Syntax & Integrity Test') {
            steps {
                sh '''
                    set -eu

                    WORKSPACE_REL="${WORKSPACE#/var/jenkins_home/}"

                    if [ "$WORKSPACE_REL" = "$WORKSPACE" ]; then
                        echo "Workspace bukan berada di /var/jenkins_home"
                        exit 1
                    fi

                    docker run --rm \
                        -v jenkins-data:/jenkins-home \
                        -w "/jenkins-home/$WORKSPACE_REL" \
                        python:3.13-slim \
                        sh -ec '
                            python -m pip install --disable-pip-version-check \
                                -r backend/requirements.txt

                            python -m py_compile \
                                backend/app.py tests/test_api.py

                            python -m unittest discover \
                                -s tests -p "test_*.py" -v
                        '
                '''

                withCredentials([
                    string(credentialsId: 'advisory-secret-key', variable: 'SECRET_KEY'),
                    string(credentialsId: 'advisory-student-password', variable: 'STUDENT_PASSWORD'),
                    string(credentialsId: 'advisory-lecturer-password', variable: 'LECTURER_PASSWORD')
                ]) {
                    sh '''
                        set +x
                        docker compose config --quiet
                    '''
                }
            }
        }

        stage('Build & Scale Deploy') {
            steps {
                withCredentials([
                    string(credentialsId: 'advisory-secret-key', variable: 'SECRET_KEY'),
                    string(credentialsId: 'advisory-student-password', variable: 'STUDENT_PASSWORD'),
                    string(credentialsId: 'advisory-lecturer-password', variable: 'LECTURER_PASSWORD')
                ]) {
                    sh '''
                        set +x
                        docker compose up -d --build --scale backend=2
                    '''
                }
            }
        }

        stage('Health Check') {
            steps {
                sh '''
                    set -eu

                    attempt=1

                    while [ "$attempt" -le 20 ]; do
                        if python3 -c '
import json
import urllib.request

url = "http://host.docker.internal:8090/health"
response = urllib.request.urlopen(url, timeout=5)
data = json.loads(response.read().decode())

assert data.get("status") == "ok", data
assert data.get("database") == "ok", data

print(data)
'; then
                            echo "Health check berhasil"
                            exit 0
                        fi

                        echo "Percobaan $attempt gagal, mencoba kembali..."
                        sleep 3
                        attempt=$((attempt + 1))
                    done

                    echo "Health check gagal setelah 20 percobaan"
                    exit 1
                '''
            }
        }
    }
}
