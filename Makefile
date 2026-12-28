setup:
	set -e; set -a; if [ -f secrets/cloudflare/.env ]; then . secrets/cloudflare/.env; fi; if [ -f secrets/podman/.env ]; then . secrets/podman/.env; fi; if [ ! -f secrets/homelab/.env ]; then echo "Missing required secrets/homelab/.env." >&2; exit 1; fi; . secrets/homelab/.env; set +a; ansible-playbook playbooks/setup.yml -i playbooks/hosts.yml --skip-tags "github-runner,tunnel,cloudflare"

tag-%:
	set -e; set -a; if [ -f secrets/cloudflare/.env ]; then . secrets/cloudflare/.env; fi; if [ -f secrets/podman/.env ]; then . secrets/podman/.env; fi; if [ -f secrets/homelab/.env ]; then . secrets/homelab/.env; elif [ "$*" = "wifi-powersave" ]; then echo "Missing required secrets/homelab/.env." >&2; exit 1; fi; set +a; ansible-playbook playbooks/setup.yml -i playbooks/hosts.yml --tags "$*"

runner:
	ansible-playbook playbooks/setup.yml -i playbooks/hosts.yml --tags "github-runner"

cloudflare:
	set -a && . secrets/cloudflare/.env && set +a && ansible-playbook -i playbooks/hosts.yml playbooks/setup.yml --tags "cloudflare"

ssh-gemini:
	ssh -t ansible-user@eq01.prithvirajchaudhuri.com "sudo podman exec -it gemini-cli /bin/bash"

ssh:
	ssh ansible-user@eq01.prithvirajchaudhuri.com

.PHONY: rdp
rdp:
	@set -e; \
	if [ ! -f secrets/rdp/.env ]; then echo "Missing secrets/rdp/.env; set RDP_USERNAME in secrets/rdp/.env." >&2; exit 1; fi; \
	unset RDP_USERNAME; \
	. ./secrets/rdp/.env; \
	if [ -z "$$RDP_USERNAME" ]; then echo "Set RDP_USERNAME in secrets/rdp/.env." >&2; exit 1; fi; \
	exec sdl-freerdp /v:172.20.15.66:3389 "/u:$$RDP_USERNAME" /from-stdin:force +force-console-callbacks /size:2560x1440