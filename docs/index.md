# RSVP Desktop Reader

A lightweight, fully offline speed-reading app that flashes transcript text
one word at a time, so you can read faster without your eyes scanning back
and forth across a page.

## Get the app

RSVP Reader is free, open source and fully offline, with no account, no ads and
no tracking. On Windows the easiest way to get it is the
[Microsoft Store](https://apps.microsoft.com/detail/9N9FZHBCPF0G?hl=en-us&gl=US&ocid=pdpshare), which installs it and keeps it up to date. Every release on the
[GitHub Releases page](https://github.com/QuiteNew/rsvp-desktop-reader/releases)
also has a Windows (.zip) and a Linux (.tar.gz) download. The macOS build is not
finished yet, so on macOS the app runs from its source code, see
[Installation](installation.md).

## What it does

RSVP Desktop Reader takes raw video transcripts, strips out the timestamps,
and flashes them word by word in a fixed spot on screen. Each word's Optimal
Recognition Point, the letter your eye naturally lands on to recognize the
word fastest, is highlighted and held in the same position from one word to
the next, so your eye never has to search for where to look.

## The idea

RSVP, Rapid Serial Visual Presentation, shows text one word at a time in a
single fixed location instead of laid out across a page. Normal reading makes
your eyes jump from word to word and often backtrack. RSVP removes that, since
the words come to a stationary point instead of your eyes having to find them.

The Optimal Recognition Point is the specific letter within a word where your
eye focuses to recognize it fastest, usually just left of center and shifting
with the word's length. The app calculates that letter for every word, bolds
it in a distinct color, and keeps it aligned in the exact same screen position
word to word.

## About this site

The project README on GitHub stays the landing page, with the feature list,
usage notes, and roadmap. This documentation site collects the longer setup
and usage guides.