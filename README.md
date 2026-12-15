# YouTV-Upload

Automatically upload episodes (including thumbnails and descriptions) to [You-TV](https://you-tv.com).

## Requirements

- **Windows**
- **Python** (version shouldn't matter – tested with Python 3.12.16)
- **Miniconda** (or any other Python venv tool you want to use)

## How to use

1. Download or clone the whole repository to your computer.
2. Open PowerShell or Command Prompt (`cmd`).
3. Create a virtual environment:
   ```bash
   conda create -n youtv-upload python=3.12
   ```
4. Activate the environment:
   ```bash
   conda activate youtv-upload
   ```
5. Install the required package:
   ```bash
   pip install requests
   ```
6. Open your web browser in a **private/incognito window** and log in to You-TV.  
   *(In this example, Firefox is used:)*
   - Press `Shift + F9` to open the **Storage** tab (*Web-Speicher* in German).
   - Expand **Cookies** on the left side and select `https://you-tv.com`.
   - Open the `.env` file from this repository.
   - Copy the value of `sb-wpwncjaxacfycctnrpkv-auth-token.0` and replace `xxx1` in `.env`.
   - Copy the value of `sb-wpwncjaxacfycctnrpkv-auth-token.1` and replace `yyyy2` in `.env`.
7. Close the private browser window **(do not log out)**.  
   *The script will automatically refresh the token in `.env` when needed.*
8. Open `upload.py` and adjust `VIDEO_DIR` and `THUMBNAIL_DIR` (around lines 13–14) to point to the folder(s) where your videos and thumbnails are stored (e.g. `F:\Videos\Ione Videos\Uniworld Direct`). Save the file.
9. Edit `episodes.json` to match your episodes.  
   - I suggest uploading the first episode of your series manually to You-TV so you can check the available categories, age ratings, and your `seasonId`.
   - You can add more episodes by copying and pasting blocks. Just make sure there is a comma `,` after each block (except the last one).
   - You can optionally include `"thumbnail": "filename.png"` to upload a custom thumbnail, or `"seasonId": "..."` to assign the episode to a specific season (if omitted, the script tries to fetch it automatically).
10. Change into the directory where you downloaded the GitHub repo.
11. Start the upload:
    ```bash
    python upload.py
    ```

## Episode Descriptions (`episodes.json`)

There are **3 ways** to define the description for an episode (all three examples are shown in `episodes.json`):

1. **Single string** (`"description"`)  
   Standard single-line text. Use `\n` if you want manual line breaks:
   ```json
   "description": "First line\n\nSecond line"
   ```

2. **Multi-line list** (`"description"`)  
   Recommended for multi-line descriptions directly inside `episodes.json` without having to type `\n`. Each element becomes a new line (use `""` for empty lines):
   ```json
   "description": [
     "First line of your description",
     "",
     "Second paragraph goes here!"
   ]
   ```

3. **External `.txt` file** (`"description_file"`)  
   Great for longer descriptions. Point to a plain text file (for example `intro.txt`). The script looks for the file in the repository folder first, and falls back to `VIDEO_DIR`:
   ```json
   "description_file": "intro.txt"
   ```

## Updating only Thumbnail & Description (Optional)

If a video is already uploaded and you only want to update its thumbnail and description using an entry from `episodes.json`, run:

```bash
python upload.py --details-only <videoId> <episode_index>
```

*(Example: `python upload.py --details-only 0ec1281a-6f9d-496a-9072-34504fc3e0ed 1` applies the details of the 1st entry in `episodes.json`.)*
