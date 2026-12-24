# Phasecrate 01

## Audio

The four instrumental backing tracks, drum reels, effects, instrument shots and spoken English calls were created for this collection using OpenAI Sound. Phasecrate applies local segmentation, fades, gain control and the edits described in the catalog. The titles Prism, Halo, Foundry and Kiln refer to these instrumental recordings only. No recording of a referenced commercial song is included. The source recordings, continuation data, user library and private renders are outside the public tree.

Every audio asset in the sample browser is listed in [samples.json](docs/samples.json). Source means a cut from a Sound reel, not a full independent recording. Down slows a copy by a factor of 0.75. Tight shortens its decay. Drive adds saturation and Reverse reverses the excerpt. Loop entries state their tempo and bar count.

## Tools and type

- Covers made with OpenAI ImageGen. The site uses local copies of [Space Grotesk](https://github.com/google/fonts/tree/main/ofl/spacegrotesk) and [Barlow Condensed](https://github.com/google/fonts/tree/main/ofl/barlowcondensed) with their respective [Space Grotesk](docs/fonts/space-LICENSE.txt) and [Barlow](docs/fonts/barlow-LICENSE.txt) licenses.
- The optional offline vocal separator uses [Kim Vocal 2](https://github.com/TRvlvr/model_repo/releases/tag/all_public_uvr_models) via ONNX Runtime. [Parameter source](https://github.com/TRvlvr/application_data/blob/main/mdx_model_data/model_data_new.json). The weights are fetched separately by the local setup command.
- [FFmpeg](https://ffmpeg.org/) decodes and encodes local files. Its rubberband filter, when present, enables pitch-preserving stretch and independent pitch adjustments.
- No recordings from the owner's practice collection, private inputs, model weights or signed Sound files are distributed with the site.
