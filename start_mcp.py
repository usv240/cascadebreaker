"""
Start the CascadeBreaker MCP server and open an ngrok tunnel.
Prints the public URL to register in Prompt Opinion.

Usage:
    python start_mcp.py

Requires NGROK_AUTHTOKEN in .env (free account at ngrok.com).
"""
import os
import sys
import threading
import time

from dotenv import load_dotenv

load_dotenv()

PORT = int(os.getenv("MCP_PORT", "8000"))
NGROK_TOKEN = os.getenv("NGROK_AUTHTOKEN", "")


def start_uvicorn():
    import uvicorn
    from mcp_server import create_app_with_sharp_middleware
    app = create_app_with_sharp_middleware()
    uvicorn.run(app, host="0.0.0.0", port=PORT, log_level="warning", forwarded_allow_ips="*")


def main():
    print("=" * 60)
    print("  CascadeBreaker MCP Server + ngrok launcher")
    print("=" * 60)

    # Start uvicorn in background thread
    t = threading.Thread(target=start_uvicorn, daemon=True)
    t.start()
    time.sleep(2)  # Give uvicorn a moment to bind

    print(f"\n[1/2] MCP server running on http://localhost:{PORT}/mcp")

    if not NGROK_TOKEN:
        print("\n[WARNING] NGROK_AUTHTOKEN not set in .env")
        print("  1. Create a free account at https://ngrok.com")
        print("  2. Copy your authtoken from https://dashboard.ngrok.com/get-started/your-authtoken")
        print(f"  3. Add to .env:  NGROK_AUTHTOKEN=your_token_here")
        print("\nRunning without ngrok — server is LOCAL ONLY (not reachable by Prompt Opinion).")
        print(f"\nLocal URL (for testing):  http://localhost:{PORT}/mcp")
        print("\nPress Ctrl+C to stop.")
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            pass
        return

    # Set authtoken and open tunnel
    from pyngrok import ngrok, conf
    conf.get_default().auth_token = NGROK_TOKEN

    print("[2/2] Opening ngrok tunnel...")
    tunnel = ngrok.connect(PORT, "http")
    public_url = tunnel.public_url

    # ngrok gives http:// — upgrade to https:// for MCP endpoint
    if public_url.startswith("http://"):
        public_url = "https://" + public_url[7:]

    mcp_url = f"{public_url}/mcp"

    print("\n" + "=" * 60)
    print("  READY — Register this URL in Prompt Opinion:")
    print("=" * 60)
    print(f"\n  MCP URL:  {mcp_url}")
    print(f"\n  Steps:")
    print(f"  1. Go to Prompt Opinion → Workspace Hub → MCP Servers")
    print(f"  2. Click 'Add MCP Server'")
    print(f"  3. Name: CascadeBreaker")
    print(f"  4. URL:  {mcp_url}")
    print(f"  5. Type: Streamable HTTP")
    print(f"  6. Enable 'Pass FHIR context' checkbox")
    print(f"  7. Click Test → Save")
    print(f"\n  Keep this window open while testing in Prompt Opinion.")
    print("=" * 60 + "\n")

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nShutting down...")
        ngrok.disconnect(tunnel.public_url)


if __name__ == "__main__":
    main()
