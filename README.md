# LaunchCheck

Catch common static website mistakes before shipping. LaunchCheck is an offline, dependency-free Python CLI for freelancers, students, and frontend developers.

```sh
python3 launchcheck.py ./dist
python3 launchcheck.py ./dist --strict
python3 launchcheck.py ./dist --json
```

Requires Python 3.10+. No API keys, installation, or network calls. Pass the directory that will be the root of your deployed site (for example, `dist`, `public`, or `out`).

## What it checks

- Missing page titles, document language and viewport metadata
- Images without alt attributes (empty alt is allowed for decorative images)
- Duplicate element IDs
- Broken local links, assets and ID-based anchors
- References that resolve outside the site directory

Example:

```text
index.html:5 [MISSING_ALT] Image needs alt text (alt="" for decorative images).
index.html:8 [BROKEN_LOCAL_LINK] Local target not found: 'contact.html'.
Checked 1 page(s). 2 finding(s).
```

Use `--json` for tooling and `--strict` for a CI gate. Exit status 0 means the scan completed (findings may exist unless strict mode is enabled), 1 means findings in strict mode, and 2 means the scan could not start.

## Development

```sh
python3 -m unittest discover -s tests -v
```

## Limitations

This is an initial static-file checker, not a full accessibility, SEO, performance, or security audit. It does not execute JavaScript, fetch external URLs, check CSS URLs or `srcset`, understand server rewrites or deployment subpaths, or assess alt-text quality. Pages using `<base href>` receive a notice and skip local URL checks. Anchors based on legacy `name` attributes and browser text fragments are not supported. Review findings manually before changing a site.

## Contributing

Bug reports, reproducible fixtures, and tested improvements are welcome. Include a minimal example when reporting an incorrect finding. This project was developed with AI assistance.

## License

MIT.
