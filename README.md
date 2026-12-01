# photo-video-sorter

A Claude Code skill that sorts a folder of photos and videos by what is in them. It looks at thumbnails, asks you to approve the category plan, and never renames, edits, overwrites or deletes an original.

## Install

```
git clone https://github.com/Lips15/photo-video-sorter "$HOME/.claude/skills/photo-video-sorter"
```

Needs Python 3.11+, `pip install Pillow`, ffmpeg for videos, and `pip install pillow-heif` for HEIC.

If the command does not show up after installing, start a new Claude Code session.

## Use

Work on a copy of your photos. Open Claude Code in that folder and type:

```
/photo-video-sorter
```

Or give it a folder:

```
/photo-video-sorter /path/to/photos
```

You can also ask in your own words, in any language, for example "Sort the photos in this folder" or "帮我整理这个文件夹的照片". The slash command is the most reliable.

Then:

1. Read the inventory and reply `start`.
2. Read the category plan and confirm it, or ask for changes. Files move only after this.
3. Check the report and the `_Review` folder at the end.

If it is interrupted, run the same command again in the same folder to continue.

## Privacy

The script runs on your computer and makes no network calls. Claude sees the thumbnails and file names in order to sort them. `sorted.csv` stays in your folder and lists file names and what is in them, so don't share it by accident.

## Test

```
python tests/test_sorter.py
```
