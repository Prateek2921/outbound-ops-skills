# Security Policy

## What these skills do

All ten skills run locally. They read the files you point them at and write reports to the folder you name.

- **No telemetry.**
- **No outbound network calls**, except the deliverability skill when you explicitly pass `--dns`. That performs DNS TXT lookups for SPF, DMARC and DKIM only.
- **No credentials.** No skill reads environment variables, API keys, cookies or tokens.
- **No writes outside `--outdir`** and the temporary files your agent creates to hold scripts.

## Reporting a vulnerability

Please do not open a public issue for a security problem.

Use GitHub's **Report a vulnerability** button under the Security tab, or contact the maintainer through the profile on GitHub. Include:

- the skill and script
- the version or commit
- a minimal input that reproduces it
- what an attacker could do

You can expect an acknowledgement within a few days. If the issue is confirmed, a fix and a release note will follow, and you will be credited unless you ask otherwise.

## Scope

In scope:

- a script that reads or writes outside its documented `--outdir`
- a script that makes an undocumented network call
- code execution from a crafted CSV, JSON or email body
- a dependency introduced that breaks the stdlib-only rule

Out of scope:

- findings that require the user to run untrusted code they supplied themselves
- missing SPF/DKIM/DMARC records on the user's own domain
- the risk that a lead list is non-compliant; the compliance skill reports gaps, it does not prevent them

## Supported versions

The latest release on `main` is supported. Fixes are not backported to older tags unless the issue is severe.
