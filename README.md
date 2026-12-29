[![Deploy to Homelab](https://github.com/prithviraj-chaudhuri/home-lab/actions/workflows/deploy.yml/badge.svg)](https://github.com/prithviraj-chaudhuri/home-lab/actions/workflows/deploy.yml)

# Home Lab Setup

This repository contains Ansible playbooks and configurations to set up and manage services for your homelab. The playbooks automate the deployment of various services like Traefik, Portainer, Pi-hole, FileBrowser, GitHub Runner, and more.

## Prerequisites

Before running the playbooks, ensure the following prerequisites are met:

1. **Supported hosts and Ansible**:
   - Use Fedora or Ubuntu 24.04 or newer on the target, with Podman 4.6 or
     newer, systemd, Python 3, SSH, and sudo access for `ansible-user`. The service paths
     currently assume that user's home is `/home/ansible-user`.
   - Use a current Ansible release on the control node; older versions,
     including Ubuntu 24.04's packaged ansible-core 2.16.3, cannot manage
     newer Fedora DNF5 installations. The self-hosted runner uses the pinned
     Ansible community package, which includes the `community.general` and
     `ansible.posix` collections. To use the same version on a control node
     with Python 3.13 or newer (Ansible Core 2.22 supports target Python
     versions through 3.15):
     ```bash
     python3 -m venv .venv
     . .venv/bin/activate
     pip install -r playbooks/roles/github-runner/files/requirements.txt
     ```
     On Ubuntu, install `python3-venv` first if needed. After changing the
     runner image, redeploy it from a control node with `make runner` before
     running the GitHub Actions workflow again.

2. **SSH Access**:
   - Ensure SSH access is configured for the target machine(s).
   - Add the private key to the `secrets/ssh-keys/` directory (e.g., `ansible-user.controller.key`).

3. **Podman**:
   - The `podman` role installs rootful Podman, Netavark, Aardvark DNS, and a
     pinned `podman-compose` in `/opt/home-lab/podman-compose`. Ubuntu requires
     the `universe` repository. The role also enables the rootful Podman API
     socket and restart service.
   - On Podman 4.9, `unless-stopped` behaves like `always`, including after
     reboot; newer Podman releases distinguish the two policies.
   - Full deployment runs this role before the services. For a tagged service
     deployment, run `make tag-podman` and `make tag-traefik` first.
   - The Compose files retain their `docker-compose.yml` names, but deployment
     uses Podman. Traefik, Portainer, and Homepage access the Podman
     Docker-compatible API through `/run/podman/podman.sock`.
   - To avoid anonymous image pull limits, set a Docker Hub username and
     read-capable personal access token in the ignored `secrets/podman/.env` on
     the Ansible control node:
     ```dotenv
     PODMAN_REGISTRY_USERNAME='your-docker-hub-username'
     PODMAN_REGISTRY_TOKEN='your-personal-access-token'
     ```
     Protect the file with `chmod 600 secrets/podman/.env`. `make setup` and
     `make tag-podman` load it and configure persistent rootful credentials for
     both `docker.io` and `docker.n8n.io` on the target. For direct
     `ansible-playbook` invocations, export both variables in the control-node
     environment. The target's `/root/.docker/config.json` contains
     base64-encoded credentials, not encrypted secrets; keep it root-only.
     With no credentials configured, pulls remain anonymous and may be limited.
     After adding or rotating credentials, run `make tag-podman` before retrying
     a service-specific deployment such as `make tag-n8n`.
     If using the self-hosted GitHub runner, redeploy it with `make runner` to
     copy this file into its control-node secrets before running workflows.

4. **Network Configuration**:
   - The Traefik role creates the external rootful Podman `traefik` network
     and requires container DNS to be enabled. The firewall role uses UFW on
     Ubuntu and firewalld's default zone on Fedora. It allows TCP ports 22,
     80, and 443; existing firewalld zone rules are retained. Configure any
     other required ports separately.
   - Homepage's `HOMEPAGE_ALLOWED_HOSTS` in its Compose file must include its
     Traefik hostname. Add any additional hostnames used to access it there.
   - On Fedora, `make setup` disables NetworkManager Wi-Fi power saving for
     the connection named by `WIFI_CONNECTION` in
     `secrets/homelab/.env`.
     The configured profile must already exist. Non-Fedora hosts are unchanged.
     Both `make setup` and `make tag-wifi-powersave`
     require this file. `make runner` copies it to the self-hosted GitHub
     runner, so redeploy the runner after adding or changing the file. The saved
     change takes effect after the connection is reactivated or the host
     reboots; the playbook does not reconnect it and interrupt SSH.

5. **Environment Variables**:
   - Add required secrets and environment variables to the `secrets/` directory
     and the individual roles' `files/secrets/` directories. The `lnm` role
     requires `CLOUDFLARE_ZONE` in the control-node environment.
   - Set `WIFI_CONNECTION` in `secrets/homelab/.env` to the existing
     NetworkManager profile name. Direct `ansible-playbook` invocations need
     this variable exported in the control-node environment. The self-hosted
     runner receives the file through `make runner`.
   - Set `CLOUDFLARE_ZONE` in `secrets/cloudflare/.env` on the control node.
     `make setup` and `make tag-*` load this file when present. For GitHub
     Actions, `make runner` copies it and the optional `secrets/podman/.env`
     to the runner, as well as the service-specific secrets, including Langfuse.
     Redeploy the runner after adding or rotating these files. The Cloudflare
     file may contain API credentials as well as the zone, so protect the runner
     and limit access to its copied secrets.
   - To add the homelab IP to the existing WARP include-mode device profile,
     set `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID` in
     `secrets/cloudflare/.env` and run `make tag-warp`. The token needs Zero
     Trust Write permission. The profile ID and address are configured in
     `playbooks/vars/cloudflare.yml`; existing split-tunnel entries are preserved.
     The profile must already be in include mode. This does not create the
     separate private-network route for the tunnel.

On SELinux-enabled hosts, service data bind mounts use shared container labels.
FileBrowser, Traefik, Portainer, and Homepage disable container SELinux labeling
because they access the user's entire home directory or the Podman API socket;
these paths must not be relabeled. Access to the rootful API socket grants
root-equivalent control of the host. cAdvisor can expose cgroup metrics, but
its Docker-specific container metadata and dashboards may not work with Podman.
Its Compose configuration intentionally does not bind-mount `/var/run`: doing
so can mask Podman's `/run/.containerenv` and prevent the container from starting.

The optional Pi-hole role only changes the resolver configuration when
`systemd-resolved` is running. If another DNS service occupies port 53, resolve
that conflict separately before deploying Pi-hole. Pi-hole and Keycloak are
excluded from the default setup; deploy them explicitly with `make tag-pihole`
or `make tag-keycloak` after Podman and Traefik are configured.

For the Grafana MCP server, create `playbooks/roles/lnm/files/secrets/.env` with a Grafana service-account token and a separate caller token:

```dotenv
GRAFANA_URL=http://grafana:3000
GRAFANA_SERVICE_ACCOUNT_TOKEN=<grafana-service-account-token>
MCP_GRAFANA_SERVER_TOKEN=<client-bearer-token>
```

For GitHub Actions, redeploy the self-hosted runner with `make runner` after
creating or rotating this file so its copy of the `lnm` secrets is updated.
The runner restart requires a fresh GitHub runner registration token.

### Flashcards

`make tag-flashcard` deploys
[french-flash-card](https://github.com/prithviraj-chaudhuri/french-flash-card)
from `ghcr.io` to `https://flashcard.prithvirajchaudhuri.com`. It needs the
database and Traefik services running, and creates the database and user named
in its `.env` if they are missing.

Create `playbooks/roles/flashcard/files/secrets/.env`:

```dotenv
FLASHCARD_VERSION=<release name, such as v1.0.2>
POSTGRES_USER=flashcards
POSTGRES_PASSWORD=<new password>
POSTGRES_DB=flashcards
DATABASE_URL=postgresql+psycopg://${POSTGRES_USER}:${POSTGRES_PASSWORD}@postgres:5432/${POSTGRES_DB}
NOTION_API_KEY=
NOTION_DATABASE_ID=
```

`POSTGRES_USER` is a dedicated user for this app, not the database admin. Use
lowercase letters, digits and underscores for it and `POSTGRES_DB`, and avoid
characters such as `@ : / ? # $` in the password. To upgrade, change
`FLASHCARD_VERSION`. Leave the Notion values empty to serve the sample cards.

For GitHub Actions, run `make runner` after creating or changing this file.

## Repository Structure

- **`playbooks/`**: Contains the main Ansible playbooks and roles.
- **`roles/`**: Contains individual roles for each service (e.g., Traefik, Portainer, Pi-hole).
- **`files/`**: Contains configuration files and Docker Compose files for services.
- **`secrets/`**: Contains sensitive files like `.env` files and SSH keys.

## Setup Instructions

### 1. Clone the Repository

Clone this repository to your local machine:

```bash
git clone https://github.com/prithviraj-chaudhuri/home-lab.git
cd home-lab
```

### 2. Configure Inventory

Edit the playbooks/hosts.yml file to define your target machines. Example:
```controllers:
  hosts:
    EQ-homelab-01:
      ansible_host: HOSTNAME
      ansible_ssh_private_key_file: PRIVATE_KEY (Optional)
```

### 3. Add Secrets
Place the required secrets in the `secrets/` directory. For example:

`secrets/.env` for environment variables.
`secrets/ssh-keys/` for SSH keys.

### 4. Setup GitHub Runner

1. **Get GitHub Runner Token**:
    - Go to your GitHub repository
    - Navigate to `Settings > Actions > Runners`
    - Click `New self-hosted runner`
    - Copy the registration token

2. **Configure Runner**:
    Create `playbooks/roles/github-runner/files/secrets/.env`:
      ```
        RUNNER_TOKEN=
        RUNNER_URL=
        RUNNER_NAME=
      ```

3. **Deploy Runner**:
    ```
    make runner
    ```

    This will deploy a self-hosted GitHub runner using the token and repository configured in the environment file.

### 5. Github Action

The repository includes a GitHub Action workflow that automatically deploys all services when changes are pushed to the main branch.

1. **Workflow Details**:
    - Triggers on push to main branch
    - Uses self-hosted runner
    - Runs Ansible playbooks to deploy services

2. **Manual Trigger**:
    - Go to `Actions` tab in repository
    - Select `Deploy Services` workflow
    - Click `Run workflow`

3. **Monitor Deployment**:
    - Check workflow status in Actions tab
    - Review logs for any errors
    - Verify services are running after completion

### 6. Verify Services
After running the playbooks, verify that the services are running:

* Homepage: https://homepage.eq-01.pi.hole

To check the Compose configuration contracts without deploying services:

```bash
ansible-playbook -i localhost, tests/compose-contract.yml
```

### Remote desktop

Install `sdl-freerdp` on the machine running Make and add the username to the
repository-root `.env` file:

```dotenv
RDP_USERNAME='your-username'
```

The file is sourced as a shell script and is ignored by Git. Run `make rdp` to
connect to `172.20.15.66:3389` at 2560x1440. FreeRDP reads credentials and
other required input from stdin.