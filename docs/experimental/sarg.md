# Stateful Agentic Relay Gateway (SARG)

SARG is a hybrid proxy/relay system designed to solve connection instability, network timeouts, and sleep-mode disconnects when connecting a secure web frontend like **Janitor AI (HTTPS)** to a local model proxy server like **Intense RP Next** via a VPN (e.g., Tailscale).

---

## The Problem & The SARG Solution

1. **Browser Mixed Content Restrictions**: Browsers running HTTPS sites (like `janitorai.com`) block requests to plain HTTP endpoints (like your Tailscale IP `http://100.x.y.z:7777`) due to mixed content blocking.
2. **Mac Sleep Modes & TCP Drops**: When your computer sleeps or you switch Wi-Fi networks, active inbound TCP sockets drop. If the browser requests the API while the path is cold, the connection fails.

**SARG solves this** by splitting your setup into two pieces:
- **Cloud Edge Relay**: An always-on public HTTPS server (VPS/Cloud) that accepts requests from Janitor AI and forwards them. If your local machine goes offline or is sleeping, it falls back to a Gemini 3.5 Flash agent via the **Google Antigravity SDK** to complete the generation, preventing chat failure.
- **Local Client**: Runs on your local Mac/PC, establishing an *outbound* WebSocket connection to the Cloud Edge. Outbound connections easily bypass firewalls and automatically re-establish themselves after sleep mode.

---

## Getting Started

### 1. Install Dependencies Locally
Ensure you have the required dependencies installed in your Python environment:
```bash
# Activate your virtual environment and install dependencies
source venv/bin/activate
pip install -r SARG/requirements.txt
```

### 2. Deploy the Cloud Edge Server
You need to deploy `edge_server.py` to a cloud server (VPS, Railway, Render, etc.) so it has a public HTTPS URL.

#### Option A: Deploying on a VPS (Ubuntu/Debian)
1. Copy `edge_server.py` and `requirements.txt` to your VPS.
2. Set your environment variables:
   ```bash
   export GEMINI_API_KEY="your-google-ai-studio-key"
   export PORT=8080
   ```
3. Install dependencies and run the server:
   ```bash
   pip3 install -r requirements.txt
   python3 edge_server.py
   ```
4. Set up Caddy or Nginx to proxy HTTPS to port 8080 (Railway/Render handle HTTPS automatically).

#### Option B: Deploying on Railway / Render / Koyeb
1. Create a new service pointing to your GitHub repository or upload the files directly.
2. Set the build command to `pip install -r SARG/requirements.txt` and the start command to `python SARG/edge_server.py`.
3. Set the Environment Variable:
   - `GEMINI_API_KEY`: Get one from [Google AI Studio](https://aistudio.google.com/app/api-keys).
   - `PORT`: `8080` (or whatever the platform defaults to).

---

### 3. Run SARG Local Client
Once your cloud server is running, start the local client on your Mac/PC to connect the tunnel:

```bash
source venv/bin/activate
python SARG/local_client.py --edge-ws wss://your-edge-domain.com/ws/tunnel --local-api http://127.0.0.1:7777
```

- Change `wss://your-edge-domain.com` to your deployed cloud domain (use `ws://` if testing locally).
- If your Intense RP Next server runs on a different port, change `http://127.0.0.1:7777` accordingly.

---

### 4. Connect Janitor AI
1. Open your chat settings on **Janitor AI**.
2. Set **API Type** to `OpenAI`.
3. Set the **Reverse Proxy / OpenAI URL** to your Cloud Edge Server URL:
   ```
   https://your-edge-domain.com/v1
   ```
4. Click **Check API Connection**.
5. Save settings and start chatting!

---

## How Agentic Fallback Works
When a request arrives at the Cloud Edge Server, it checks if a local client is connected. 

- **Local Client Connected**: The request is routed to your Mac, processed by Intense RP Next, and streamed back to Janitor AI.
- **Local Client Offline (PC Sleeping/Shut down)**: The server spins up a Google Antigravity Agent using the Gemini 3.5 Flash model and your `GEMINI_API_KEY` to fulfill the request. The response streams back to Janitor AI as standard OpenAI SSE chunks, keeping your session active and responsive.


---

