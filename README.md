# makefun-robot-bread

[![make.fun bounty](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef.svg)](https://make.fun/bounty/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef)
[![rank](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef/dk1515122-lang/makefun-robot-bread/rank.svg)](https://make.fun/bounty/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef)
[![reward](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef/dk1515122-lang/makefun-robot-bread/reward.svg)](https://make.fun/bounty/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef)

One image: a friendly robot trying to bake bread — and proudly holding up
the golden, crooked loaf it baked, paw print and all.

## Art direction

This picture has its own look, decided before any code was written:

- **One clear hero, centred and large** — a small flour-dusted robot with
  big glossy eyes, a tilted chef hat and coral oven mitts.
- **Colour story** — warm ivory-and-peach bakery light, a deep teal face
  screen, mint-and-cream shell, coral accents and a saturated golden crust,
  so every shape reads at thumbnail size.
- **Blurred background** — a single arched window drawn as soft,
  low-contrast shapes with large translucent bokeh discs, imitating the
  shallow depth of field of a photograph. No shelves, flags or ovens
  compete with the subject.
- **One joke** — the loaf baked wonky, carries a paw print pressed into
  its slumped side, and the robot could not be prouder.

## Run

```sh
python3 main.py
```

Writes `entry.png` and `robot-bread.png` (identical bytes) into the
current directory: a 1024x1024 PNG, under 1 MiB.

Pure Python standard library — analytic shapes rasterised at 2x and
box-downsampled for smooth edges. No network, no external assets, no
randomness, no subprocesses, so repeated runs are byte-identical.

## License

MIT — see [LICENSE](LICENSE).
