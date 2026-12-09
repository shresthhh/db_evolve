#!/usr/bin/env bash
# Start the LiteLLM proxy on 127.0.0.1:4000 (foreground). Usage log: $SKY_USAGE_LOG.
set -euo pipefail
cd "$(dirname "$0")"
export ANTHROPIC_API_KEY="$(cat ~/.config/db_evolve/anthropic_api_key)"
export DBE_ANTHROPIC_BASE="$(cat ~/.config/db_evolve/anthropic_base_url)"
export LITELLM_MASTER_KEY="${LITELLM_MASTER_KEY:-sk-local-skycompare}"
exec ~/litellm-proxy/bin/litellm --config litellm.yaml --host 127.0.0.1 --port 4000
