# Web and video readers

Brave is optional. The default `OSA_SEARCH_PROVIDER=agent-reach` uses Agent Reach's key-free hosted Exa search route. This was tested with a real web query on November 16, 2026. Hosted limits and availability still apply; open-source code does not mean unlimited hosted service.

## Pinned repositories

| Tool | Repository | Installed source revision | Role |
|---|---|---|---|
| Agent Reach | https://github.com/Panniantong/Agent-Reach | `c70ae6da5d39bc90e09ad2ae0575ccc89f31e284` | Default web discovery; optional experimental Instagram profiles/posts |
| watch-for-me | https://github.com/usedeepmark/watch-for-me | `44e2b71a64a4a0a515eff80404a8fd205637b3e9` | Extract timestamped video contact sheets |
| Claude Eyes | https://github.com/moritzkremb/claude-eyes | `a5409613b2bfba96147efbebb6c92b400fe305c8` | Additional CLI for indexing video, navigating frames and OCR |

All three use MIT licenses. The private checkouts retain their original license files. The application adapter invokes Agent Reach and watch-for-me; Eyes is installed as an additional local CLI and listed in the dashboard. It is not silently substituted into the video worker.

## Install / reproduce

```powershell
.venv/Scripts/python.exe scripts/install_readers.py --speech-models
```

Requires Git, uv and FFmpeg. Tools are installed under ignored `.local/tools`, with separate environments. `OSA_TOOLS_DIR` can point to another operator-controlled tools directory. The installer verifies source revisions and preserves existing files if a revision differs. It does not install global agent skills, create accounts, import browser sessions or start workers. Python dependency resolution is separate from the pinned source revisions.

Speech uses [faster-whisper](https://github.com/SYSTRAN/faster-whisper) with the small multilingual Whisper tiny model locally on CPU. Existing complete pinned Hugging Face snapshots are recognized. Setup can download the model; ordinary transcription requires the cached model and does not use a cloud API. This fallback was selected because watch-for-me's larger bulk ASR setup stalled on this Windows machine. That setup was stopped; partial caches were preserved.

After local speech setup has been tested, set `OSA_VIDEO_SPEECH_ENABLED=true` in private runtime configuration and restart the Studio/reader worker. Do not paste private keys into chat.

## Dashboard and worker

**Web & video tools** shows all three repositories and local installation presence. The creator discovery and research search forms use Agent Reach by default.

Queue a permitted Instagram Reel/post or YouTube video, with its usage basis and permission/research reference. The app accepts individual HTTPS links with known full duration no longer than three minutes. It rejects playlists and arbitrary local/network URLs. Video reading has its own worker:

```powershell
.venv/Scripts/python.exe -m open_service_agents reader-worker
```

The reader worker never sends email or payments. It stores private evidence under the selected data directory. Frame sheets require the operator token. Speech and frames are evidence for human/agent review, not an automatically verified summary. Transcript transfer to a brief offers either an additional source or explicit primary-source replacement. It does not imply commercial adaptation rights.

`watch_bridge.py` constrains the pinned reader without editing upstream: yt-dlp ignores user configuration, disables cookie and plugin discovery, bounds individual media size and refuses full videos over three minutes even if a shorter range was requested. It does not fetch repositories referenced in a video. Local speech uses yt-dlp's Python API with cookies and plugin discovery disabled.

## Instagram session setup

Web discovery and publicly accessible video extraction can work without signing in, subject to permissions and applicable terms. Login-required videos may fail plainly. Instagram profile/post reading is experimental and defaults off. Before enabling it, confirm an authorized platform-access route as well as permission to use the content. Owner login/session consent alone does not establish Meta's permission for automated collection. Only after those checks should the owner complete the chosen setup and enable the route. Installing the tools does not authorize copying a browser login. No Instagram session was accessed in validation. See [the launch checklist](LAUNCH-CHECKLIST.md).

## Validation boundaries

- Full suite: **96 tests passed** in 25.2 seconds, including 20 reader tests. Browser journeys passed at 320, 390, 768, 1024 and 1440 pixels with no page errors or document overflow.
- Actual Agent Reach web search succeeded without a Brave key.
- Actual watch-for-me extraction produced a contact sheet from an original local test clip on Windows.
- Actual local Whisper transcription recovered the four spoken test sentences; the combined adapter returned both a contact sheet and timestamped transcript.
- Actual Claude Eyes indexing produced an overview and shot sheets from the original clip; its optional OCR and whisper.cpp paths were not enabled in that test.
- Unit checks exercise schema failures, environment separation, auth, opt-out at execution, concurrent claims, URL restrictions and configuration/size guards.
- No third-party Instagram Reel, creator account, private profile or live outreach campaign was used for validation.
- Source permission, factual accuracy, creator agreement, payment approval and production scale remain separate requirements.
