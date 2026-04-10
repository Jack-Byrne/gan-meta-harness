# Security

## API keys and environment files

- **Never commit** `.env` files, API keys, or session exports that may contain secrets.
- This repository lists `.env` in `.gitignore`. Before pushing, run `git check-ignore -v .env` and `git status` to confirm secrets are not tracked.
- If a key was ever committed, pasted in an issue, or shared: **revoke it** in the [Anthropic console](https://console.anthropic.com/) and create a new key.

## Session message exports

Saved SDK message JSON can include **prompts, file paths, tool output, and occasionally echoed credentials**. Treat exports as **sensitive data**. Do not commit raw exports to public repositories without redaction.

## Tooling assumptions

Meta-harness runs the Claude Agent SDK with tools such as **Read**, **Edit**, **Glob**, and **Bash**. **Bash is a full shell** for the user and working directory the SDK uses—this project does not sandbox commands. Use only on **trusted** harness checkouts (e.g. a git branch or worktree), and review `permission_mode` and SDK documentation before automation.

## Reporting

For vulnerabilities in **this repository’s code**, open a private security advisory or contact the maintainers as your hosting platform allows.
