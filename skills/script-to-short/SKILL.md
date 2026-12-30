---
name: script-to-short
description: Daily content routine. Turn a rough script into a polished 1-minute cinematic vertical Short where the user's own 2D cartoon character performs it (developed script, screenplay direction, poses/sets from an image generator when needed, lip-synced render, review-and-fix loop, YouTube Shorts and Instagram Reels quality), publish it to the user's YouTube channel with marketing metadata at a fixed daily slot, post the Instagram Reel if set up, and hand over the files. Use whenever the user pastes or points to a script or idea and wants a video made and/or posted, says "here's today's script", "make this a short/reel", "generate and upload", or asks to run the YouTube automation pipeline.
---

# Daily Short: rough script → cinematic Short → YouTube (+ Instagram)

The user gives a rough script. You do everything else and come back with live links and a ready Instagram kit.

This skill chains **anime-talking-short** (screenplay tags, assets, render), **youtube-upload** and **instagram-upload**. Read anime-talking-short's SKILL.md once per session for the tag reference and directing guide.

```bash
REPO={{REPO}}
PY={{PY}}
R=$REPO/skills/anime-talking-short/scripts/render.py
SC=$REPO/skills/script-to-short/scripts   # follow_cards.py, voice_outliers.py, song_hook.py
UP="$PY $REPO/skills/youtube-upload/scripts/upload.py"
IG="$PY $REPO/skills/instagram-upload/scripts/upload.py"
FF=$($PY -c "import imageio_ffmpeg;print(imageio_ffmpeg.get_ffmpeg_exe())")
```

## Start: read the user's settings

Read `$REPO/config.json` first. Every personal value comes from there, never from this file:

| Key | Use |
|---|---|
| `creator_name`, `creator_name_spoken` | Write the name as `{creator_name=creator_name_spoken}`, e.g. `{AJ=A J}`, then `[pause 1.0]` after the sentence that ends with it. |
| `youtube_channel` | `--channel` for the uploader. It refuses any other channel. |
| `instagram_account` | `--account` for the Instagram uploader. If empty, skip Instagram posting and hand over the kit. |
| `voice`, `music` | `--voice`, `--music` for the renderer (`music` is relative to `$REPO`; empty means none). |
| `publish_time`, `utc_offset` | The daily slot. |
| `auto_publish` | `false`: show the title, description and slot and ask before any upload. `true`: publish without asking. |
| `channel_style` | Tone to keep when developing the script. |

If `config.json` is missing or still has the example values, stop and tell the user to run `python install.py` and fill it in. Check for `$REPO/my/built/poses/*/pose.json` too. If there are no poses, walk them through the README's character section first.

## Steps

1. **Develop the script** into `$REPO/jobs/<yyyy-mm-dd>-<slug>/script.txt`.
   - **Keep their voice** (`channel_style`) and their phrases and jokes. Don't sanitize it.
   - **Hook:** the first sentence is the hook, a bold claim, question or contradiction in at most 8 words, because the swipe decision happens in the first second.
   - **Middle:** one idea, with a turn or a sarcastic beat every 10–15 s.
   - **Ending:** a call to action, then a final line that loops back into the opening, so replays feel seamless.
   - **Length:** about 185 words for a minute. Measure with `$PY $R --script script.txt --out short.mp4 --voice <voice> --dry`, aim for 56–60 s (pauses included), and trim or add until it fits. Run the dry run in the background: voice-service retries can push it past a 5-minute tool timeout. With the Chatterbox engine the dry run generates every line (about 13 minutes per minute of speech on a CPU) and caches them, so the later render reuses them. Slower moods (`relaxed`, `tired`, `exhausted`) lengthen the video.

2. **Direct it.** Add delivery, shot, sound, drop and `*emphasis*` tags following anime-talking-short's directing guide. You are the screenwriter, cinematographer and editor:
   - **Coverage:** A-cam and B-cam, faces on a third, tele lens or rack focus on new locations.
   - **Emphasis:** 6–10 `*emphasis*` punch-ins.
   - **Transitions:** about 4, each with a reason.
   - **Poses:** chosen by meaning.
   - **Reveals:** letterbox for them. On a big-face pose use `frame=cu` without `move=ecu`, or the push-in cuts the eyes off in the 2.39 strip. For the same reason, no `*emphasis*` word on a 2.39 line: its punch-in crops the eyes out too.
   - **Moods:** tag every line with the emotion the user wants and avoid long runs in one tone: `[excited]`/`[elated]` for high-pitched joy, `[relaxed]`, `[tired]`, `[exhausted]`, `[bored]` for a flat drawl, `[sarcastic]`, `[hype]`, `[normal]`. Map the user's bracketed hints such as `(high pitch)` or `(boring)` to these.
   - **Names:** only use pose and set names that exist in `$REPO/my/built/`.
   - **Playing a song bit:** when the user wants a film's song or viral BGM heard, give it its own moment instead of talking over it: a line that names it, a silent beat where it plays alone at full level over the film's footage, then the punchline:
     ```
     [shot frame=cu pose=think side=right lens=tele] [relaxed] And <song name>?
     [shot frame=med pose=rest pip=right broll=<clips> sound=broll/src/song.m4a@155.0@1.4 credit=<LABEL_NAME>] [hold 3.4]
     [shot frame=cu pose=thumbsup side=left lens=tele] [relaxed] Still on *loop*.
     ```
     `sound=<file>@<start>[@<level>]` replaces the music bed for that shot; on a `[hold]` nothing ducks it (level 1.4 measured about -16 dB RMS against speech at -17, peaks -3.4 dBFS). Two ~3.4 s moments fit a 58 s Short. Find the cut with `<lab>/.venv python $SC/song_hook.py <audio> --skip 4` (the chorus by repetition and the loudest stretch; whisper can't find a hook line inside a mixed song in another language); some labels' lyrical videos open with a short ad, so skip it. Download only the song's audio (`yt-dlp -f 140`) from the label's verified channel, ask the user first, and name the risk: label audio almost always gets a YouTube Content ID claim (ad money to the label, or blocked in some countries), and Instagram may mute it. Measure the hold's loudness against a speech line in the final mp4. Cues for b-roll clips inside a hold are offsets from the shot start, since there are no words to cut on.
   - **Years and numbers:** a TTS voice can say the wrong year (one said "2026" for "twenty twenty-seven"; a forced aligner hides it, because it maps the script's own words onto the audio). Run an independent whisper on any line with a year or number, or phrase it without the number ("from January first") and let an official poster show the year.

3. **Assets.** Reuse first. Generate new art only when the script truly needs it (a topic-specific set or a missing gesture). Follow the prompt rules in anime-talking-short ("Assets"), save into `$REPO/my/poses|backgrounds/`, rebuild, and check the importer's mouth scores (below 0.45 means no lip-sync for that pose).

4. **Render.** This takes about 5–6 minutes per minute of video on a CPU (plus the Chatterbox voice generation if it isn't cached), so run it in the background. **Run one render per output folder at a time:** two overlapping renders write the same `short.mp4` and leave a damaged file. The output is already at platform quality: 1080x1920 30 fps, H.264 High, AAC 384k, -14 LUFS.
   ```bash
   $PY $R --script script.txt --out short.mp4 --voice <voice> [--music $REPO/<music>]
   ```

5. **Review and fix until it's clean.** Re-render after each fix.
   - **Every shot:** tile the middle frame of every shot from `short/timeline.json`:
     ```bash
     $FF -i short.mp4 -vf "select='eq(n\,F1)+eq(n\,F2)+...',scale=180:320,tile=8x3" -frames:v 1 -fps_mode vfr shots.png
     ```
     Check that:
     - the face is fully in frame, and letterbox strips show eyes to mouth
     - captions don't cover the mouth, and the emphasis words land
     - each pose fits its line
     - nothing is black or broken
   - **Mouth:** tile 12 consecutive close-up frames and check that the mouth opens on the speech. Correlating the timeline's mouth-open frames with the final audio's loudness should give a best lag of 0.
   - **Integrity:** after every render, `$FF -v error -i short.mp4 -f null -` must print nothing. Only a full decode catches a half-written file.
   - **Pitch match:** `$PY $SC/voice_outliers.py .` prints each line's median pitch from `short/voice.wav` and marks an OUTLIER beyond 1.6x or under 0.65x the median line. A line regenerated on its own follows its mood tag literally (an `[excited]` retake came out at 250 Hz among lines at 109–203 Hz and sounded like someone else), so regenerate an outlier in its neighbours' mood before the user watches.
   - **Fixing:** fix the screenplay tags first. Change code only for real bugs, and run `--selftest` after any change to code.
   - **Follow cards, last:** once the render is final, `$PY $SC/follow_cards.py .` lays two app-style cards over the sign-off (the shot where `creator_name` is spoken): an Instagram card where a finger taps **Follow** (→ Following), then a YouTube card where it taps **Subscribe** (→ Subscribed) and the **bell**, which rings. Both go in the one `short.mp4`; handles come from `config.json`, the avatar from `my/sheet.png` and its calibration. It needs `instagram_account` set (it skips itself otherwise), re-encodes with the renderer's settings, copies the audio untouched, and replaces `short.mp4` only after a clean decode, the same duration and identical audio. The fresh render is kept as `short-clean.mp4`, so re-running it, or running it after a re-render, never stacks cards. Then look at `checks/cards.png`: the card (y 186–336, x 340–1040) must miss the face, the hair and anything in the set; move it with `--y` or `--start` if not.

6. **Marketing metadata.** Write `meta.json` with `title`, `description`, `tags`, `keywords`, `category`, `publish_at` and `ig_caption`.
   - **Keywords first, from real searches:** pull YouTube's own autocomplete (no login needed) for each person and thing the video names, before writing the title or tags. Set `gl` to the audience's country:
     ```bash
     for q in "<topic>" "<topic> review" "<person> new movie"; do curl -s "https://suggestqueries.google.com/complete/search?client=firefox&ds=yt&hl=en&gl=IN&q=${q// /+}"; echo; done
     ```
     Use the suggestions the video actually answers, with every searched spelling of a name; skip demanded phrases it doesn't keep (people searching "<film> trailer" before a trailer exists). The title and description line 1 carry search; tags weigh little.
   - **Keywords while posting:** write the searched phrases the video answers into `meta.json` as `"keywords"`, top one first (e.g. `"<film>", "<song> song", "<film> bgm", "<star> new movie", "<film> release date"`, plus the audience's own misspellings that autocomplete shows). Before uploading, check that every keyword is a YouTube tag and the top one sits in the title, description line 1 and the caption's hook line; put the rest in plain words in description line 1 and the caption (YouTube and Instagram search both read them). Drop a phrase the video doesn't answer (a "review" keyword on a video that isn't a review), and trim the weakest tags when the 500-character budget runs out.
   - **Title:** 40–70 characters, no ` #Shorts` suffix (it eats title space, and any vertical video under 3 minutes is a Short anyway; `#Shorts` goes in the description). Lead with the hook or curiosity gap and the top autocomplete phrase the video covers, no profanity (it limits reach), and no promise the video doesn't keep.
   - **Description:**
     - Line 1: the hook with the search keyword and every name in its searched spellings.
     - Line 2: "Follow <youtube_channel> and hit the 🔔 for a new one every day." (it matches the follow cards)
     - A blank line.
     - Then 3–5 hashtags: `#Shorts`, 2–3 for the topic and 1 for the niche.
   - **Tags:** every hashtag on either platform as words, the title's keyword, the autocomplete phrases and name spellings, then channel name and creator name; usually 15–25, under YouTube's 500 characters (it counts commas and the quotes around a tag with spaces).
   - **Category:** `23` Comedy, `24` Entertainment, `22` People & Blogs or `27` Education.
   - **Publish slot:** `publish_at` is today at `publish_time` with `utc_offset`, because the same time every day beats picking the perfect hour. If that time has already passed, use `null` and publish now. If the user asks to publish "now", do that and skip the slot. Ask early if it is unclear: the YouTube uploader can't change a scheduled video afterwards (see step 8).
   - **ig_caption:** write it as UTF-8 (emoji are fine, but don't print them in a Windows console). The hook line, 1–2 lines of context, a comment prompt ("Comment your pick 👇 and I'll read every single one."), "Follow + turn on notifications 🔔 for a new one every day.", then **at most 5 hashtags**.

7. **Instagram kit,** in `$REPO/reels/`:
   - **Video:** `<date>-<slug>.mp4` (after the follow cards).
   - **Caption:** `<date>-<slug>.txt` with `ig_caption`.
   - **Cover:** `<date>-<slug>-cover.jpg`, the strongest close-up with a giant emphasis caption, taken with `$FF -ss <t> -i short.mp4 -frames:v 1 -q:v 2 cover.jpg`. Keep `t` in ms for Instagram.

8. **Publish.** Open `short.mp4` for the user first so they can watch it. If `auto_publish` is false, confirm with the user before any upload.
   ```bash
   $UP short.mp4 --channel <youtube_channel> --privacy public [--publish-at <publish_at>] \
     --title "..." --description "..." --tags "..." --category NN
   ```
   If `instagram_account` is set, also post the Reel. **Pick the route by length:** some Meta apps refuse the direct upload above about 32 s (`ProcessingFailedError`, `bytes_transferred: 0`), and a Short is about 57 s. Check yours with a >32 s test early.
   - **Clean up the public URL right after publishing:** delete the GitHub release and temporary repo, or for a tunnel stop the `cloudflared` and `http.server` processes (match the process name AND its command line, never the command line alone, or you may kill unrelated shells), delete the served folder and check that the public URL now returns an error (502).
   - **Up to ~30 s, or if your app accepts longer files: direct upload** (in the background when `--at` is in the future):
     ```bash
     $IG short.mp4 --account <instagram_account> --caption-file reels/<date>-<slug>.txt --thumb-offset <t ms> [--at <publish_at>]
     ```
   - **Longer videos, when the direct upload fails: the `video_url` route** with `$REPO/skills/instagram-upload/scripts/upload_url.py` from a temporary public URL: a GitHub release asset on a temporary repo first (fast, independent of your upload speed), a Cloudflare quick tunnel as the fallback (needs about 600 KB/s or more of upload). Either makes the file public for a few minutes, so **ask the user first, every time**, whatever `auto_publish` says. Both recipes (host one copy, check it, publish, clean up) are in instagram-upload's SKILL.md.
   - **Never post a shrunken or lower-quality copy as a fallback** (for example through instagram.com with a file squeezed under a browser tool's upload cap). If no route can publish the full-quality file, stop and give the user the files to post from their phone.
   - **Redo of a published video:** always ask first. The uploaders can't delete, so a redo leaves a duplicate the user must remove by hand.
   - **Missing login, wrong channel or wrong account:** stop and tell the user. Never upload anywhere else.
   - **Unexpectedly `privacy=private`:** the Google Cloud project is unverified. Tell the user to set the video to Public in YouTube Studio.
   - **A scheduled YouTube video must go public now:** the uploader's login can't edit videos, and a second upload would leave a duplicate. Use YouTube Studio: the video's Visibility → Public → Save.

9. **Verify live, then report.** Open both posts in a browser: the Short plays and is public, and the Reel shows the right caption and its cover in the profile grid (not black). If a browser tool reports several connected browsers, ask the user which one to use before any action.

   **Report** in a few lines:
   - the YouTube and Instagram links with their schedule
   - the final script
   - the kit paths
   - the title and hashtags
   - the first-hour actions: reply to every comment and pin a question comment

## Growth and monetization rules

- **Retention decides reach** more than tags: a hook in the first second, a cut every 2–4 s, a loop at the end, and no dead air except deliberate pauses.
- **Originality protects monetization.** YouTube's Partner Program rejects mass-produced, repetitive ("inauthentic") content. Every video needs a new idea and script in the user's voice. Vary sets, poses and camera plans, and never re-upload or lightly re-edit an old video.
- **Partner Program bar:** 1,000 subscribers plus 10 million Shorts views in 90 days, or 4,000 watch hours. Never inflate expectations.
- **Disclosure:** a clearly cartoon character needs no altered-content disclosure. Never make videos that imitate real people.
- **Accounts:** never ask for or accept passwords. Logins are OAuth (YouTube) and a dashboard token (Instagram) that the user saves themselves.
