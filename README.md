# Muse Avatar Skill Pack

**Turn one illustration and a line of dialogue into a speaking avatar.**

> Welcome to the era of installers that end in `.md`.

![A white-haired cat-eared maid speaking and blinking in a torchlit hallway](assets/muse-avatar-demo.gif)

[Watch the full demo with sound (12 seconds)](https://raw.githubusercontent.com/hankku43/muse-avatar-skill-pack/main/assets/muse-avatar-demo.mp4)

[Make your first clip](START_HERE.md) · [Install and troubleshoot](DEPENDENCIES.md) · [Build your own character](CHARACTER.md)

## What it does

Give Muse a character illustration and a situation. The kit renders a short performance with Japanese voice synthesis, subtitles, lip movement, and blinking. You can tune the delivery with pauses, gaze, and expressions. The demo above shows a custom avatar with English captions; the built-in examples use Traditional Chinese captions.

## Quick start

1. **Run the built-in demos.** Follow [Start here](START_HERE.md) to check the setup and render both sample clips. The built-in character does not need a personal photo or a personality file.
2. **Bring your own character.** Use the [character guide](CHARACTER.md) to prepare three aligned images: a neutral base, an open mouth, and closed eyes.
3. **Direct the performance.** Choose a voice and adjust timing, gaze, and expressions using the [performance guide](PERSONALITY.md), or start from a [scene template](templates/README.md).

The installation and character guides are currently written in Traditional Chinese.

### Give this to Muse

```text
Read START_HERE.md and DEPENDENCIES.md. Set up the kit in an isolated
directory using official dependencies. Run doctor and render both built-in
jobs. Play the outputs and verify the Japanese voice, subtitles, and mouth
movement. If a step fails, tell me exactly what is missing. Label mock
audio as simulated. Wait for my approval before using personal material,
changing global settings, scheduling messages, or publishing anything.
```

## Requirements

The reference setup is **Linux x86-64, Python 3.12, and CPU-only**. You need FFmpeg, a local VOICEVOX Engine, and a supported font for burned-in captions. Other platforms are experimental. The toolkit does not schedule or send messages on its own; see [sending preferences](BEHAVIOR.md).

## License

Project code, documentation, and the built-in sample assets are [MIT-licensed](LICENSE). Third-party engines, voices, fonts, and user-supplied artwork have separate terms. See [voice credits and publishing notes](DEPENDENCIES.md#發表配音) before sharing a clip.
