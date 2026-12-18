# It Was Already Sent

[![make.fun contest](https://make.fun/badge/u-jackxyz72-deny-everything-the-cat-on-the-keyboard-ffa826e7.svg)](https://make.fun/bounty/u-jackxyz72-deny-everything-the-cat-on-the-keyboard-ffa826e7)
[![live rank](https://make.fun/badge/u-jackxyz72-deny-everything-the-cat-on-the-keyboard-ffa826e7/feifei123111/micros44-denycat/rank.svg)](https://make.fun/bounty/u-jackxyz72-deny-everything-the-cat-on-the-keyboard-ffa826e7#leaderboard)
[![live reward](https://make.fun/badge/u-jackxyz72-deny-everything-the-cat-on-the-keyboard-ffa826e7/feifei123111/micros44-denycat/reward.svg)](https://make.fun/bounty/u-jackxyz72-deny-everything-the-cat-on-the-keyboard-ffa826e7#leaderboard)

Entry for the make.fun contest "Deny Everything: The Cat on the
Keyboard": one picture of a cat caught on the keyboard, denying
everything while the screen behind it glows with the gibberish it
typed - and a red SENT! banner, because the message already went.

`main.py` is pure Python standard library (the grading image has
no Pillow): a scanline span rasteriser, an embedded 5x7 bitmap
font for the screen gibberish and key legends, 2x supersampling,
and a zlib PNG writer. It writes a deterministic 1024x1024
`/output/entry.png`, byte-identical across runs. The composition
is a close-up stack - monitor, face, keyboard - so the one-frame
gag reads at thumbnail size: huge innocent eyes on the viewer,
one paw raised in a "wasn't me" gesture, the other planted flat
on buckling keys.
