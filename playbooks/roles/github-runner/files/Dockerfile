FROM docker.io/library/ubuntu:24.04

# Set working directory
WORKDIR /actions-runner

# Configure SSH to accept new host keys
RUN mkdir -p /root/.ssh && \
    echo "StrictHostKeyChecking=accept-new" >> /root/.ssh/config

# Install dependencies
RUN apt update -y && apt upgrade -y && apt install -y \
    curl jq libicu-dev python3 python3-venv openssh-client make

COPY requirements.txt /tmp/ansible-requirements.txt
RUN python3 -m venv /opt/ansible && \
    /opt/ansible/bin/pip install --no-cache-dir -r /tmp/ansible-requirements.txt
ENV PATH="/opt/ansible/bin:${PATH}"

# Download and extract the GitHub Actions runner
RUN case "$(uname -m)" in \
      x86_64) runner_arch=x64 ;; \
      aarch64) runner_arch=arm64 ;; \
      *) echo "Unsupported runner architecture: $(uname -m)" >&2; exit 1 ;; \
    esac \
    && curl -fsSL -o actions-runner.tar.gz \
    "https://github.com/actions/runner/releases/download/v2.334.0/actions-runner-linux-${runner_arch}-2.334.0.tar.gz" \
    && tar xzf actions-runner.tar.gz \
    && rm actions-runner.tar.gz

# Set environment variable to allow running as root
ENV RUNNER_ALLOW_RUNASROOT=true

# Install runner dependencies
RUN ./bin/installdependencies.sh

WORKDIR /home/github-runner

# Add entrypoint script
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

# Set the entrypoint to start the runner
ENTRYPOINT ["/entrypoint.sh"]