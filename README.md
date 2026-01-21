# CarShow

Simple Flask app for managing a car show leaderboard and judges.

How to upload this project to GitHub

1. Initialize git (if not already):

```powershell
git init
git add .
git commit -m "Initial commit"
git branch -M main
```

2. Create a GitHub repo and push:

- If you have the GitHub CLI (`gh`) installed and authenticated:

```powershell
gh repo create <USERNAME>/CarShow --public --source=. --remote=origin --push
```

- Or create a repo on github.com, then add the remote and push:

```powershell
git remote add origin https://github.com/<USERNAME>/CarShow.git
git push -u origin main
```

Replace `<USERNAME>` with your GitHub username.

If you need help creating the remote or authenticating `gh`, ask and I can guide you.
