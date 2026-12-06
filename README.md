# [![Aftertone Records](docs/readme/aftertone-cover.jpg)](https://sc.is-a.dev/aftertone-records/)

**A release site for music composed in code.** Aftertone is a fictional electronic label with two singles. Each one has a listening page for fans and a downloadable kit for writers, built from the same artwork, audio and credits.

**[Listen to Low Orbit](https://sc.is-a.dev/aftertone-records/releases/low-orbit/)** · [Browse the label](https://sc.is-a.dev/aftertone-records/) · [Run locally](#run-locally)

## The catalogue

| Single | Recording | Press kit |
| --- | --- | --- |
| **[Low Orbit](https://sc.is-a.dev/aftertone-records/releases/low-orbit/)**<br>Mira Vale | Downtempo electronic · 1:16<br>78 BPM · F♯ minor | [AT–001 ZIP](https://sc.is-a.dev/aftertone-records/assets/press-kit.zip) |
| **[Tidal Lock](https://sc.is-a.dev/aftertone-records/releases/tidal-lock/)**<br>Juniper Static | Synthwave · 1:30<br>D minor | [AT–002 ZIP](https://sc.is-a.dev/aftertone-records/assets/tidal-lock-press-kit.zip) |

### Inside Low Orbit

The bell opens on E, falls to C♯, then lands on B. At 0:49 the drums drop out for two bars. Listen to the bass pulse under the echo until the kick returns at 0:55. [Cue the break at 0:49](https://sc.is-a.dev/aftertone-records/releases/low-orbit/?t=49)

[![Low Orbit’s player at 0:50, with the audio waveform and volume fader](docs/readme/low-orbit-player.png)](https://sc.is-a.dev/aftertone-records/releases/low-orbit/?t=50)

The waveform comes from the recording itself. Tap it to seek, then select **Start at** in **Share release** to copy that moment. Shared links open paused.

## Run locally

The finished site ships in the repo. With Node.js and npm installed, start a local server from the repository root. It supports the byte-range requests browsers use for seeking.

```sh
npx --yes http-server@14.1.1 . -p 8000 -a 127.0.0.1 -c-1
```

Open [127.0.0.1:8000](http://127.0.0.1:8000/).

## The studio handoff

If an artist corrects a credit, the studio edits one JSON file. The next build puts the corrected name on the release page and inside the downloadable press notes.

1. **Prepare the media.** Put the MP3, square cover and wide hero image in `assets/`.
2. **Edit the release.** Set the title, artist, paths, liner notes, credits and streaming URLs in [Low Orbit’s config](release.json) or [Tidal Lock’s config](tidal-lock.json). Set `canonical` to the public release URL.
3. **Build.** With Python 3 and FFmpeg installed, run the commands below. Install the image tools once. Rebuild after each edit to generate the pages, waveforms, press kits and 1200×630 social cards.
4. **Publish.** Preview locally, commit the source and generated files together, then push to `main`. GitHub Pages serves the finished HTML.

```sh
python -m pip install Pillow fonttools Brotli
python tools/build_release.py
```

<details>
<summary><strong>Adding a third single or connecting streaming services</strong></summary>

Copy a release config and give it a unique `slug`, catalogue number and asset paths. Register the config and a unique ZIP filename in [the release builder](tools/build_release.py), add it to [the catalogue’s playback order](tools/build_home.py), and include it in [the social card list](tools/build_cards.py). Then build and publish as above. The catalogue’s first two entries supply its featured sleeves.

The current streaming buttons are labeled demo searches. Put direct HTTPS release URLs under `streaming_links` using `spotify`, `apple-music`, `youtube-music`, `soundcloud` or `bandcamp`. With links supplied, the page shows those services. To hide the row before distribution, leave the map empty and set `demo_streaming_links` to `false`.

</details>

## Production notes

**Sound.** Low Orbit’s score lives in Python. It synthesizes the bells, pads, bass and drums before FFmpeg encodes the stereo MP3. To render it, install NumPy and SciPy, keep FFmpeg on your path, and run `python tools/render_track.py`. Tidal Lock uses a supplied code-generated recording and artwork made for its Aftertone edition. [Read the score](tools/render_track.py)

**Design.** Static HTML and CSS carry the record sleeves and liner notes. JavaScript handles the listening queue and timestamp sharing. Each page ships with its own Open Graph and Twitter/X card. The sleeve artwork is AI-generated. Instrument Serif and DM Sans are self-hosted. [Type licenses](assets/fonts/)

**Next for the studio.** Have the builders discover new release configs in one folder, then add a private preview so an artist can sign off on the mix and credits.
