# The hackathon version

This folder keeps the Streamlit app Block Scout was built as at the Claude Community x Tavily Build Day in
Seattle, with its screenshot and demo-video tools. The submitted version is the git tag
[`hackathon-submission`](https://github.com/OzanSevindir/block-scout/tree/hackathon-submission); this copy runs
on today's engine at the repo root, so its numbers follow the engine's current rules.

The rebuilt product is the web app in `web/` and the live API in `api/` (see the main README). Nothing in this
folder is used by them, and it is not maintained.

```bash
pip install -r legacy/requirements.txt
cd legacy
streamlit run app.py          # demo mode replays the newest saved run in runs/, with no API calls
```

- `app.py`: the Streamlit app ("Open a business" and "Run your business").
- `tools/shoot.py`: screenshots of the app with Playwright.
- `tools/make_video.py` and `tools/video_script.yaml`: the narrated demo video.
- `.streamlit/config.toml`: the app's dark theme (read from the folder you run it in).
- `screenshots/`: the app as it was shown at the hackathon.
