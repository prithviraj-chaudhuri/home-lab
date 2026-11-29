setup:
	set -e; set -a; if [ -f secrets/cloudflare/.env ]; then . secrets/cloudflare/.env; fi; if [ -f secrets/podman/.env ]; then . secrets/podman/.env; fi; set +a; ansible-playbook playbooks/setup.yml -i playbooks/hosts.yml --skip-tags "github-runner,tunnel,cloudflare"

tag-%:
	set -e; set -a; if [ -f secrets/cloudflare/.env ]; then . secrets/cloudflare/.env; fi; if [ -f secrets/podman/.env ]; then . secrets/podman/.env; fi; set +a; ansible-playbook playbooks/setup.yml -i playbooks/hosts.yml --tags "$*"

runner:
	ansible-playbook playbooks/setup.yml -i playbooks/hosts.yml --tags "github-runner"

cloudflare:
	set -a && . secrets/cloudflare/.env && set +a && ansible-playbook -i playbooks/hosts.yml playbooks/setup.yml --tags "cloudflare"

ssh-gemini:
	ssh -t ansible-user@eq01.prithvirajchaudhuri.com "sudo podman exec -it gemini-cli /bin/bash"

ssh:
	ssh ansible-user@eq01.prithvirajchaudhuri.com