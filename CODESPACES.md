# Run CampusCompass in GitHub Codespaces

Anyone with a free GitHub account can open the full project in the browser, read the code and run it. Nothing is installed on your computer.

1. On the repository page, click **Code → Codespaces → Create codespace on main** (or the "Open in GitHub Codespaces" badge in the README).
2. Wait 2-3 minutes the first time while it installs Python and Node packages.
3. The website opens by itself in a preview tab (port 3000). If it doesn't, open the **PORTS** tab and click the globe next to **3000**.
4. The Python API status page is on port **8000**.

**AI mode (optional, free):** add a Gemini key from https://aistudio.google.com/apikey as a Codespaces secret named `GEMINI_API_KEY` (github.com → Settings → Codespaces → Secrets, give it access to this repository), then restart the codespace. Without a key, it runs in free source-backed mode.

**Useful commands** (in the codespace terminal):

```bash
bash .devcontainer/start.sh                 # restart both servers
tail -f /tmp/campuscompass-api.log          # Python API log
tail -f /tmp/campuscompass-web.log          # website log
cd python-api && python -m unittest discover -s tests   # run the tests
```

**Sharing a running codespace:** in the PORTS tab, right-click port 3000 → Port Visibility → Public. The link works only while the codespace is running (it stops after about 30 minutes idle). For a link that always works, use the deployed site (see DEPLOY.md).

Free GitHub accounts include a monthly Codespaces allowance (core-hours and storage); stop or delete codespaces you aren't using.
