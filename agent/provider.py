"""Minimal OpenAI-compatible multimodal chat transport; no SDK dependency."""
import base64
import json
import os
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlparse

def image_part(path):
    p=Path(path)
    data=p.read_bytes()
    if len(data)>12*1024*1024:
        raise ValueError("Image exceeds 12 MiB")
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        mime="image/png"
    elif data.startswith(b"\xff\xd8\xff"):
        mime="image/jpeg"
    else:
        raise ValueError("Use PNG or JPEG references")
    return {"type":"image_url","image_url":{"url":"data:"+mime+";base64,"+
             base64.b64encode(data).decode("ascii")}}

class ChatProvider:
    """Endpoint must implement chat completions with image inputs and JSON output."""
    def __init__(self,model,endpoint=None,key=None,timeout=120):
        self.model=model
        self.endpoint=(endpoint or os.environ.get("BLENDER_AGENT_ENDPOINT",
                      "https://api.openai.com/v1/chat/completions"))
        parsed=urlparse(self.endpoint)
        if parsed.scheme!="https" and not (parsed.scheme=="http" and parsed.hostname in ("localhost","127.0.0.1","::1")):
            raise ValueError("Use HTTPS or a loopback endpoint")
        if not model:
            raise ValueError("Specify a compatible multimodal model")
        self.key=key if key is not None else os.environ.get("BLENDER_AGENT_API_KEY")
        self.timeout=timeout
    def complete(self,system,prompt,images=()):
        parts=[{"type":"text","text":prompt}]
        for label,path in images:
            parts.append({"type":"text","text":label})
            parts.append(image_part(path))
        body={"model":self.model,"messages":[{"role":"system","content":system},
               {"role":"user","content":parts}],"response_format":{"type":"json_object"}}
        headers={"Content-Type":"application/json"}
        if self.key: headers["Authorization"]="Bearer "+self.key
        request=Request(self.endpoint,data=json.dumps(body).encode(),headers=headers,method="POST")
        with urlopen(request,timeout=self.timeout) as response:
            data=json.loads(response.read(8*1024*1024))
        message=data["choices"][0]["message"]
        if message.get("refusal"):
            raise RuntimeError("Model refused the request")
        answer=json.loads(message["content"])
        if not isinstance(answer,dict):
            raise ValueError("Provider response must be a JSON object")
        return answer
