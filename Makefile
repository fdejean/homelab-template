.PHONY: check render

# Local checks for a fresh template checkout. Use private deploy credentials only when deploying.
check: render
	tofu fmt -check -recursive tofu
	cd ansible && ansible-playbook -i inventory/example.yml playbooks/site.yml --syntax-check

render:
	kubectl kustomize kubernetes/infrastructure/controllers >/dev/null
	kubectl kustomize kubernetes/infrastructure/configs >/dev/null
	kubectl kustomize kubernetes/apps >/dev/null
	kubectl kustomize examples/private-workloads >/dev/null
	kubectl kustomize modules/power/wake-controller >/dev/null
	kubectl kustomize modules/power/meter >/dev/null
