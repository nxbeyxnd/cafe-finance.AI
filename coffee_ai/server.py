"""В Compose сервер слушает HTTP, локально работает через stdio."""
import os

from .mcp.server import server
from .seed import seed


if __name__ == "__main__":
    seed()
    if os.getenv("MCP_HOST"):
        server.run(transport="streamable-http")
    else:
        server.run()
