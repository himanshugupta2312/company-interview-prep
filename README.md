# Company Interview Prep

A small local web app for browsing company-wise coding problems, system-design
practice, and general behavioral prompts.

## Run the app

Install Python 3.10+ and Git. Install the Python dependencies from this
repository:

```powershell
python -m pip install -r requirements.txt
```

Then start the app:

```powershell
python app.py
```

On startup, the app checks out or fast-forwards both upstream repositories, then
serves the UI at <http://127.0.0.1:8000>. Keep the terminal open while using it;
press `Ctrl+C` to stop. The app checks for new upstream questions
automatically every 24 hours while it is running. If an update fails, the app
shows or logs the error instead of presenting it as a successful refresh.

The repositories are checked out into `sources\` and remain ignored by Git.
The UI reads the current checked-out data, so refreshed questions appear on the
next search or page reload. The LeetCode source includes company coding lists; the
system-design source supplies general design prompts, not verified
company-specific questions.

For Vercel deployments, the build fetches the source repositories and bundles
the CSV and Markdown data needed by the app. Deploy again to refresh this data;
Vercel functions cannot update their deployed source files at runtime.

## Filters and data limitations

- Search by company, question text, topic, LeetCode difficulty, and the
  upstream time-window lists. Leave the company blank to browse general
  system-design and behavioral practice.
- The upstream company problem lists do not identify the job position for
  each question. The position field uses keyword-based relevance matching
  against question titles and topics for specialized roles; broad software
  engineering titles keep the full company list. This is an estimate, not
  verified role-specific interview history. General behavioral prompts remain
  included for every position.
- The upstream sources do not provide a behavioral interview dataset. The app
  includes a small set of general, original practice prompts, not
  company-specific questions. A public behavioral-question repository is
  linked in the UI as a reference, but its content is not copied into this
  project because a reuse license was not found.
- Upstream coding questions may be dated or incomplete. Refreshing the sources
  checks for changes in those repositories; it cannot guarantee that any
  interview report is exhaustive or current.

## Prep path

The app has two tabs:

- **Questions** - with a company selected, questions are ranked by upstream
  frequency (recent windows weighted higher). Each card shows how many companies
  ask it and whether it is in the 30-day list.
- **Prep path** - builds a short plan from level, weeks and hours per week,
  optionally limited to one or more coding topics (default: all). With a company
  it is picked from that company's list (questions many companies ask are
  preferred over one-off hard problems); without one it is a general path from
  questions many companies ask. A pattern-coverage rule keeps core topics
  represented, senior and staff levels shift time toward system design and
  behavioral prep, and progress checkboxes are saved in the browser only. See
  `insights.py`.

## Automatic updates

`.github/workflows/update-questions.yml` runs daily (and on demand from the Actions
tab). If either upstream repository has new commits, it checks that the data still
parses with healthy counts, then commits the new versions to
`source-versions.json`. That push makes Vercel redeploy with the new questions.
If the counts drop sharply, the run fails and nothing is published. Behavioral
prompts are written in `app.py`, so they only change when you edit them.

## Refresh sources from the command line

```powershell
python scripts\fetch_sources.py
```

## Run tests

```powershell
python -m unittest discover -s tests -v
```

## Layout

- `app.py` - local web server, data parsing, filtering, and refresh endpoint.
- `insights.py` - frequency ranking and prep-path generator.
- `requirements.txt` - Python dependencies for the app and its deployment.
- `pyproject.toml` - Vercel build hook that fetches upstream source data.
- `web\` - responsive browser UI.
- `scripts\fetch_sources.py` - shallow-clones or fast-forwards upstream data.
- `tests\` - source-fetcher and question filtering tests.
- `sources\` - ignored local upstream checkouts, created on first run.

Fetched files remain subject to their respective upstream authors' copyright,
license, and usage terms. Review each source repository's current terms before
redistributing fetched material.

## Upstream sources

- [liquidslr/leetcode-company-wise-problems](https://github.com/liquidslr/leetcode-company-wise-problems)
- [liquidslr/system-design-notes](https://github.com/liquidslr/system-design-notes)
- [gregorojstersek/behavioral-interview-list-of-questions](https://github.com/gregorojstersek/behavioral-interview-list-of-questions) - reference only; not imported.
