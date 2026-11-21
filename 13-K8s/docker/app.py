"""
Flight route briefing with a locally running Llama 3.2 model.

The same steps as notebook 02, as a script a container can run:
pandas computes the facts, and the model writes a short briefing from them.
Settings come from environment variables, so job.yaml can change them without a rebuild.
"""

import os
import sys
import time

import pandas as pd
from huggingface_hub import login
from transformers import AutoModelForCausalLM, AutoTokenizer

MODEL_NAME = os.environ.get("MODEL_NAME", "meta-llama/Llama-3.2-1B-Instruct")
MAX_TOKENS = int(os.environ.get("MAX_TOKENS", "250"))
DATA_PATH = os.environ.get("DATA_PATH", os.path.join(os.path.dirname(os.path.abspath(__file__)), "2015-summary.csv"))


def authenticate_huggingface():
    """Log in with the token from the Kubernetes Secret. Gated models such as Llama need it."""
    token = os.environ.get("HUGGINGFACE_TOKEN")
    if not token:
        print("HUGGINGFACE_TOKEN is not set, so only ungated models will download.")
        return
    login(token=token)
    print("Logged in to Hugging Face.")


def load_model(model_name):
    print(f"Loading {model_name}. The first run downloads the weights, which takes a few minutes...")
    tokenizer = AutoTokenizer.from_pretrained(model_name)
    model = AutoModelForCausalLM.from_pretrained(model_name)   # CPU node, so the default 32-bit weights
    print(f"Loaded {model.num_parameters() / 1e9:.1f}B parameters on {model.device}.")
    return tokenizer, model


def compute_facts(path):
    """Do the counting in pandas, so the model only has to explain the result."""
    print(f"Reading {path}")
    summary = pd.read_csv(path).sort_values("count", ascending=False)

    is_domestic = summary["DEST_COUNTRY_NAME"] == summary["ORIGIN_COUNTRY_NAME"]
    total = summary["count"].sum()
    domestic = summary.loc[is_domestic, "count"].sum()
    top_international = summary[~is_domestic].head(5)

    return f"""Total flights: {total:,}
Domestic share: {domestic / total:.1%}
Top 5 international routes:
{top_international.to_string(index=False)}"""


def write_briefing(facts, tokenizer, model, max_tokens):
    prompt = f"""You are briefing an airline operations team. Use only these facts:

{facts}

Write three short bullet points on what this means for short-term operations."""

    inputs = tokenizer.apply_chat_template(
        [{"role": "user", "content": prompt}],
        add_generation_prompt=True,
        return_dict=True,
        return_tensors="pt",
    ).to(model.device)

    outputs = model.generate(
        **inputs,
        max_new_tokens=max_tokens,
        do_sample=False,
        temperature=None, top_p=None,
        pad_token_id=tokenizer.eos_token_id,
    )
    return tokenizer.decode(outputs[0][inputs["input_ids"].shape[-1]:], skip_special_tokens=True)


def main():
    print("=" * 80)
    print(f"Flight route briefing with {MODEL_NAME}")
    print("=" * 80)

    authenticate_huggingface()
    tokenizer, model = load_model(MODEL_NAME)

    facts = compute_facts(DATA_PATH)
    print("\nFACTS\n" + facts)

    start = time.time()
    briefing = write_briefing(facts, tokenizer, model, MAX_TOKENS)

    print("\n" + "=" * 80)
    print(f"BRIEFING (generated in {time.time() - start:.0f} s)")
    print("=" * 80)
    print(briefing)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        import traceback
        traceback.print_exc()
        sys.exit(1)   # A non-zero exit code marks the Kubernetes Job as failed
