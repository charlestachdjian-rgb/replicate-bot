# Push Replicate Bot to your GitHub

The repo is ready with one commit. To put it on GitHub:

## 1. Create the repo on GitHub

1. Go to **https://github.com/new**
2. Repository name: **replicate-bot**
3. Choose **Public**
4. Do **not** add a README, .gitignore, or license (we already have them)
5. Click **Create repository**

## 2. Push from your machine

In a terminal (Git Bash or PowerShell), run:

```bash
cd c:\Users\Charl\Desktop\Cursor\replicate-bot

# Add your GitHub repo as remote (replace YOUR_USERNAME with your GitHub username)
git remote add origin https://github.com/YOUR_USERNAME/replicate-bot.git

# Push
git push -u origin master
```

If your repo uses `main` instead of `master`:

```bash
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/replicate-bot.git
git push -u origin main
```

## 3. (Optional) Set your Git identity

If you want your name/email on commits:

```bash
git config --global user.email "your@email.com"
git config --global user.name "Your Name"
```

Then amend the last commit to use it:

```bash
git commit --amend --reset-author --no-edit
git push --force
```
