"""
Minimal OpenAI-compatible chat server for local Qwen (transformers + CUDA).

Usage (orap env with CUDA torch):
  python scripts/serve_qwen_openai.py --model Qwen/Qwen2.5-7B-Instruct --port 8000
"""

from __future__ import annotations

import argparse
import time
from typing import Any

import torch
import uvicorn
from fastapi import FastAPI
from pydantic import BaseModel, Field
from transformers import AutoModelForCausalLM, AutoTokenizer


class Message(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    model: str | None = None
    messages: list[Message]
    temperature: float = 0.2
    max_tokens: int = 1024


def build_app(model_id: str, dtype: str = "bfloat16") -> tuple[FastAPI, str]:
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA not available — refuse CPU-only silent fallback for this experiment.")

    print(f"Loading {model_id} on {torch.cuda.get_device_name(0)} ...")
    tokenizer = AutoTokenizer.from_pretrained(model_id, trust_remote_code=True)
    torch_dtype = torch.bfloat16 if dtype == "bfloat16" else torch.float16
    model = AutoModelForCausalLM.from_pretrained(
        model_id,
        torch_dtype=torch_dtype,
        device_map="auto",
        trust_remote_code=True,
    )
    model.eval()
    loaded_name = model_id
    print("Model ready.")

    app = FastAPI(title="Local Qwen OpenAI-compatible server")

    @app.get("/health")
    def health() -> dict[str, Any]:
        return {
            "ok": True,
            "model": loaded_name,
            "cuda": True,
            "device": torch.cuda.get_device_name(0),
            "vram_gb": round(torch.cuda.get_device_properties(0).total_memory / 1024**3, 1),
        }

    @app.get("/v1/models")
    def list_models() -> dict[str, Any]:
        return {"object": "list", "data": [{"id": loaded_name, "object": "model"}]}

    @app.post("/v1/chat/completions")
    def chat(req: ChatRequest) -> dict[str, Any]:
        messages = [{"role": m.role, "content": m.content} for m in req.messages]
        prompt = tokenizer.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True
        )
        inputs = tokenizer(prompt, return_tensors="pt").to(model.device)
        gen_kwargs: dict[str, Any] = {
            "max_new_tokens": req.max_tokens,
            "do_sample": req.temperature > 0,
            "pad_token_id": tokenizer.eos_token_id,
        }
        if req.temperature > 0:
            gen_kwargs["temperature"] = max(req.temperature, 1e-5)
            gen_kwargs["top_p"] = 0.9
        t0 = time.perf_counter()
        with torch.inference_mode():
            out = model.generate(**inputs, **gen_kwargs)
        text = tokenizer.decode(out[0][inputs["input_ids"].shape[-1] :], skip_special_tokens=True)
        latency_ms = (time.perf_counter() - t0) * 1000
        return {
            "id": f"chatcmpl-local-{int(time.time())}",
            "object": "chat.completion",
            "created": int(time.time()),
            "model": loaded_name,
            "choices": [
                {
                    "index": 0,
                    "message": {"role": "assistant", "content": text},
                    "finish_reason": "stop",
                }
            ],
            "usage": {
                "prompt_tokens": int(inputs["input_ids"].shape[-1]),
                "completion_tokens": int(out.shape[-1] - inputs["input_ids"].shape[-1]),
                "total_tokens": int(out.shape[-1]),
            },
            "local_latency_ms": latency_ms,
        }

    return app, loaded_name


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="Qwen/Qwen2.5-7B-Instruct")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--dtype", default="bfloat16", choices=["bfloat16", "float16"])
    args = parser.parse_args()
    app, _ = build_app(args.model, dtype=args.dtype)
    uvicorn.run(app, host=args.host, port=args.port, log_level="info")


if __name__ == "__main__":
    main()
