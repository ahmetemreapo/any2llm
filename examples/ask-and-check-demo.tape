# Records the README animation with vhs (https://github.com/charmbracelet/vhs).
# It is a real run: vhs types the commands and records what the terminal prints, without speeding it up.
#
# Needs vhs, any2llm on PATH, Ollama running, and: ollama pull qwen3:4b-instruct
# Run from the repository root: vhs examples/ask-and-check-demo.tape
# The model's wording can change between runs. Check the last frame before you commit a new recording.

Output examples/ask-and-check-demo.gif

Require any2llm
Require curl

Set Shell bash
Set FontFamily "DejaVu Sans Mono"
Set FontSize 15
Set Width 960
Set Height 600
Set Padding 20
Set Theme "Catppuccin Mocha"
Set TypingSpeed 35ms
Set WaitPattern /❯$/
Set WaitTimeout 120s

# Hidden setup: a throwaway HOME with English output, a fixed model, and the model loaded into memory,
# so the recording shows answer time rather than load time.
Hide
Type `export HOME="$(mktemp -d)" ANY2LLM_MODEL=qwen3:4b-instruct && mkdir -p "$HOME/.config/any2llm"` Enter
Type `echo '{"lang": "en", "preset": "Balanced", "auto_open": false}' > "$HOME/.config/any2llm/config.json"` Enter
Type `curl -s localhost:11434/api/generate -d '{"model": "qwen3:4b-instruct", "keep_alive": "15m"}' > /dev/null` Enter
Type `cd examples && export PS1='\[\e[1;36m\]❯\[\e[0m\] '` Enter
Type "clear" Enter
Wait
Show

Sleep 800ms

# 1. Ask the local model. Every quote in its answer is checked.
Type `any2llm ask lease "How much notice must I give, and when is my deposit refunded?"`
Sleep 600ms
Enter
# After the answer, ask offers another question. Enter quits.
Wait /Enter to quit\) ›$/
Sleep 6s
Enter
Wait
Sleep 1s

# 2. Check an answer copied from another chat. The example answer has two planted mistakes.
Type "# an answer pasted from another chat (two planted mistakes):"
Enter
Sleep 400ms
Type "any2llm check lease lease-chat-answer.md"
Sleep 600ms
Enter
Wait
Sleep 7s
