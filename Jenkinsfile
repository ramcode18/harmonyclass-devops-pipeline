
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

        stage('Build Docker Image') {
            steps {
                sh 'docker build -t harmonyclass:${BUILD_NUMBER} .'
                sh 'docker tag harmonyclass:${BUILD_NUMBER} harmonyclass:latest'
            }
        }

        stage('Run Checks and Tests') {
            steps {
                sh '''
                    docker run --rm \
                        -e DJANGO_DEBUG="${DJANGO_DEBUG}" \
                        -e DJANGO_SECRET_KEY="${DJANGO_SECRET_KEY}" \
                        "harmonyclass:${BUILD_NUMBER}" \
                        python manage.py check
                '''

                sh '''
                    docker run --rm \
                        -e DJANGO_DEBUG="${DJANGO_DEBUG}" \
                        -e DJANGO_SECRET_KEY="${DJANGO_SECRET_KEY}" \
                        "harmonyclass:${BUILD_NUMBER}" \
                        python manage.py test
                '''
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
                    echo "Checking HarmonyClass deployment..."

                    for i in $(seq 1 30); do
                        if curl -fsS \
                            -H "Host: localhost" \
                            "http://host.docker.internal:${HARMONY_PORT}/health/"; then

                            echo ""
                            echo "Application is healthy!"
                            exit 0
                        fi

                        echo "Waiting for application..."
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

