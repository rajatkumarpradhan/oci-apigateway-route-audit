.PHONY: test audit fmt tf-init tf-test check

test:
	python3 -m unittest discover -s tests -t . -v

audit:
	python3 -m gatewayaudit.cli samples/spec-clean.json
	python3 -m gatewayaudit.cli samples/spec-broken.json || true

fmt:
	cd terraform && terraform fmt -check -recursive .

tf-init:
	cd terraform && terraform init -backend=false -input=false

tf-test: tf-init
	cd terraform && terraform test

check: test audit tf-test
