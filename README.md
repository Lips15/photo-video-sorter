# photo-video-sorter

A Claude Code skill that sorts a folder of photos and videos by what is in them. It looks at thumbnails, asks you to approve the category plan, and never renames, edits, overwrites or deletes an original.

Install: `git clone https://github.com/Lips15/photo-video-sorter "$HOME/.claude/skills/photo-video-sorter"`

Use: open Claude Code in the photo folder (work on a copy) and run `/photo-video-sorter`.

Needs Python 3.11+, `pip install Pillow`, ffmpeg for videos, and `pip install pillow-heif` for HEIC.

Test: `python tests/test_sorter.py`
