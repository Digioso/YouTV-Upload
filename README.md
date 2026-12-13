# YouTV-Upload
Automatically upload episodes to You-TV (https://you-tv.com)

Requirements:
Python (version shouldn't matter - I tested it with Python 3.12.16)
miniconda (or any other Python venv tool you want to use)
Windows

How to use:

1) Download or clone the whole repisotory to your computer
2) Open powershell or cmd
3) Create virtual environment: conda create -n youtv-upload python=3.12
4) conda activate youtv-upload
5) pip install requests
6) Open up your webbrowser and open a private window. Login to You-TV there.
   In my example I'm using Firefox.
   Then hit Shift+F9
   Go to Web-Storage Tab (Web-Speicher in German)
   Look for Cookies in the left side.
   You should see see some cookie names and values in the middle.
   Open the .env file you downloaded from here.
   Paste the value of the cookie named "sb-wpwncjaxacfycctnrpkv-auth-token.0" replacing the "xxx1" text in the .env file
   Paste the value of the cookie named "sb-wpwncjaxacfycctnrpkv-auth-token.1" replacing the "yyyy2" text in the .env file
7) Close the browser tab
8) In my case the episodes of my series are stored in the directory "F:\Videos\Ione Videos\Uniworld Direct"
   Edit the "upload.py" file. You should see a VIDEO_DIR variable in line 13. Replace the path with the path where your episodes are.
   Save the file.
9) Edit the episodes.json file. Change contents to fit your needs. I suggest you upload the first episode of your series manually to You-TV so that you can explore the available categories and age ratings and so on.
   You can add more episodes by simply copy & pasting the blocks. Just make sure you add a comma "," after each block (except for the last).
10) Change to the directory where you downloaded the GitHub repo to.
11) Type: "python upload.py" to start uploading!
