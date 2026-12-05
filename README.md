# Aftertone Records

A small music-label site for listeners and press. The homepage lets visitors browse the Aftertone catalog and play both tracks in a listening queue. Each single has its own address, waveform player, credits and downloadable press kit.

[Live label homepage](https://sc.is-a.dev/aftertone-records/) · [Public source](https://github.com/SC136/aftertone-records)

| Catalog | Release | Artist | Release data |
| --- | --- | --- | --- |
| AT–001 | [Low Orbit](https://sc.is-a.dev/aftertone-records/releases/low-orbit/) | Mira Vale | [release.json](release.json) |
| AT–002 | [Tidal Lock](https://sc.is-a.dev/aftertone-records/releases/tidal-lock/) | Juniper Static | [tidal-lock.json](tidal-lock.json) |

## Run locally

From the project directory, use Node.js and npm to start a static server with byte-range support for audio seeking. The finished pages and their assets are included.

```sh
npx --yes http-server@14.1.1 . -p 8000 -a 127.0.0.1 -c-1
```

Open [127.0.0.1:8000](http://127.0.0.1:8000/). Pick a single, click its waveform, then choose **Share release** and **Start at** to share that moment. Each press kit includes the MP3, cover and release notes.

## Update a release

1. Put the track, cover and hero artwork in `assets/`.
2. Edit the single’s JSON file from the catalog above. It holds the credits, release date, liner notes, asset paths and streaming links.
3. With Python 3 and FFmpeg on your PATH, install the image tools once with `python -m pip install Pillow fonttools Brotli`. Run `python tools/build_release.py` from the project root to rebuild the homepage, release pages, waveforms, press kits and social cards.
4. Preview the homepage and each single locally, then publish the updated files together.

### Streaming links

The **Listen on** buttons can search Spotify, Apple Music, YouTube Music, SoundCloud and Bandcamp for a demo release. To use direct links, add HTTPS URLs to `streaming_links` in that single’s JSON file and rebuild. Supported keys are `spotify`, `apple-music`, `youtube-music`, `soundcloud` and `bandcamp`. Once you add a URL, the page shows only the services you supplied. To hide the row until distribution, leave the map empty and set `demo_streaming_links` to `false`.

### Link previews

The homepage and each release publish their own canonical URL, Open Graph tags, and Twitter/X large-image card in the static HTML. The build writes three 1200×630 JPEGs to `assets/previews/`. Set each release’s `canonical` URL to its public address before rebuilding for a different host.

## Studio notes

I chose static HTML, CSS and JavaScript so the studio can host the catalog on GitHub Pages. A Python script builds the listener page and the press download from the same credits. Correcting a name takes one edit.

Aftertone Records and Mira Vale are fictional. **Low Orbit** is an original AI-assisted production with a synthesized score and generated artwork. To reproduce the track, install NumPy and SciPy, keep FFmpeg on your PATH, and run `python tools/render_track.py`. **Tidal Lock** uses the supplied code-generated recording by Juniper Static and new artwork generated for its Aftertone edition.

The site uses DM Sans and Instrument Serif. Their SIL Open Font Licenses ship in [assets/fonts](assets/fonts/).

Next I’d add a private draft preview so an artist can check the credits and approve the release before it goes live.
