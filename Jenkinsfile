pipeline {
    agent any

    environment {
        DJANGO_DEBUG = '0'
        DJANGO_SECRET_KEY = 'jenkins-test-only-secret'
        HARMONY_PORT = '8011'
    }

    stages {
        stage('Checkout') {
            steps {
                checkout scm
            }
        }

stage('Install Dependencies') {
    steps {
        sh '''
            python3 -m venv .venv
            .venv/bin/python -m pip install --upgrade pip
            .venv/bin/python -m pip install \
                --default-timeout=300 \
                --retries=10 \
                -r requirements.txt
        '''
    }
}




        stage('Run Checks and Tests') {
            steps {
                sh 'python3 manage.py check'
                sh 'python3 manage.py test'
            }
        }

        stage('Build Docker Image') {
            steps {
                sh 'docker build -t harmonyclass:${BUILD_NUMBER} .'
                sh 'docker tag harmonyclass:${BUILD_NUMBER} harmonyclass:latest'
            }
        }

        stage('Deploy Application') {
            steps {
                sh 'docker compose up -d --build'
            }
        }

        stage('Verify Deployment') {
            steps {
                sh '''
                    for i in $(seq 1 30); do
                        if curl -fsS "http://localhost:${HARMONY_PORT}/health/"; then
                            echo "Application is healthy"
                            exit 0
                        fi
                        sleep 3
                    done
                    echo "Application health check failed"
                    exit 1
                '''
            }
        }
    }

    post {
        success {
            echo 'HarmonyClass CI/CD completed successfully.'
        }
        failure {
            echo 'HarmonyClass CI/CD failed. Deployment stops when checks or tests fail.'
        }
    }
}
