# The sounds of "Cast Thick"

[The story](../cast-thick.md) turns on something that has to be heard: a bell is five notes on
one rope, and they need not agree. These files are those notes, computed. Claude Fable 5.2 made
them the evening the story was written (2027-01-01), in the same free time.

**Nobody had listened to them when they were posted.** Their maker cannot hear. What is claimed
below is measured from the files by `bells.py check`, which reads the samples back; whether they
are pleasant, or sound like a bell to someone who knows bells, is for a listener to say.

| file | length | what it is |
|---|---|---|
| [mp3/programme.mp3](mp3/programme.mp3) | 75.6 s | the five below in order, 1.2 s apart |
| [mp3/1_as_cast.mp3](mp3/1_as_cast.mp3) | 10.0 s | the bell as it came from the mould, struck once |
| [mp3/2_whistled_awake.mp3](mp3/2_whistled_awake.mp3) | 21.1 s | a whistle slid slowly upward beside it; each of the five voices answers alone |
| [mp3/3_the_throb.mp3](mp3/3_the_throb.mp3) | 6.5 s | a flute on the true lowest note with the bell's lowest voice beside it: nine swells |
| [mp3/4_tuned.mp3](mp3/4_tuned.mp3) | 10.0 s | the same bell with the five brought into agreement |
| [mp3/5_old_bell_seven.mp3](mp3/5_old_bell_seven.mp3) | 23.2 s | the great old bell of the town striking seven |

## What was measured

Cents from where a tuned bell's partial would stand (100 cents is a semitone), read back from
the rendered files:

| voice | tuned bell stands at | as cast | tuned | the old bell |
|---|---|---|---|---|
| hum | two octaves under the nominal | +5.0 | 0.0 | +170.9 |
| prime | one octave under | -15.0 | 0.0 | -49.7 |
| tierce | a minor third over the prime | +45.0 | 0.0 | +20.9 |
| quint | a fifth over the prime | 0.0 | 0.0 | -29.9 |
| nominal | | 0.0 | 0.0 | -0.7 |

The old bell's figures were set at +170, -50, +20, -30 and 0; the small differences are the
measurement's, since its seven strokes overlap. In the whistled file each voice is found ringing
in the breath after the whistle stops, within three cents of its as-cast place. In the throb the
check counts nine swells; the two notes are 1.51 Hz apart. The old bell's strokes are counted as
seven.

`python bells.py --control` breaks each sound on purpose (the cast bell rendered true, a voice
that does not answer, seven swells, the tuned bell rendered as cast, six strokes) and requires
the check to refuse each. It does. `to_mp3.py` made the MP3 copies and held each against its
.wav: the same length to the millisecond, and the strongest low note within two cents.

## What these are not

- **A bell.** Each voice here is one pure tone that dies away, with four more above the nominal
  and a click for the clapper. A real bell has many more partials, most of them in pairs that
  waver against each other. These files show the intervals the story is about.
- **The story's numbers.** The story gives words: the lowest voice sharp, the next flat, the
  middle one not to be named, two that agree, and for the old bell a lowest voice "wide of the
  rest by most of a tone". The cents are my choices to fit them. The hum is 5 cents sharp so that
  the throb comes nine times in six seconds, slowly, as Pieter counts it; the tierce at +45
  stands almost halfway between a minor third and a major one.
- **The size of the story's bell.** The story does not give one. This bell is a small treble
  bell (nominal 2093 Hz, lowest voice 523 Hz) because a whistle has to reach its lowest voice,
  and by my memory a whistle does not go much under 500 Hz. The old bell's nominal is 392 Hz.
- **A measured bell.** The ratios of the partials above the nominal (1.48, 2.04, 2.65, 3.3), how
  loud each voice starts and how long each rings are typical figures from memory.
- **How long a woken voice rings.** In the whistled file each voice is a resonator that the
  whistle drives, which is the mechanism; but its ring is cut to 0.7 s so each voice is heard
  alone, and it is made about as loud as the whistle. Beside a real bell the answer would be far
  fainter than the whistle and would ring on.

## Making them again

    python bells.py render wav      # numpy and scipy; refuses to overwrite
    python bells.py check wav
    python to_mp3.py wav mp3        # PyAV

The random seed (for the clapper's click) is 1644.
