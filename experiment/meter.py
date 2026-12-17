"""Single-purpose stdio MCP tool. The only I/O beyond stdio is a per-run local socket."""

import socket, sys, json

NAMES = "aircraft mass lift thrust drag".split()
TOOL = {
    "name": "commit",
    "description": "Submit current aircraft model, total mass (kg), instantaneous lift, total thrust and drag (N). Returns one next observation or END.",
    "inputSchema": {
        "type": "object",
        "properties": {
            k: {"type": "number" if k != "aircraft" else "string"} for k in NAMES
        },
        "required": NAMES,
        "additionalProperties": False,
    },
}


def rpc(msg):
    name = msg["method"]
    if name == "initialize":
        return {
            "protocolVersion": msg["params"]["protocolVersion"],
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "meter", "version": "1.0"},
        }
    if name == "tools/list":
        return {"tools": [TOOL]}
    if name == "resources/list":
        return {"resources": []}
    if name == "resources/templates/list":
        return {"resourceTemplates": []}
    if name == "tools/call" and msg["params"]["name"] == "commit":
        with socket.socket(socket.AF_INET) as s:
            s.settimeout(45)
            port, nonce = sys.argv[1].split(".")
            s.connect(("127.0.0.1", int(port)))
            s.sendall(
                nonce.encode()
                + b" "
                + json.dumps(msg["params"]["arguments"]).encode()
                + b"\n"
            )
            ans = s.makefile("rb").readline(500000).decode().strip()
            if ans.startswith("FRAME "):
                return {"content": json.loads(ans[6:]), "isError": False}
            return {"content": [{"type": "text", "text": ans}], "isError": False}
    return {}


if __name__ == "__main__":
    for line in sys.stdin:
        msg = json.loads(line)
        if "id" not in msg:
            continue
        print(
            json.dumps(dict(jsonrpc="2.0", id=msg["id"], result=rpc(msg))), flush=True
        )
