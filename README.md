# Low Orbit

A one-page music release for a studio to send to listeners and press. Play Mira Vale’s 76-second electronic single, jump through its waveform, read the credits, or download the press kit.

[Live release](https://sc.is-a.dev/low-orbit-studio/) · [Public source](https://github.com/SC136/low-orbit-studio)

## Run locally

From the project directory, use Node.js and npm to start a static server with byte-range support for audio seeking. The finished page and its assets are included.

```sh
npx --yes http-server@14.1.1 . -p 8000 -a 127.0.0.1 -c-1
```

Open [127.0.0.1:8000](http://127.0.0.1:8000/). Play the track, click the waveform, then choose **Share release** and **Start at** to share that moment. The press kit includes the MP3, cover and release notes.

## Prepare another release

1. Put the new track, square cover and wide hero artwork in `assets/`.
2. Update the release details and asset paths in `release.json`.
3. With Python 3 and FFmpeg on your PATH, run `python tools/build_release.py`. It rebuilds the page, waveform and press kit from the release data.
4. Preview the page locally, then publish the updated files together.

### Streaming links

The **Listen on** buttons in this demo search Spotify, Apple Music, YouTube Music, SoundCloud and Bandcamp for the artist and title. To use direct release links, add the HTTPS URLs to `streaming_links` in `release.json` and rebuild. Supported keys are `spotify`, `apple-music`, `youtube-music`, `soundcloud` and `bandcamp`. Once you add a URL, the page shows only the services you supplied. To hide the row until a release is distributed, leave the map empty and set `demo_streaming_links` to `false`.

## Studio notes

I chose HTML, CSS, and JavaScript so the studio can host the page on GitHub Pages. The browser plays the audio directly. A Python script packages the same release details for press, which saves a manual update each time the credits change.

Mira Vale and the studio are fictional. The track and artwork are original, AI-assisted productions. To reproduce the synthesised track, install NumPy and SciPy, keep FFmpeg on your PATH, and run `python tools/render_track.py`. The page uses DM Sans and Instrument Serif. Their SIL Open Font Licenses ship in [assets/fonts](assets/fonts/).

Next I’d add a private draft preview so an artist can check the credits and approve the release before it goes live.
