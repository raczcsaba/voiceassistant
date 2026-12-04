# Wake words for the kiosk tablet

Both are microWakeWord models, loaded by Kiosk Satellite from Home Assistant `/config/custom_wake_words/`.

- `mww/hey_claude.*`: "Hey Claude" starts the assistant. This is run3 from AndreyGorodovsky/Hey-Claude (MIT license, credit to the author).
- `mww/claude_v5.*`: plain "Claude" starts the meme overlay (see `../gigachad/`). It was trained here (`train/`) on piper clips plus round-1 tablet recordings of one speaker. The recordings themselves are not in the repo.
  - The manifest cutoff of 1.056 is intentional. Kiosk Satellite multiplies it by the sensitivity setting ("Very" = x0.9), so the effective cutoff is 0.95.
- `eval/`: scoring scripts. `eval_mww.py` and `sweep.py` give per-class hit counts. `race.py` checks that "Hey Claude" still beats the plain-Claude model on the same audio, because the first model to fire wins.

When publishing a retrained model, use a new file name. Kiosk Satellite caches models by URL, and Home Assistant only re-reads the folder when it restarts.
