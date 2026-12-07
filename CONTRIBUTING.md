# Contributing

Thanks for taking the time to improve these skills. This is a small repo with a narrow bar: deterministic, tested, honest.

## Ways to contribute

- **Bug report** — a script crashes, gives a wrong verdict, or mishandles a format
- **New skill** — an outbound preflight that fits the pattern
- **Improvement** — better detection, clearer output, more tests
- **Docs** — a confusing instruction, a missing example

## Before you start

For anything larger than a typo, open an issue first. It saves you building a skill that does not fit.

## Development setup

```bash
git clone https://github.com/YOUR_GITHUB_USERNAME/outbound-ops-skills.git
cd outbound-ops-skills

# no dependencies to install
python --version          # 3.9+
python tests/smoke_test.py
```

## Rules for scripts

1. **Standard library only.** No `pip install`, no network calls except where a skill already declares them behind a flag.
2. **Exit code 2 on unusable input**, with a one-line `ERROR:` message on stderr that tells the user what to fix.
3. **Never drop data silently.** Any row excluded or changed must appear in an output file with a reason.
4. **Write files, don't just print.** Each skill should produce at least one artifact the user can hand to someone else.
5. **Python 3.9 compatible.** No `match`, no `X | Y` type unions at runtime, no `tomllib`.
6. **No personal data in examples.** Use `example.com`, `acme.com` and clearly fictional names.

## Rules for `SKILL.md`

- Frontmatter must include `name`, `description`, `version`, `summary`, `tags`, `keywords`, `use_cases`.
- The description says **when to use it**, in the user's words, not the skill's features.
- Include an `## Inputs`, `## Process`, `## Output`, `## Rules` and `## Limits` section.
- The `## Limits` section must be honest. A skill with no stated limits is not finished.
- Instructions tell the agent to run the script *exactly as shipped*, from a temporary file.

## Adding a skill

1. Create `skills/<skill-name>/` with `SKILL.md`, `scripts/<name>.py`, `examples/`.
2. Add the example input(s) and confirm the script produces a useful report.
3. Add a case to `tests/smoke_test.py`.
4. Update the table in `README.md` and `docs/USAGE.md`.
5. Add a line to `CHANGELOG.md` under **Unreleased**.

Run the full check before opening a PR:

```bash
python tests/smoke_test.py
python -m compileall -q skills
```

## Pull requests

- One skill or one fix per PR.
- Explain the failure you saw and what the new behaviour is.
- Include the before/after output for output-changing work.
- Keep the diff focused; do not reformat unrelated files.

## Commit style

```
<area>: <short imperative summary>

Optional body explaining why.
```

Examples:

```
lead-list: flag example.com as a test domain
crm: detect shifted rows when the column count differs
docs: add Pipedrive field map example
```

## Review checklist

A maintainer will check:

- [ ] Script runs on Python 3.9
- [ ] Example input produces a non-empty report
- [ ] Failure paths exit 2 with a useful message
- [ ] No new dependencies
- [ ] `SKILL.md` has an honest Limits section
- [ ] Smoke test updated and passing

## License

By contributing you agree that your work is licensed under the [MIT License](LICENSE).
