# Put the app online with a permanent link (free)

You need about 15 minutes. You will not write any code. You'll use two free websites:
- **GitHub**, which stores the app files;
- **Streamlit Community Cloud**, which runs the app and gives you the link.

## Step 1: Create a GitHub account
Go to https://github.com/signup and create an account. Verify your email.

## Step 2: Create a repository (a folder for the app)
1. On GitHub, click **+** (top right) and choose **New repository**.
2. **Repository name:** `mai-scheduling`. Choose **Public**, which the free Streamlit plan works best with.
3. Click **Create repository**.

## Step 3: Upload the app files
1. On the new repository page, click **uploading an existing file**.
2. Unzip `Mai_Scheduling_App.zip` on your computer. Open the `mai_streamlit` folder, select **everything inside it** (files and folders) and drag it into the GitHub page.
3. Wait until all files are listed, then click **Commit changes**.
4. **Check that the folder `.streamlit` was uploaded.**
   - Some computers hide folders whose names start with a dot. If you don't see `.streamlit` in the list, click **Add file → Create new file**.
   - Name the file `.streamlit/config.toml`, paste the contents of `config.toml` (below), and click **Commit**.
   - The app still works without it, just with default colours.

## Step 4: Deploy on Streamlit Community Cloud
1. Go to https://share.streamlit.io and click **Continue with GitHub**. Allow access.
2. Click **Create app**, then **Deploy a public app from GitHub**.
3. **Repository:** `your-name/mai-scheduling` · **Branch:** `main` · **Main file path:** `app.py`
4. **App URL:** choose a name, for example `mai-scheduling`, which gives `mai-scheduling.streamlit.app`.
5. Open **Advanced settings** and choose **Python 3.12**.
6. Click **Deploy**. The first start takes 3–5 minutes while it installs everything.

## Step 5: Share the link
Copy the address from your browser (`https://….streamlit.app`) and send it to your supervisor. It stays the same.

**Good to know**
- If nobody opens the app for a while, it "sleeps". The next visitor sees a **"wake up"** button and waits about 30 seconds.
- **To update the app later,** upload the changed files to GitHub again. Streamlit restarts the app automatically.
- **The free plan has limited computing power.** CP-SAT on scenarios with many later orders can take a minute.

## config.toml contents (only if you need them for Step 3.4)
```
[theme]
base = "light"
primaryColor = "#1f6fd1"
backgroundColor = "#ffffff"
secondaryBackgroundColor = "#f3f6fb"
textColor = "#1f1f1f"
font = "sans serif"

[server]
maxUploadSize = 20

[browser]
gatherUsageStats = false

[client]
toolbarMode = "viewer"
```
