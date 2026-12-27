<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/coral-petal-ai-academy-dark.svg">
    <img alt="Coral Petal AI Academy" src="../assets/coral-petal-ai-academy-light.svg" width="320">
  </picture>
</p>

# Setup Guide: Windows, Mac and Linux

**AI-103: Developing AI Apps and Agents on Azure: Nexa Air** · Lesson 1.4

Your own Azure sandbox, step by step: your account, the tools, your fork, a budget, setup and cleanup. Where the systems
differ, follow the steps with your system's label.

| # | Section | Lesson |
|---|---|---|
| 1 | [Create your Azure account](#1-create-your-azure-account) | 1.4.2b |
| 2 | [Install the four tools](#2-install-the-four-tools) | 1.4.6 |
| 3 | [Fork and clone](#3-fork-and-clone) | 1.4.7 |
| 4 | [Sign in and check your tools](#4-sign-in-and-check-your-tools) | 1.4.5, 1.4.6 |
| 5 | [Create your budget](#5-create-your-budget) | 1.4.3 |
| 6 | [Run setup, then find your project](#6-run-setup-then-find-your-project) | 1.4.3d, 1.4.4, 1.4.5 |
| 7 | [Clean up](#7-clean-up) | 1.4.8 |
| 8 | [If something goes wrong](#8-if-something-goes-wrong) | Any time |

## 1. Create your Azure account

Azure is Microsoft's cloud: computers, storage and AI services that you rent over the internet. Every lab runs in your
own Azure subscription. That's the part of your account where your costs add up.

Do you have a subscription already, on pay-as-you-go, and are you its **Owner**? Then read section 1.1, and go on with
section 2.

### 1.1 What you need

| # | What | Why |
|---|---|---|
| 1 | A Microsoft or GitHub account | You sign up with it. You need a GitHub account anyway, for section 3 |
| 2 | A phone | It confirms who you are |
| 3 | A credit or debit card, but not a prepaid one | It confirms who you are, too. On pay-as-you-go, it also pays the bill |
| 4 | About 2 GB of free disk space | For the packages and the Nexa Air data |
| 5 | One sitting for sections 5 to 7 | So that nothing keeps running in Azure overnight |

### 1.2 Sign up

1. Open [Microsoft's page for new Azure accounts](https://azure.microsoft.com/pricing/purchase-options/azure-account).
2. Choose one of the two offers. This is how they were in December 2026:

   | # | Offer | What you get | For our labs |
   |---|---|---|---|
   | 1 | **Pay as you go** | You pay each month for what you used | Yes |
   | 2 | **Try Azure for free** | $200 of credit for 30 days, only for new customers | Upgrade it first, with section 1.3. The free account doesn't include most of the models we use |

3. Sign up with your own account, not your employer's. In our labs, you have to be the **Owner** of the subscription,
   because setup gives you a role.

Microsoft may block one dollar on your card for a short time. That's only a check. Once you've signed up, your first
subscription is there, too.

### 1.3 Upgrade a free account

Did you start with the free account? Then upgrade it before you run setup:

1. Sign in to the [Azure portal](https://portal.azure.com). That's the website that shows everything in your
   subscription, and the bill.
2. Search for **Subscriptions**, and choose yours.
3. Click **Upgrade subscription** at the top. If you don't see it, click the upgrade banner.
4. Answer the questions. When Azure asks for a support plan, take **Basic**: it's included. Then click **Upgrade**.

You keep the rest of your credit until the 30 days are over.

> [!IMPORTANT]
> The free account stops when its credit is gone, or after 30 days. Pay-as-you-go doesn't stop: it keeps adding to your
> bill. So create your budget in section 5, and clean up after every lab.

## 2. Install the four tools

The four tools are Python 3.13, VS Code, the Azure CLI and the Azure Developer CLI. With the Azure CLI, you type commands
for Azure in a terminal. The Azure Developer CLI sets up a whole app from code. You also need Git, to clone your fork.
Close and reopen your terminal after installing.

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

**See it in the portal.** In the [Azure portal](https://portal.azure.com), click **Subscriptions**, then your own. In its
menu, open **Cost Management**, and click **Budgets**. Your budget is there: `ai103-labs`. You can change it here later.
Don't add a second one with the same alerts: you'd get every email twice.

How much should you set? Do every lab and every project once, clean up every time, and it all comes to less than $30, at
Microsoft's prices of December 2026. So we use $50 a month. If that budget ever writes to you, something is probably
still running.

Is your account brand new? Azure may need up to two days before it takes a budget. If the command fails, go on with
section 6, and try it again later.

> [!IMPORTANT]
> A budget sends emails. It doesn't stop anything, and the emails come late. The cost shows up hours after you use
> something, and on pay-as-you-go, it can take up to three days.

## 6. Run setup, then find your project

### 6.1 Run setup, and check the output

```bash
python labs/lab_env.py setup
```

It takes a few minutes. When Azure is slow, it can take 15 minutes or more with nothing new on the screen, so leave the
window open. It creates:

| # | What | Name |
|---|---|---|
| 1 | A resource group, the folder for everything in your lab. It's in the region East US 2, in Virginia | `rg-ai103-lab` |
| 2 | A Microsoft Foundry resource, with keys switched off. Foundry is Microsoft's platform for AI apps and agents | `ai103lab-` and 8 characters |
| 3 | A project in it, the place where you build | `nexa-air-lab` |
| 4 | Your **Foundry User** role on the Foundry resource. An owner can manage it, but not use it | |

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

Setup also printed `projectEndpoint`. That's the web address your code calls, and it has this form:

```text
https://<name>.services.ai.azure.com/api/projects/nexa-air-lab
```

Your new role can take up to ten minutes to work.

### 6.2 Find your project in the Foundry portal

The Foundry portal is the website where you'll build. This is how it looked in December 2026:

1. Open [the Foundry portal](https://ai.azure.com), and sign in with the same account.
2. Look at the top left. Is it your project, `nexa-air-lab`? If not, choose it there. Always check that first.
3. At the top right, there are three sections: **Build**, **Manage** and **Docs**. Open **Build**. You'll spend most of
   your time here: it has the catalog, where you find a model, and the pages for your agents and your models.
4. Open **Manage**, then **Resource details**. It says that API key authentication is disabled. That's what
   `localAuthDisabled` told you.
5. On the same page, click **Open in Azure portal**. It takes you to the same resource in the Azure portal.

This portal changes often, so a button may have moved. Look for its name, not its place. Does your page look nothing like
this? Then look at the top for a switch called **New Foundry**, and turn it on.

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
| 8 | The budget command fails, and your account is brand new | Azure may need up to two days before it takes a budget. Go on with section 6, clean up at the end, and run the command again later |

Still stuck? Ask the Petal Agent on your dashboard, or book a one-to-one session with your instructor.

This program prepares you for Microsoft's exam AI-103. Coral Petal AI is not affiliated with or endorsed by Microsoft.

---

<sub>© 2026 Coral Petal AI. All rights reserved.</sub>
