"""
Start the CascadeBreaker A2A pipeline server + optional ngrok tunnel.
Run: python a2a/start_a2a.py

After starting, register each agent URL in Prompt Opinion:
  Configuration → A2A Agents → Add Agent
  URL: https://<ngrok-url>/<agent-name>
  Agents: detective, validator, planner, narrator, pipeline
"""
import sys
import os
import threading
import time
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv
load_dotenv()

PORT = int(os.getenv("A2A_PORT", "8001"))


def start_server():
    import uvicorn
    from a2a.pipeline_server import app
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=PORT,
        forwarded_allow_ips="*",
        log_level="warning",
    )


def main():
    print(f"\n{'=' * 60}")
    print("  CascadeBreaker A2A Pipeline Server")
    print(f"{'=' * 60}\n")

    # Start server in background thread
    t = threading.Thread(target=start_server, daemon=True)
    t.start()
    time.sleep(2)

    # Try ngrok
    ngrok_token = os.getenv("NGROK_AUTHTOKEN", "")
    public_url = None

    if ngrok_token:
        try:
            from pyngrok import ngrok, conf
            conf.get_default().auth_token = ngrok_token
            tunnel = ngrok.connect(PORT, "http")
            public_url = tunnel.public_url
        except Exception as e:
            print(f"  [ngrok] Could not open tunnel: {e}")
            print(f"  [ngrok] Server running locally on http://localhost:{PORT}")
    else:
        print(f"  [ngrok] No NGROK_AUTHTOKEN — running locally only")

    base = public_url or f"http://localhost:{PORT}"

    print(f"\n  A2A Server running at: {base}")
    print(f"\n  Register these URLs in Prompt Opinion -> Configuration -> A2A Agents:\n")

    agents = ["detective", "validator", "planner", "narrator", "pipeline"]
    for agent in agents:
        print(f"  Name: CascadeBreaker {agent.title()}")
        print(f"  URL:  {base}/{agent}")
        print()

    print(f"  Health check: {base}/health")
    print(f"\n  Press Ctrl+C to stop.\n")
    print("=" * 60)

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n  Shutting down...")
        if public_url:
            try:
                from pyngrok import ngrok
                ngrok.kill()
            except Exception:
                pass


if __name__ == "__main__":
    main()
