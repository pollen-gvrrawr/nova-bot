// CI pipeline for NOVA. Runs on a Windows Jenkins agent with Python on the PATH.
pipeline {
    agent any

    options {
        buildDiscarder(logRotator(numToKeepStr: '20'))
        timeout(time: 15, unit: 'MINUTES')
    }

    stages {
        stage('Set up Python') {
            steps {
                bat 'python --version'
                bat 'python -m venv .venv'
                bat '.venv\\Scripts\\python -m pip install --upgrade pip'
                bat '.venv\\Scripts\\python -m pip install -r requirements.txt'
            }
        }

        stage('Syntax check') {
            steps {
                // Compiles every .py file without running it. The scripts/ files
                // connect to the router and Webex when run, so they are never executed here.
                bat '.venv\\Scripts\\python -m compileall -q -x "\\.venv" .'
            }
        }

        stage('Unit tests') {
            steps {
                script {
                    if (fileExists('tests')) {
                        // pytest exits with 5 when it collects no tests (for example an empty tests/ folder).
                        def rc = bat(returnStatus: true, script: '.venv\\Scripts\\python -m pytest tests --junitxml=test-results.xml')
                        if (rc == 5) {
                            echo 'tests/ has no test files yet, skipping unit tests.'
                        } else if (rc != 0) {
                            error "pytest failed with exit code ${rc}"
                        }
                    } else {
                        echo 'No tests/ folder yet, skipping unit tests.'
                    }
                }
            }
        }
    }

    post {
        always {
            junit allowEmptyResults: true, testResults: 'test-results.xml'

            // Post the result to the NOVA Webex room. Needs the Jenkins credentials
            // webex-bot-token and webex-room-id (Secret text). If they are missing or
            // Webex is unreachable, the build result is not changed.
            script {
                // A pull request from a fork runs the fork's own files, including
                // ci\notify_webex.py, so it must never receive the bot token.
                if (env.CHANGE_FORK) {
                    echo 'Webex notification skipped: pull requests from forks never get the bot token.'
                    return
                }
                try {
                    withCredentials([
                        string(credentialsId: 'webex-bot-token', variable: 'WEBEX_BOT_TOKEN'),
                        string(credentialsId: 'webex-room-id', variable: 'WEBEX_ROOM_ID'),
                    ]) {
                        withEnv(["BUILD_RESULT=${currentBuild.currentResult}"]) {
                            bat 'python ci\\notify_webex.py'
                        }
                    }
                } catch (err) {
                    echo "Webex notification skipped: ${err.getMessage()}"
                }
            }
        }
    }
}
