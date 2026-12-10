# Deploy CampusCompass for free (public link)

The site stays exactly as it is: the **Next.js UI on Vercel** and the **Python FastAPI engine on Render**. Both have free plans, need no credit card for this setup, and redeploy automatically on every push to `main`.

```
Browser ──> Vercel (Next.js UI, /api/chat) ──> Render (python-api, all AI/RAG) ──> Gemini (free key)
```

## 1. Python API on Render (about 5 minutes)

1. Go to https://dashboard.render.com and sign up with **GitHub**.
2. Click **New → Blueprint**, pick the `CampusCompass-AI` repository, and click **Apply**. Render reads `render.yaml`.
3. When it asks for `GEMINI_API_KEY`, paste your free key from https://aistudio.google.com/apikey.
4. Wait for the deploy to show **Live**. Copy the service URL, for example `https://campuscompass-api.onrender.com`. Open it: the status page should say **AI + RAG ready**.
5. Open the service → **Environment** → copy the value of `CAMPUSCOMPASS_API_TOKEN` (Render generated it).

## 2. Website on Vercel (about 3 minutes)

1. Go to https://vercel.com/signup and sign up with **GitHub** (Hobby plan).
2. Click **Add New → Project**, import `CampusCompass-AI`.
3. Set **Root Directory** to `campuscompass-nextjs` (Framework: Next.js is detected).
4. Under **Environment Variables** add:
   - `PYTHON_API_URL` = your Render URL from step 1.4
   - `PYTHON_API_TOKEN` = the token from step 1.5
5. Click **Deploy**. Your public link is shown at the end, for example `https://campuscompass-ai.vercel.app`. Share that one.

## Good to know

- **First visit after a quiet period takes about a minute.** Render's free plan sleeps after 15 minutes without traffic. The site shows "Waking server (up to 1 min)" and then works normally. Open the link yourself a minute before a demo.
- **Your Gemini key is safe.** It lives only in Render's environment settings. The token stops strangers from calling the Python API directly; the site's rate limit (45 questions per 10 minutes per visitor) still applies.
- **Updating:** push to `main` and both sites redeploy by themselves.
- **Instant temporary link from your own PC** (no accounts): run the demo locally, then in a new terminal `winget install Cloudflare.cloudflared` and `cloudflared tunnel --url http://localhost:3000`. It prints a `https://...trycloudflare.com` link that works only while your PC and that window stay on.
