# dotenv-contract

Check that a local environment file declares the same variable names as its
template. Use it before starting an app or during a CI check. Reports contain
variable names only.

Use Python 3.11 or newer. There are no third-party runtime dependencies.
Install from the checkout with `python -m pip install .`, preferably in a
virtual environment. Then run `dotenv-contract .env.example .env` from the
directory containing the files you want to compare.

To run without installing, use the module from this checkout:

```sh
python -m dotenv_contract .env.example .env
python -m unittest -v
```

The command prints JSON with sorted `missing` and `unexpected` lists. It
exits with 0 for a match, 1 for drift, and 2 for invalid input or an unreadable
file. A blank value still counts as a declaration.

Strict matching is the default. Use `--optional KEY` for a key declared in
the template that may be absent locally. Repeat the flag for each optional key.
Use `--allow-extra` to permit local overrides that aren't in the template.
Missing required keys still cause exit status 1.

```sh
python -m dotenv_contract .env.example .env --optional API_TOKEN --allow-extra
```

Both files use UTF-8 and one assignment per line. Comments, blank lines,
and an optional `export` prefix are supported. Duplicate keys are rejected.
A value that starts with a single or double quote must close on the same
line. Only whitespace or a `#` comment may follow the closing quote.
Malformed quoted values are rejected before any keys are reported.
Values are never printed, expanded, or executed.

When a deployment or CI job injects variables into the process, run
`dotenv-contract .env.example --process-env` without an environment file.
It checks for required template keys, honors `--optional`, and ignores
unrelated environment variables. An empty value counts as present.
Name matching follows the operating system's environment rules.

Built with OpenAI Codex assistance.
