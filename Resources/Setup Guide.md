<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/coral-petal-ai-academy-dark.svg">
    <img alt="Coral Petal AI Academy" src="../assets/coral-petal-ai-academy-light.svg" width="320">
  </picture>
</p>

# Setup Guide: Windows, Mac and Linux

**AI-103: Developing AI Apps and Agents on Azure: Nexa Air** · Lesson 1.4

Your own Azure sandbox, step by step: the tools, your fork, a budget, setup and cleanup. Where the systems differ,
follow the steps with your system's label.

| # | Section | Lesson |
|---|---|---|
| 1 | [Before you start](#1-before-you-start) | 1.4.3 |
| 2 | [Install the four tools](#2-install-the-four-tools) | 1.4.6 |
| 3 | [Fork and clone](#3-fork-and-clone) | 1.4.7 |
| 4 | [Sign in and check your tools](#4-sign-in-and-check-your-tools) | 1.4.5, 1.4.6 |
| 5 | [Create your budget](#5-create-your-budget) | 1.4.3 |
| 6 | [Run setup, then check the output](#6-run-setup-then-check-the-output) | 1.4.4, 1.4.5 |
| 7 | [Clean up](#7-clean-up) | 1.4.8 |
| 8 | [If something goes wrong](#8-if-something-goes-wrong) | Any time |

## 1. Before you start

- An Azure subscription of your own, on pay-as-you-go. You must be its **Owner**, because setup gives you a role.
- A GitHub account.
- About 2 GB of free disk space, for the packages and the Nexa Air data.
- One sitting for sections 5 to 7, so nothing keeps running in Azure overnight.

## 2. Install the four tools

The four tools are Python 3.13, VS Code, the Azure CLI and the Azure Developer CLI. You also need Git, to clone your
fork. Close and reopen your terminal after installing.

### 2.1 Python 3.13

**Windows**

On [python.org/downloads](https://www.python.org/downloads/), pick the newest 3.13 release that has a Windows
installer. Run it, and check **Add python.exe to PATH** on the first screen.

**Mac**

On [python.org/downloads](https://www.python.org/downloads/), pick the newest 3.13 release that has a macOS
installer, and run it.

**Linux**

Type `python3.13 --version`. If it isn't there, install `python3.13` and `python3.13-venv` with your package
manager. If your distribution doesn't have them, follow [python.org/downloads](https://www.python.org/downloads/).

### 2.2 VS Code

Download it for your system from [code.visualstudio.com](https://code.visualstudio.com). Then open **Extensions** and
install **Python** and **Jupyter**, both by Microsoft.

### 2.3 Azure CLI

**Windows**

```powershell
winget install --exact --id Microsoft.AzureCLI
```

**Mac**

This uses [Homebrew](https://brew.sh).

```bash
brew update && brew install azure-cli
```

**Linux**

For Ubuntu and Debian. For others, see
[Microsoft's install page](https://learn.microsoft.com/cli/azure/install-azure-cli).

```bash
curl -fsSL 'https://azurecliprod.blob.core.windows.net/$root/deb_install.sh' | sudo bash
```

### 2.4 Azure Developer CLI

**Windows**

```powershell
winget install microsoft.azd
```

**Mac**

On a Mac with Apple silicon, it also needs Rosetta 2. If you don't have it yet, run
`softwareupdate --install-rosetta` first.

```bash
brew install azure/azd/azd
```

**Linux**

```bash
curl -fsSL https://aka.ms/install-azd.sh | bash
```

### 2.5 Git

Type `git --version`. If you don't see a version number, get Git from [git-scm.com](https://git-scm.com).

## 3. Fork and clone

1. Open [the program's repository](https://github.com/CoralPetalAI/AI-103-Certification-Prep), click **Fork**, then
   **Create fork**.
2. In a folder that OneDrive, iCloud or Dropbox doesn't sync, clone your fork. Use your GitHub username:

   ```bash
   git clone https://github.com/YOUR-USERNAME/AI-103-Certification-Prep.git
   cd AI-103-Certification-Prep
   ```

3. Create a virtual environment, switch it on, and install the pinned packages.

   **Windows**

   ```powershell
   py -3.13 -m venv .venv
   .venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

   **Mac and Linux**

   ```bash
   python3.13 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

Your prompt now starts with `(.venv)`. In VS Code, choose **File**, then **Open Folder**, and open your fork's folder, so
VS Code finds this environment. When it asks for a kernel, choose **Python Environments**, then `.venv`.
Switch the environment on again in every new terminal, and run every command below from the root of your fork. Commit
your code and notebooks, but never `Datasets/`.

## 4. Sign in and check your tools

The check is a script in your fork, so it comes after the clone. It looks at the command line tools, your Python
version, and which subscription you're signed in to. It doesn't look for VS Code.

```bash
az login
python labs/lab_env.py check
```

Sign in with the account that owns your subscription. This is a real run, on a Mac without the Azure Developer CLI.
On your computer, the first four lines should all say `ok`:

```text
python  ok
az      ok
azd     MISSING
git     ok
python  3.13.5 (this program uses 3.13)
signed in as <you>, subscription <your subscription>
```

Is it the wrong subscription? Choose yours, then check again:

```bash
az account set --subscription "<your subscription>"
```

## 5. Create your budget

You do this once. Choose your own monthly amount, in your account's billing currency, and your own email address:

```bash
python labs/lab_env.py budget --amount 50 --email you@example.com
```

The budget emails you at 80% and at 100% of the amount, and when the forecast says you'll pass it.

> [!IMPORTANT]
> A budget sends emails. It doesn't stop anything, and the cost shows up 8 to 24 hours after you use something.

## 6. Run setup, then check the output

```bash
python labs/lab_env.py setup
```

It takes a few minutes. When Azure is slow, it can take 15 minutes or more with nothing new on the screen, so leave the
window open. It creates:

| # | What | Name |
|---|---|---|
| 1 | A resource group in East US 2 | `rg-ai103-lab` |
| 2 | A Microsoft Foundry resource, with keys switched off | `ai103lab-` and 8 characters |
| 3 | A project in it | `nexa-air-lab` |
| 4 | Your **Foundry User** role on the Foundry resource | |

At the end, it prints the resource's name, its endpoint, your project's endpoint, `localAuthDisabled` and the state.
Check that `localAuthDisabled` is `true`: local authentication is disabled, so there are no keys. To see the lines from
the lesson, run this command with the name that setup printed. It's one line. If you're reading the PDF, copy it from
`Resources/Setup Guide.md` in your fork:

```bash
az cognitiveservices account show -g rg-ai103-lab -n <name> --query "{kind:kind, location:location, localAuthDisabled:properties.disableLocalAuth, state:properties.provisioningState}"
```

This is the output for the resource we built for this program:

```text
{
  "kind": "AIServices",
  "localAuthDisabled": true,
  "location": "eastus2",
  "state": "Succeeded"
}
```

Your endpoint has this form: `https://<name>.services.ai.azure.com/api/projects/nexa-air-lab`. Setup prints
yours as `projectEndpoint`. Your new role can take up to ten minutes to work.

## 7. Clean up

Every lab ends with this command:

```bash
python labs/lab_env.py cleanup
```

> [!WARNING]
> Cleanup deletes the whole group `rg-ai103-lab` without asking, and then purges the Foundry resource. You can't undo
> it. Never put anything of your own in that group.

Without the purge, Azure would keep the deleted Foundry resource, and its name, for 48 hours. Wait for the last line,
`nothing left from the labs`. Your budget stays, because it lives on the subscription.

## 8. If something goes wrong

| # | What you see | What to do |
|---|---|---|
| 1 | `azd MISSING`, but you installed it | Open a new terminal. The check looks for a command with the name `azd` |
| 2 | Windows won't run `Activate.ps1` | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, then try again |
| 3 | `Sign in first: az login` | Run `az login`, then the command again |
| 4 | Cleanup seems to hang | It waits until Azure lists the deleted resource, so that it can purge it. That can take a few minutes. Let it finish |
| 5 | `still there:` and a list of names | These resources carry the program's tag. Look them up in the Azure portal, and delete the ones you don't need |
| 6 | Setup fails and the message mentions a deleted resource, or cleanup says `isn't purged yet` | Azure still holds the old resource. Wait a few minutes, then run `python labs/lab_env.py cleanup` until it prints `purged` and the name. Then run setup again. If you purged it yourself in the Azure portal, skip cleanup and run setup |
| 7 | `715-123420`, "unusual activity" | Azure's automatic fraud protection stopped setup, or a deployment in one of the labs. Nothing is wrong with your command. What you had before is still there. First, wait some hours, or a day: half an hour wasn't enough for us. Then run the same command again. Don't delete and create things again: that can make it look worse. If it stays, open a support request in the Azure portal |

Still stuck? Ask the Petal Agent on your dashboard, or book a one-to-one session with your instructor.

This program prepares you for Microsoft's exam AI-103. Coral Petal AI is not affiliated with or endorsed by Microsoft.

---

<sub>© 2026 Coral Petal AI. All rights reserved.</sub>
