P='f=$(jq -r .tool_input.file_path); '
h=lambda ev,m,c:{ev:[{**({"matcher":m} if m else {}),"hooks":[{"type":"command","command":c}]}]}
NEW={
"lint":h("PostToolUse","Write|Edit",P+'case "$f" in *.js|*.ts) npx eslint --fix "$f" >&2 || exit 2;; esac'),
"format":h("PostToolUse","Write|Edit",P+'case "$f" in *.js|*.ts|*.css|*.json) npx prettier --write "$f" 2>/dev/null;; *.py) black "$f" 2>/dev/null;; esac; true'),
"tests":h("PostToolUse","Write|Edit","""cd "$CLAUDE_PROJECT_DIR" && o=$(python3 -m pytest tests/ -x -q --tb=short 2>&1) || { printf '%s\\n' "$o" | tail -20 >&2; exit 2; }"""),
"both":h("PostToolUse","Write|Edit",P+'case "$f" in *.js|*.ts) npx eslint --fix "$f" >&2; r=$?; npx prettier --write "$f" >/dev/null; [ $r -eq 0 ] || exit 2;; esac'),
"page2":h("PostToolUse","Write|Edit","FILE=$(jq -r '.tool_input.file_path // empty'); [ -n \"$FILE\" ] && npx prettier --write --ignore-unknown \"$FILE\""),
"slack":h("Stop",None,'jq -n --arg p "$(basename "$CLAUDE_PROJECT_DIR")" \'{text: ("Claude Code has finished in project " + $p)}\' | curl -s -X POST -H "Content-type: application/json" --data @- "$SLACK_WEBHOOK_URL"'),
}
OLD={
"lint":h("PreToolUse","Write",'eslint --fix "$CLAUDE_TOOL_INPUT_PATH" 2>&1'),
"format":h("PostToolUse","Write",'prettier --write "$CLAUDE_TOOL_INPUT_PATH" 2>/dev/null; black "$CLAUDE_TOOL_INPUT_PATH" 2>/dev/null; true'),
"tests":h("PostToolUse","Edit",'python -m pytest tests/ -x -q --tb=short 2>&1 | tail -20'),
"slack":h("Stop","*","curl -s -X POST -H 'Content-type: application/json' --data '{\"text\":\"Claude Code task complete in project: '\"$CLAUDE_PROJECT_NAME\"'\"}' $SLACK_WEBHOOK_URL"),
}
