#!/bin/sh
# Fail if the repo pulls in anything the challenge forbids (README "What you build", rule 6):
# off-the-shelf secret scanners, trained models or their libraries, vendored rule files or weights,
# other LLM SDKs inside the gateway, or a committed key.
# usage: scripts/check-banned.sh [repo-dir]
cd "${1:-$(dirname "$0")/..}" || exit 2
git rev-parse --git-dir >/dev/null 2>&1 || { echo "check-banned: not a git repository" >&2; exit 2; }

# Tracked and new (not ignored) files. bench/ is challenge data, organizers/ is theirs,
# and .env files are never opened.
files() {
  git ls-files -co --exclude-standard -- "$@" \
    ':(exclude)bench/**' ':(exclude)organizers/**' ':(exclude).env' ':(exclude)**/.env' |
    while IFS= read -r f; do [ -f "$f" ] && printf '%s\n' "$f"; done
}

scanners='gitleaks|truffle[-_]?hog|detect[-_]secrets|cred[-_]?sweeper|semgrep|presidio[-_a-z]*|secretlint|ggshield'
models='spacy|sklearn|scikit[-_]learn|torch|torchvision|transformers|tensorflow|tensorflow[-_]cpu|keras|onnx|onnxruntime|sentence[-_]transformers|nltk|flair|stanza|gensim|fasttext|xgboost|lightgbm|catboost|huggingface[-_]hub|llama[-_]cpp[-_]python|vllm|gliner|joblib'
llms='openai|anthropic|litellm|ollama|mistralai|cohere|google[-_.]generativeai|google[-_.]genai|langchain[-_a-z]*|llama[-_]index'
fail=0

report() { # <title> <matches>
  [ -n "$2" ] || return 0
  printf 'BANNED: %s\n%s\n' "$1" "$2" | cut -c1-200 >&2
  fail=1
}

search() { # <extended-regex>, file list on stdin
  while IFS= read -r f; do grep -HniE -e "$1" -- "$f" 2>/dev/null; done
}

word() { printf '(^|[^A-Za-z0-9_])(%s)([^A-Za-z0-9_]|$)' "$1"; }
import_py() { printf '(^|;)[[:space:]]*(from|import)[[:space:]]+([A-Za-z0-9_., ]*,[[:space:]]*)?(%s)([^A-Za-z0-9_]|$)|(__import__|import_module)\\([[:space:]]*.(%s)([^A-Za-z0-9_]|$)' "$1" "$1"; }
import_js() { printf '(from[[:space:]]+|require\\([[:space:]]*|import[[:space:]]*\\(?[[:space:]]*)["'\''](@[^/"'\'']+/)?(%s)(["'\''/])' "$1"; }

set -f # keep the globs below for git, not the shell
report "scanner or model library in a Dockerfile / dependency list" \
  "$(files '*Dockerfile*' '*requirements*.txt' '*pyproject.toml' '*setup.py' '*setup.cfg' '*Pipfile' \
           '*package.json' '*environment*.yml' '*compose*.yml' | search "$(word "$scanners|$models")")"
report "scanner or model library imported in Python" \
  "$(files '*.py' | search "$(import_py "$scanners|$models")")"
report "scanner or model library imported in JavaScript/TypeScript" \
  "$(files '*.js' '*.mjs' '*.cjs' '*.ts' '*.tsx' | search "$(import_js "$scanners|$models")")"
report "scanner or model installed by a script or CI" \
  "$(files '*.sh' '*.yml' '*.yaml' ':(exclude)scripts/check-banned.sh' ':(exclude)tools/tests/**' |
     search "((pip3?|npm|brew|apt-get|apt)[[:space:]]+(install|add)|uses:)[^#]*($scanners|$models)")"
report "another LLM SDK inside the gateway (Mellum2 is the only model)" \
  "$( files 'gateway/*.py' 'starter/*.py' | search "$(import_py "$llms")"
      files 'gateway/*Dockerfile*' 'gateway/*requirements*.txt' 'gateway/*pyproject.toml' \
            'starter/*Dockerfile*' 'starter/*requirements*.txt' | search "$(word "$llms")" )"
report "model weights or vendored scanner rules" \
  "$(files . | grep -iE '\.(onnx|pt|pth|ckpt|safetensors|gguf|ggml|h5|pkl|pickle|joblib|npy|npz|tflite|bin)$|(^|/)(\.?gitleaks[^/]*\.toml|\.secrets\.baseline|\.trufflehog[^/]*|credsweeper[^/]*|detect[-_]secrets[^/]*)(/|$)')"
report "committed .env file" "$(git ls-files | grep -E '(^|/)\.env$' | grep -vE '^bench/')"
# Prints file names and line numbers only, never the matched text.
report "literal Mellum key (file:line)" \
  "$(files . | search 'MELLUM_KEY["'\'']?[[:space:]]*[=:][[:space:]]*["'\'']?sk-[A-Za-z0-9_-]{16,}' | cut -d: -f1,2)"

[ "$fail" = 0 ] && echo "check-banned: ok"
exit "$fail"
