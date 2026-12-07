# NOVA: Network Operations Virtual Assistant

NOVA is a Webex chatbot that lets Level 1 (L1) support engineers apply and verify device configuration changes through NETCONF. An engineer sends a command in a Webex space, NOVA pushes the change to the router's running-config, reads the config back to confirm the change, and replies in the same space.

This is the final project for IT26210 System Integration and Architecture (DEVASC), Basic Chatbot for L1 Support Provisioning.

## Team

| Member                    | Technical role                  | Agile role   |
| ------------------------- | ------------------------------- | ------------ |
| Samantha Pauleen Guevarra | Lead Python / NETCONF Developer | Developer    |
| Frances Gwyneth Fajardo   | Webex Integration Developer     | Scrum Leader |
| Sofiagail Lustre          | QA / CI-CD Engineer             | Recorder     |

## Planned commands

Send these in the NOVA Webex space. In a group space, mention the bot first, for example `@NOVA /hostname R1`.

| Command                           | What it changes              | Example                                       |
| --------------------------------- | ---------------------------- | --------------------------------------------- |
| `/hostname <name>`                | Device hostname              | `/hostname BRANCH-R1`                         |
| `/description <interface> <text>` | Interface description        | `/description GigabitEthernet2 Uplink to ISP` |
| `/loopback <number> <ip> <mask>`  | Creates a loopback interface | `/loopback 10 10.10.10.1 255.255.255.255`     |
| `/help`                           | Lists the commands           | `/help`                                       |

After each change, NOVA reads the running-config and reports whether the change was applied.

## How it works

```
Webex space ──> NOVA bot (Python) ──NETCONF (port 830)──> CSR1000v router
     ^               |                                          |
     |               └──── reads running-config to verify <─────┘
     └──── confirmation or error message

GitHub (pull requests) ──> Jenkins ──> runs unit tests on every commit
```

## Tech stack

- Python 3.12
- [ncclient](https://github.com/ncclient/ncclient) for NETCONF
- Webex REST API (`webexapis.com/v1`) through `requests`
- Cisco IOS XE YANG models (`Cisco-IOS-XE-native`)
- pytest for unit tests
- Jenkins for CI/CD
- GitHub Projects for the backlog and Kanban board

## Project structure

```
nova-bot/
├── scripts/
│   ├── test_netconf_connection.py   # checks NETCONF access to the router
│   └── test_webex_bot.py            # checks the bot can post to the Webex space
├── .env.example                     # template for local settings (copy to .env)
├── Jenkinsfile                      # CI pipeline: install, syntax check, unit tests
├── requirements.txt
└── README.md
```

Planned additions: `bot/` (Webex listener and command parser), `netconf_ops/` (config changes and verification) and `tests/` (unit tests).

## Setup

### 1. Lab device

NOVA targets a Cisco CSR1000v (IOS XE) running in VirtualBox, the same VM used in the DEVASC labs.

1. Import the CSR1000v `.ova` into VirtualBox and start it.
2. On the router console, find its IP address:
   ```
   show ip interface brief
   ```
3. Make sure NETCONF is turned on:
   ```
   configure terminal
   netconf-yang
   end
   write memory
   ```

### 2. Python packages

```
python -m pip install -r requirements.txt
```

### 3. Local settings

Copy `.env.example` to `.env` and fill in the values. Ask the team for the bot token and room ID.

```
WEBEX_BOT_TOKEN=
WEBEX_ROOM_ID=
DEVICE_HOST=
DEVICE_USER=
DEVICE_PASS=
```

### 4. Check the connections

```
python scripts/test_netconf_connection.py
python scripts/test_webex_bot.py
```

The first should print a NETCONF session ID and the router's hostname. The second should post a message in the Webex space.

## Continuous integration (Jenkins)

Jenkins builds every branch and pull request using the `Jenkinsfile`. Each build:

1. Creates a virtual environment and installs `requirements.txt`.
2. Compiles every `.py` file to catch syntax errors. The `scripts/` files are never run, because they connect to the router and post to Webex.
3. Runs the unit tests in `tests/` with pytest and publishes the results.

GitHub sends a webhook to Jenkins on every push and pull request, so a build starts within seconds. The result shows as a check on the commit and the pull request.

To run the same tests on your own machine (no router or Webex needed):

```
python -m pytest
```

`pytest.ini` limits pytest to `tests/`, so the connection scripts in `scripts/` are never run.

### Setting up Jenkins on a Windows machine

1. Install Java 21, Git and Python 3.12+ system-wide (so they are on the system PATH).
2. Install the Jenkins LTS Windows installer from https://www.jenkins.io/download/. It runs as the `Jenkins` service at http://localhost:8080.
3. Open http://localhost:8080 and unlock Jenkins with the initial admin password. The unlock page shows the path of the file that holds it, which depends on the Jenkins version and the account the service runs as. Print it from an administrator PowerShell window, for example:
   ```
   Get-Content "<path shown on the unlock page>"
   ```
4. Choose **Install suggested plugins**, then create an admin user.
5. Create a GitHub personal access token at **GitHub Settings > Developer settings > Personal access tokens > Tokens (classic)**. Use a classic token: fine-grained tokens cannot access a repository owned by another user's personal account. Tick the `public_repo` and `repo:status` scopes (or the whole `repo` scope if the repository is private). You must be a collaborator on the repository for Jenkins to report build results.
6. In Jenkins, go to **Manage Jenkins > Credentials > System > Global credentials > Add Credentials**:
   - Kind: **Username with password**
   - Username: your GitHub username
   - Password: the token
   - ID: `github-token`
7. Go to **New Item**, enter `nova-bot`, choose **Multibranch Pipeline**, then:
   - **Branch Sources > Add source > GitHub**, credentials `github-token`, repository URL `https://github.com/pollen-gvrrawr/nova-bot.git`.
   - **Build Configuration**: by Jenkinsfile.
   - **Scan Multibranch Pipeline Triggers**: tick **Periodically if not otherwise run**, interval **5 minutes**.
8. Save. Jenkins scans the repository and starts a build for each branch and open pull request.

9. Go to **Manage Jenkins > System > GitHub API usage** and choose **Throttle at/near rate limit**. The default spreads requests out evenly and can pause scans for several minutes.

### GitHub webhook (builds start within seconds)

GitHub cannot reach `localhost`, so Jenkins is exposed through an [ngrok](https://ngrok.com) tunnel with a fixed free domain.

The real address is kept out of this public README. Ask the person who runs Jenkins for it; repo admins can also see it in the webhook under **Settings > Webhooks**. Below, `<your-ngrok-domain>` stands for it (for example `something-random.ngrok-free.dev`).

1. Sign up at ngrok.com. Your free domain is shown under **Share Localhost**.
2. Install ngrok (`winget install ngrok.ngrok` or the Microsoft Store) and save your authtoken. Copy the command from the ngrok dashboard; never commit the token.
   ```
   ngrok config add-authtoken <your authtoken>
   ```
3. Start the tunnel and leave the window open:
   ```
   ngrok http 8080 --url https://<your-ngrok-domain>
   ```
4. Jenkins is now reachable from the internet, so lock it down in **Manage Jenkins > Security** before adding the webhook:
   - use a strong admin password
   - untick **Allow users to sign up**
   - under **Authorization**, choose **Logged-in users can do anything** and untick **Allow anonymous read access**, so visitors cannot see jobs or builds without logging in
5. In **Manage Jenkins > System**, set **Jenkins URL** to `https://<your-ngrok-domain>/`.
6. The repository owner adds the webhook at **Settings > Webhooks > Add webhook**:
   - Payload URL: `https://<your-ngrok-domain>/github-webhook/` (with the trailing `/`)
   - Content type: `application/json`
   - Events: **Let me select individual events** > **Pushes** and **Pull requests**
7. Check it: the ping under **Recent Deliveries** shows response 200, and in Jenkins **nova-bot > Multibranch Pipeline Events** lists each push a few seconds after it happens.

Webhooks only arrive while the Jenkins laptop is on and ngrok is running. The 5-minute scan from step 7 above stays on as a backup, so anything pushed while it was off is built when it comes back.

### Build results in the Webex room

After every build, Jenkins posts the result in the NOVA Webex space through `ci/notify_webex.py`, for example:

> ✅ Jenkins build #3 passed: PR #40 Document the GitHub webhook

The message links to the pull request or commit on GitHub, never to Jenkins, so the Jenkins address is not shared in the room. To turn it on, add two credentials in **Manage Jenkins > Credentials > System > Global credentials > Add Credentials**, both of kind **Secret text**:

| ID                | Secret                                |
| ----------------- | ------------------------------------- |
| `webex-bot-token` | the bot token (`WEBEX_BOT_TOKEN`)     |
| `webex-room-id`   | the room ID (`WEBEX_ROOM_ID`)         |

Without them, builds still run and the notification is skipped. A Webex problem never changes the build result.

Security rules for this step:

- Use the **same bot token** as NOVA. The bot ignores its own messages, so a build message can never be run as a command.
- Pull requests from forks never get the token, because they run the fork's own copy of `ci/notify_webex.py`. Their result still shows as a check on GitHub.
- PR titles and branch names are posted as plain text (no links, mentions or formatting), because anyone opening a PR chooses them.

## Contributing

The `main` branch is protected. All changes go through a pull request.

1. Pick an issue from the project board and move it to **In Progress**.
2. Update `main` and create a branch:
   ```
   git checkout main
   git pull
   git checkout -b feature/short-description
   ```
   Branch prefixes: `feature/` for new work, `fix/` for bug fixes, `docs/` for documentation.
3. Commit with a message that says what changed, for example `Add loopback config change`.
4. Push the branch and open a pull request. Fill in the template, including `Closes #<issue number>`.
5. Request a review from a teammate. At least one approval is needed, and every review comment must be resolved before merging.
6. Merge, delete the branch, and check that the issue closed.

If you find a problem, open a **Bug** issue describing what happened and how to reproduce it, then fix it in a `fix/` branch.

## Known limitations

- Built for a lab environment, not a production network.
- The lab CSR1000v only offers legacy `ssh-rsa` (SHA-1) host keys, so `requirements.txt` pins `paramiko` below version 4. A production setup would upgrade IOS XE and use modern host key algorithms.
- NETCONF host key checking is turned off (`hostkey_verify=False`) for the lab VM.
- Supports three configuration changes: hostname, interface description and loopback interface.
