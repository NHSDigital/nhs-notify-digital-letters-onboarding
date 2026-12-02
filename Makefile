.PHONY: config githooks-config githooks-run

config:
	MISE_OVERRIDE_TOOL_VERSIONS_FILENAMES=none mise --locked install
	$(MAKE) githooks-config

githooks-config:
	MISE_OVERRIDE_TOOL_VERSIONS_FILENAMES=none mise exec -- prek install --force --config scripts/config/pre-commit.yaml --install-hooks

githooks-run:
	MISE_OVERRIDE_TOOL_VERSIONS_FILENAMES=none mise exec -- prek run --config scripts/config/pre-commit.yaml --all-files
