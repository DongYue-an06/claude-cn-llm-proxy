# Optional verification fixtures

Deep verification (`references/verification.md` §3) uses small self-made files. Keep them in a local test folder, never in this repository with private content.

Suggested set:

- `vision-test.png` (1200×700): large unique title, a CODE line, three simple shapes (red circle, blue triangle, green square).
- `context-test.txt`: unique file code on line 1, a secret word on line 3, a small arithmetic expression on line 4.
- `context-test.pdf`: a one-page PDF containing a unique title, document code and word (generate from any controlled HTML/text using a local tool).
- `vision-test.mp4`: a short (2–3 s) low-resolution video showing the same image; generate with ffmpeg.
- `tool-input.txt`: a unique test code; tool tests ask the model to read it, compute a small Python expression, write results and summarize into a test folder.

Verify the model's answers against these values and inspect Claude session JSONL for real image/tool/search evidence. Do not reuse personal documents, and do not check fixture binaries into the public repository.
