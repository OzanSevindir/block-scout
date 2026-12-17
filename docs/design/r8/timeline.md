# Demo video timeline

Made by `python tools/make_demo.py` from `tools/demo_script.yaml`. The video, its sound and its captions are in
`videos/` (not committed); the frames beside this file are taken from the finished video.

| Scene | Starts | Length | Voice |
|---|---|---|---|
| 0. Title card | 0:00.0 | 2.0 s | none |
| 1. Home | 0:02.0 | 9.8 s | 9.1 s |
| 2. Summary | 0:11.8 | 12.4 s | 12.1 s |
| 3. Says who? | 0:24.2 | 15.6 s | 14.4 s |
| 4. Who am I up against? | 0:39.8 | 10.1 s | 8.8 s |
| 5. What costs stars? | 0:49.9 | 10.8 s | 10.5 s |
| 6. Will it pay? | 1:00.8 | 15.1 s | 14.8 s |
| 7. Wrong neighborhood? | 1:15.9 | 14.9 s | 14.6 s |
| 8. Try it | 1:30.8 | 8.7 s | 7.7 s |
| End card | 1:39.6 | 2.4 s | none |

- Total length: 102.2 s (1:42.2); the target is about 102 s.
- File: 9.69 MB, 1280x720, 30 frames a second, H.264 (two passes at 656 kbps for the picture, preset slow) with AAC at 128 kbps, fast start.
- Voice: ElevenLabs, Eric, eleven_v4.
- Credits: this render used 0; the narration has taken 1,329 characters in all (1 request batch, [tags] included); 8,574 left this month. A render that changes no words uses none: every clip is cached.
- Requests to the live API during the recording: 0.

## Where the script and the sample differ

The sample's words and numbers were used.
- question: the script says "should I open in the University District?", the sample says "should I open a bubble tea shop in University District?" (report.question)
- taste_line: the script says "A taste complaint goes with about 1.4 fewer stars", the sample says "A taste complaint goes with about 1.4 fewer stars out of five" (report.reasons[0].number_phrase)

## Recorder notes

- a spotlight was held 0.23 s longer to reach 1.5 s
