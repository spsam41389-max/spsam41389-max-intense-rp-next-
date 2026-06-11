# IntenseRP Next v2 - Complete Documentation

<!-- SOURCE: news.md -->
---
icon: material/newspaper-variant-outline
---

<!-- NOTE FOR SELF: Increment .github/state/latestnews.txt after you're done writing here or else nobody will get the bell indicator -->

# :material-newspaper-variant-outline: News

This page is the changelog to view all the latests news and updates about IntenseRP Next.

## April 29, 2026 - Update 2.8.0

IntenseRP Next v2.8.0 is here, and the headline is **Perplexity support**. It works with both free and paid accounts, can stream answer text through the normal OpenAI-compatible API, and includes Perplexity-specific settings for model selection, Thinking, Search, and text-file prompt uploads where the account allows them.

This integration exists thanks to [Yurushia](https://github.com/twgok123), who sponsored Perplexity development and provided access to a paid account for testing. Huge thank you to them for making this one possible!!!

This release also includes some recent power-user and maintenance work: Full Parallelization for provider lanes, selective provider restarts when switching loadouts, AI Studio CAARS options, backup/import polish, and a more maintainable Remote Control frontend.

[Full Release Notes](https://github.com/LyubomirT/intense-rp-next/releases/tag/v2.8.0-update){ .md-button .md-button--primary }
[Join our Discord](https://discord.gg/4Gvjk2RdsK){ .md-button }
[Suggest New Features](./vote-for-new-stuff.md){ .md-button }
[Perplexity Behavior](providers/perplexity-behavior.md){ .md-button }
[Support the Project](hands/support.md){ .md-button }

---

## March 28, 2026 - Update 2.6.3

IntenseRP Next v2.6.3 is mostly a quality-of-life update, and the biggest visible change is the **Settings redesign**. The whole thing is meant to feel cleaner, easier to read, and a lot more intuitive to move around in.

This update also brings **Providers in Parallel**, which can keep multiple provider browsers alive at once so different providers can work side by side, plus **Loadouts**, a validated `loadouts.json` system for people who would rather manage formatting and provider behavior through a file and quickly jump between presets instead of clicking through the UI every time.

GLM also gets **GLM-5-Turbo** as a selectable real model option under **Provider Behavior -> GLM Chat -> Model**, alongside the existing GLM model choices.

[Full Release Notes](https://github.com/LyubomirT/intense-rp-next/releases/tag/v2.6.3-patch){ .md-button .md-button--primary }
[Join our Discord](https://discord.gg/4Gvjk2RdsK){ .md-button }
[Suggest New Features](./vote-for-new-stuff.md){ .md-button }
[Support the Project](hands/support.md){ .md-button }

---

## March 20, 2026 - About Sustainability

IntenseRP Next is a free and open-source project, and I want to keep it that way. But maintaining and developing a project like this takes a lot of time and effort, especially considering that it's a one-person project. I've been thinking about a more sustainable way to support it in the long run, so I've created a [survey](https://forms.gle/Dx9BA2kogYcjbdm37) to see what the community is and isn't comfortable with. If you have a moment, please fill it out and share your thoughts! I'd really appreciate the feedback, it will help me pick the best path for the project.

If you were already looking for a way to support the project, you can also check out the [Support page](hands/support.md) for some options.



## March 19, 2026 - Update 2.6.1

IntenseRP Next v2.6.1 is here with two small but useful upgrades.

Moonshot now supports an experimental **Auto Login** flow for its Google popup, so IntenseRP can try to fill the sign-in steps for you before falling back to manual completion if Google decides to be Google.

Multi-Slot Cache is also now available on every current driver except **Google AI Studio**, which means **DeepSeek**, **GLM Chat**, **Moonshot**, and **QwenLM** can now look through older cached chats instead of only remembering the latest one. This is especially useful if you swipe a lot. More about that in the [Multi-Slot Cache docs page](features/multi-slot-cache.md).

[Full Release Notes](https://github.com/LyubomirT/intense-rp-next/releases/tag/v2.6.1-patch){ .md-button .md-button--primary }
[Join our Discord](https://discord.gg/4Gvjk2RdsK){ .md-button }
[Suggest New Features](https://forms.gle/cRGEoTNKxUrjKRJ2A){ .md-button }

---

## 🎉 March 14, 2026 - Update 2.6.0

IntenseRP Next v2.6.0 is out, and the big headline is **Google AI Studio support**. It already includes streaming, Google login handling, model switching, and sampling controls, but it is still a bit beta-ish for now, so please poke it gently and let me know if something feels off.

This update also brings some nice extra polish: Moonshot now gets RP-friendly auto-adjustments just like Qwen, the Settings window loads much faster, mini help buttons were added around settings, the console got its own search, and there is a new v1-style multiline XML-like formatting preset too.

[Full Release Notes](https://github.com/LyubomirT/intense-rp-next/releases/tag/v2.6.0-update){ .md-button .md-button--primary }
[Join our Discord](https://discord.gg/4Gvjk2RdsK){ .md-button }
[Suggest New Features](https://forms.gle/JCe8FQ27mPgdEGes7){ .md-button }

---

## March 11, 2026 - Official Discord Server

The official Discord server is finally here! :tada: 

Based on the latest survey results, a majority vote favored creating a community space, so I've gone ahead and set it up. It's a little quiet for now since it's just starting out, but I'm hoping to expand it and see the community grow soon. If you want a place to chat, get support, or follow the latest updates more closely, come hang out!

[Join the Discord Server](https://discord.gg/4Gvjk2RdsK){ .md-button .md-button--primary }

---

## March 10, 2026 - News / Changelog is open

Welcome to the new News and Changelog page! :material-newspaper:

I've set up this place to keep everyone updated on the latest developments, features, and improvements in IntenseRP Next. Whenever there's a new update or important news, you'll find it here first. Make sure to check back regularly to stay in the loop with all the changes coming your way!


---

<!-- SOURCE: getting-started.md -->
---
icon: material/rocket-launch
---

# :material-rocket-launch: Getting Started

Let's get you up and running with IntenseRP Next v2! This guide covers everything from installation to chatting in SillyTavern.

---

## :material-clipboard-check-outline: What You'll Need

Before we dive in, make sure you have:

| | |
|---|---|
| :material-microsoft-windows: **Windows 10/11** or :material-linux: **Linux** | 64-bit with a graphical desktop |
| :material-account-plus: **Provider account** | [DeepSeek](https://chat.deepseek.com), [GLM Chat (Z.ai)](https://chat.z.ai/), [Kimi](https://www.kimi.com/), [QwenLM](https://chat.qwen.ai/), [Perplexity](https://www.perplexity.ai/), or [Google AI Studio](https://aistudio.google.com/) |
| :material-chat: **SillyTavern** (or similar) | Any OpenAI-compatible client works |

---

## :material-download: Step 1: Download & Install

Pick your platform and let's go!

=== ":material-microsoft-windows: Windows"

    1. Head to the [:material-github: Releases page](https://github.com/LyubomirT/intense-rp-next/releases)
    2. Grab the latest **`intenserp-next-v2-win32-x64.zip`**
    3. Extract it somewhere you'll remember
    4. Open the `intense-rp-next` folder and run **`intenserp-next-v2.exe`**
    
    ![Extracted Folder](pics/getting-started/extracted_win32.png)
    
    !!! tip "First Time?"
        The app will download browser components on first launch. Give it a minute!

=== ":material-linux: Linux"

    1. Head to the [:material-github: Releases page](https://github.com/LyubomirT/intense-rp-next/releases)
    2. Grab the latest **`intenserp-next-v2-linux-x64.tar.gz`**
    3. Extract and run:
    
    ```bash
    tar -xzf intenserp-next-v2-linux-x64.tar.gz
    cd intense-rp-next
    chmod +x intenserp-next-v2
    ./intenserp-next-v2
    ```
    
    !!! warning "Missing Libraries?"
        This sometimes happens, especially if you don't install new software often. You might need to install Qt6 dependencies. The most common ones are: `libxcb-cursor0`, `libegl1`, `libxkbcommon0`.

=== ":material-git: From Source"

    For developers or those who like living on the edge:
    
    ```bash
    git clone https://github.com/LyubomirT/intense-rp-next.git
    cd intense-rp-next
    
    # Create a virtual environment (recommended)
    python -m venv venv

    source venv/bin/activate  # Linux/Mac
    # or: venv\Scripts\activate  # Windows
    
    # Install deps
    pip install -r requirements.txt

    # Optional, since IntenseRP can auto-download browsers
    playwright install chromium
    
    # Run it!
    python main.py
    ```
    
    !!! note "Python 3.12+"
        Make sure you're running Python 3.12 or newer.

---

## :material-cog: Step 2: Provider + Account

Before hitting Start, pick your provider and decide how you want to log in.

1. Click the :material-cog: **Settings** button
2. Go to **Provider and Login**
3. In **Current Provider**, choose your provider (DeepSeek, GLM Chat, Moonshot, QwenLM, Perplexity, or Google AI Studio)
4. In **Sign-In and Accounts**, (optional) turn on :material-toggle-switch: **Sign In Automatically**
5. Open **Saved Accounts** and add your account(s)
6. (Optional) Enable **Prefer the Least Used Account** and/or **Retry With Another Account**
7. Hit :material-content-save: **Save**

<!-- TODO: replace with an updated screenshot -->
![Provider and Login (placeholder)](pics/getting-started/signin_and_accounts.png)

!!! info "Manual login"
    If you prefer to log in manually each time, leave **Sign In Automatically** off. The browser will wait for you to log in.

!!! note "Upgrading?"
    If you previously saved credentials in older versions, IntenseRP automatically imports them into **Saved Accounts** on startup.

!!! warning "GLM CAPTCHA"
    GLM Chat requires a CAPTCHA during login. **Sign In Automatically** can fill your credentials, but you still need to solve the CAPTCHA in the browser window.
    **Keep Provider Sessions Signed In** is strongly recommended if you do not want to solve it every start.

!!! note "Moonshot login"
    Moonshot uses a Google popup login flow. If **Sign In Automatically** is enabled, IntenseRP can try to fill the popup automatically, but Google may still ask for manual confirmation, 2FA, or leave the popup open until you close it yourself.

!!! note "Google AI Studio login"
    Google AI Studio also uses Google sign-in. IntenseRP can try to auto-fill the Google login flow if **Sign In Automatically** is enabled, but **Keep Provider Sessions Signed In** is strongly recommended because Google may still ask for manual confirmation.

!!! note "Perplexity login"
    Perplexity uses email-code login. Auto Login can fill your email and start the code flow, but you still need to type the 6-digit code in the browser window. Persistent Sessions are very helpful here.

---

## :material-play-circle: Step 3: Start the Server

Alright, the fun part!

1. Click the big :material-play: **Start** button
2. A browser window will pop up
3. All providers can use auto-login, though Moonshot, Perplexity, and Google AI Studio may still need manual confirmation in the browser.
4. Once logged in, the status changes to :material-check-circle: **Running (Port 7777)**

<div class="image-grid" markdown>

![Main Window](pics/getting-started/main_window.png)

![Running Status](pics/getting-started/main_window_running.png)

</div>

!!! success "You're Live!"
    IntenseRP is now running and ready to accept requests.

---

## :material-power-plug: Step 4: Connect SillyTavern

Now let's hook up SillyTavern to use IntenseRP as its backend.

### :material-numeric-1-circle: Open API Connections

Click the :material-power-plug: **API** button in SillyTavern's top bar.

![SillyTavern API Button](pics/getting-started/connections.png)

### :material-numeric-2-circle: Pick the Right Settings

| Setting | What to Choose |
|---------|---------------|
| **API Type** | :material-chat-processing: Chat Completion |
| **Chat Completion Source** | :material-tune: Custom (OpenAI-compatible) |

### :material-numeric-3-circle: Enter the Endpoint

| Field | Value |
|-------|-------|
| :material-web: **Custom Endpoint** | `http://127.0.0.1:7777/v1` |
| :material-key: **API Key** | Leave blank |
| :material-robot: **Model** | `deepseek-*` / `glm-*` / `moonshot-*` / `qwen-*` / `perplexity-*` / `aistudio-*` |

!!! note
    Use the model ID that matches your active provider:

    - DeepSeek -> `deepseek-auto`
    - GLM Chat -> `glm-auto`
    - Moonshot -> `moonshot-auto`
    - QwenLM -> `qwen-auto`
    - Perplexity -> `perplexity-auto`
    - Google AI Studio -> `aistudio-auto`

!!! info "Model IDs"
    The `*-auto` model is the default and respects your IntenseRP settings for the active provider.

    There are also `*-chat` and `*-reasoner` variants.
    For the full list, see [:material-lan: Network & API](features/network-api.md).

![SillyTavern Endpoint Settings](pics/getting-started/preview_of_settings.png)

### :material-numeric-4-circle: Connect!

Click :material-connection: **Connect** and look for the green indicator.

!!! success ":material-party-popper: You Did It!"
    Start a chat and enjoy free LLM completions!

---

## :material-tune-vertical: Extra Settings (Optional)

Here are some handy tweaks you might want to know about.

### :material-tag-multiple: Set up Names

So that IntenseRP knows the names of your characters and personas, you'll want to set up a way to send names to it.

The recommended way is to set **Character Names Behavior** to **Completion Object**. This automatically sends character names to the API with every message, so IntenseRP can use them in formatting and injections.

![Character Names Setting](pics/getting-started/completion_object.png)

---

### :material-lan: Change the Port

By default IntenseRP listens on port `7777`. If that happens to be taken, you can change it:

:material-arrow-right: **Settings** → **API Server** → **Access** → **Server Port**

Don't forget to update your SillyTavern endpoint too!

---

### :material-brain: Enable DeepThink

And just as before, we support provider reasoning features. In simple words, it makes the model "smarter" by letting it think through problems step-by-step before answering (but also makes it slower and can change the tone).

:material-arrow-right: **Settings** → **Provider Behavior** → pick your provider in the selector

| Option | What It Does |
|--------|-------------|
| :material-toggle-switch: **Enable DeepThink** | Turns on the thinking toggle in DeepSeek |
| :material-toggle-switch: **Send DeepThink** | Includes reasoning in responses |

---

### :material-cookie: Persistent Sessions

Tired of logging in every time you restart?

:material-arrow-right: **Settings** → **Provider and Login** → **Saved Sessions** → :material-toggle-switch: **Keep Provider Sessions Signed In**

This saves your browser session so you stay logged in (unless you log out manually).

---

## :material-help-circle: Troubleshooting

!!! tip "Need more?"
    See [:material-bug: Troubleshooting](hands/troubleshooting.md) for a full checklist and bug report tips.

### :material-window-close: Browser Won't Open

- Make sure you have enough disk space (~500MB for browser, ~300MB for the app)
- Check if your antivirus is blocking the app
- Try restarting the app

### :material-connection: SillyTavern Can't Connect

- Is IntenseRP showing **Running**? If not, click Start
- Double-check the port matches (default: `7777`)
- Make sure you're using `http://`, not `https://`

### :material-alert: "Sorry, that's beyond my current scope"

That's DeepSeek's content filter kicking in. To hide this message:

:material-arrow-right: **Settings** → **Provider Behavior** → **DeepSeek** → :material-toggle-switch: **Anti-Censorship**

!!! note
    This doesn't bypass the filter; we just "snatch" the message before it's censored.

### :material-shield-off: Google AI Studio says "Content blocked"

That's AI Studio's harder backend-style censorship flow.

If you want IntenseRP to try the edit + continue workaround:

:material-arrow-right: **Settings** → **Provider Behavior** → **Google AI Studio** → :material-toggle-switch: **Anti-Censorship**

!!! note
    AI Studio's version is a bit weirder than DeepSeek's one.

    IntenseRP replaces the blocked assistant turn, sends a continue nudge, and retries up to 3 follow-up nudges before giving up.

---

## :material-arrow-right-bold: What's Next?

<div class="grid cards" markdown>

-   :material-star-four-points: **Explore Features**

    Learn about formatting templates, injections, and more.

    [:material-arrow-right: Features](features.md)

-   :material-transfer: **Migration Guide**

    Coming from IntenseRP v1? See what changed.

    [:material-arrow-right: Migrate](migration.md)

</div>


---

<!-- SOURCE: migration.md -->
---
icon: material/transfer
---

# :material-transfer: Migration Guide

This page helps you move from:

- **IntenseRP Next v1** (by LyubomirT)
- **IntenseRP API** (by Omega-Slender)

The features are mostly the same, but v2 is a full rewrite with a different structure, config layout, and formatting system. The goal is to get you running on v2 quickly, without losing important behavior.

!!! warning "Manual review is mandatory"
    Even if migration succeeds, you must manually review your settings (especially Formatting and Injection). v1 used a different placeholder and template structure, and v2 is more standardized.

---

## :material-clipboard-check-outline: Before You Start

- Close your old IntenseRP app (v1 / API) so its config files are not being written while you migrate.
- Keep a backup of your old install folder. The migrator does not delete it, but you should still keep a copy.
- Install and run v2 at least once so it creates its v2 config directory.

!!! note "Where v2 stores settings"
    v2 stores settings under its config directory (see `config_dir.txt` next to the app executable). The important files are:

    - `[config_dir]/settings.json.enc`
    - `[config_dir]/settings.key`

---

## :material-truck-fast: Migrating From IntenseRP Next v1

v2 includes a built-in **v1 settings migrator**. It reads your v1 encrypted config, maps known settings to v2, and saves them into v2.

!!! info "v1 version requirement"
    The built-in migrator expects an IntenseRP Next v1 install that uses the `save/config.enc` + `save/secret.key` format (v1.5.3+).

### Step-by-step

1. Open v2
2. Click **Tools**
3. Click **Migrate from v1**
4. Select your **v1 installation root folder**

The folder you select must contain:

```
<your-v1-folder>/save/config.enc
<your-v1-folder>/save/secret.key
```

Optional (if you used a custom formatting template in v1):

```
<your-v1-folder>/save/custom_user_template.enc
<your-v1-folder>/save/custom_char_template.enc
```

!!! note "No 'save' folder"
    Do not select the `save` folder itself. Select the parent folder that contains `save`.

![Help window: Migrate from v1](pics/migration/help_window.png)

---

## :material-download-box: What The v1 Migrator Copies (And What It Doesn't)

The migrator is best-effort. It migrates the common stuff, but there are important differences you must review manually.

### Migrated automatically (best-effort)

- **Provider and Login**: Sign In Automatically, legacy DeepSeek email/password, and saved account migration
- **Provider Behavior (DeepSeek)**: DeepThink, Send DeepThink, Search, Send As Text File, Reuse Matching Chat
- **Formatting**:
    - Preset mapping (v1 preset names -> v2 preset names)
    - v1 Wrapped/XML-like presets now map to **Multiline XML-Like** in v2
    - Attempts to import your **custom template** if you used Custom
    - Imports v1 Injection "system prompt" as v2 Injection content
- **Network**: Port and API keys (if configured)
- **Logging**: logfile enabled, max files, max file size (bytes -> KB/MB/GB)
- **Console**: font size, palette, condump directory
- **Saved Sessions**: Keep Provider Sessions Signed In (mapped from v1 persistent cookies setting)

### Not migrated (or intentionally different)

- **Formatting divider** (v2 has a dedicated divider setting; v1 did not)
- **Name detection behavior toggles** (v2 has multiple name sources; defaults are enabled)
- **Perfect template parity** (the migrator only converts the basic `{name}` / `{role}` / `{content}` placeholders; you still need to verify the final output)

---

## :material-format-text: Mandatory Manual Review

After migration, open v2 **Settings** and review everything, but do not skip this section.

### 1) Formatting: v1 vs v2 template structure

!!! warning "This is the big one"
    v1 and v2 use different template structures. You _**must**_ review your formatting template after migration.

v1 had two templates:

- `formatting.user_template`
- `formatting.char_template`

v2 uses **one** template for all roles:

- `formatting.formatting_template`

Also, placeholder syntax changed:

| v1 placeholder | v2 placeholder | Meaning |
|---|---|---|
| `{name}` | `{{name}}` | Display name for the message |
| `{role}` | `{{role}}` | Display role (`User`, `Character`, `System`) |
| `{content}` | `{{content}}` | Message content |

!!! tip "Multi-line templates"
    In v2 you can use literal `\\n` sequences in the template (they will be turned into real newlines), or just press Enter in the template box.

### 2) Injection: placeholders and v1 compatibility

v2 Injection supports simple name placeholders:

| Placeholder | Replaced with |
|---|---|
| `{{user}}` | Detected user name |
| `{{char}}` | Detected character name |

It also accepts common v1 placeholders for compatibility:

- `{username}` -> `{{user}}`
- `{asstname}` -> `{{char}}`

!!! warning "Still review your injection"
    The migrator only does a basic placeholder conversion. Make sure the final injected text still makes sense for your prompt style and chosen formatting preset.

!!! tip "Where to review"
    - :material-arrow-right: **Settings** → **Formatting** → **Injection** (Position + Content)
    - :material-arrow-right: **Settings** → **Formatting** → **Templates** (Preset + Template + Divider)

### 3) API keys: verify your client still authenticates

If you used API keys in v1, confirm:

- :material-arrow-right: **Settings** → **API Server** → **Security** → **Require API Keys** is set the way you expect
- Your client (e.g. SillyTavern) is sending the key as a Bearer token

### 4) Persistent Sessions

v2 Persistent Sessions uses a Playwright profile folder under (one folder per provider):

```
[config_dir]/playwright_profiles/deepseek/
[config_dir]/playwright_profiles/glm_chat/
```

IntenseRP uses the folder for the currently selected **Provider**.

If your login behavior feels different after migration, review:

- :material-arrow-right: **Settings** → **Provider and Login** → **Sign-In and Accounts** → **Sign In Automatically**
- :material-arrow-right: **Settings** → **Provider and Login** → **Saved Sessions** → **Keep Provider Sessions Signed In**

---

## :material-swap-horizontal: Migrating From IntenseRP API (Manual)

There is no automatic migrator for IntenseRP API configs in v2. The safest path is to configure v2 manually, then copy over the behaviors you care about.

### Recommended mapping

- Want the "classic" IR API look? Use:
    - :material-arrow-right: **Settings** → **Formatting** → **Preset** → **Classic - Name**
- If your old prompts used `DATA1`/`DATA2` naming tags, keep them. v2 can still parse them:
    - :material-arrow-right: **Settings** → **Formatting** → **Name Behavior** → **Classic IntenseRP**
- If your client can send OpenAI `name` fields (or legacy `irp-next` for RossAscends's STMP patcher compat), that is the most reliable path:
    - :material-arrow-right: **Settings** → **Formatting** → **Name Behavior** → **Message Objects**
    - :material-arrow-right: **SillyTavern** → **User Settings** → **Character Names Behavior** → **Message**

### Client endpoint changes

v2 exposes an OpenAI-compatible API under `/v1`, for example:

```
http://127.0.0.1:7777/v1
```

Available models:

Depends on your active provider:

- DeepSeek:
  - `deepseek-auto` (respects v2 settings)
  - `deepseek-chat` (forces DeepThink off)
  - `deepseek-reasoner` (forces DeepThink on)
- GLM Chat:
  - `glm-auto` (respects v2 settings)
  - `glm-chat` (forces Deep Think off)
  - `glm-reasoner` (forces Deep Think on)
- Moonshot:
  - `moonshot-auto` (respects v2 settings)
  - `moonshot-chat` (forces Thinking off)
  - `moonshot-reasoner` (forces Thinking on)

---

## :material-help-circle: Troubleshooting

??? question "The migrator says it can't find 'save' or config.enc / secret.key"
    You must select the **root v1 install folder**, not the `save` folder itself.

    The selected folder must contain:

    - `save/config.enc`
    - `save/secret.key`

??? question "Migration succeeded, but my formatting looks wrong"
    This is the most common issue.

    - v1 templates used `{name}` / `{role}` / `{content}`
    - v2 templates use `{{name}}` / `{{role}}` / `{{content}}`
    - v2 supports `\\n` in templates and dividers for newlines

    Fix it by reviewing :material-arrow-right: **Settings** → **Formatting** → **Templates** (Preset + Template), and update placeholder syntax.

??? question "My injection shows literal {username} or {asstname}"
    v2 supports `{{user}}` and `{{char}}`, and also accepts the v1 placeholders `{username}` / `{asstname}`.

    If you still see them literally, double-check that:

    - Formatting is enabled (or you're looking at the right place in your prompt)
    - The Injection content is not being overwritten by a preset/reset
    - You're saving settings after editing Injection

??? question "My client gets 401 after migration"
    If API keys are enabled, the client must send:

    - `Authorization: Bearer <your-key>`

    Re-check :material-arrow-right: **Settings** → **API Server** → **Security** → **Require API Keys** and the SillyTavern API Key field.


---

<!-- SOURCE: features/accounts.md -->
---
icon: material/account-switch
---

# :material-account-switch: Accounts & Credentials

IntenseRP manages provider logins using an account-based saved-accounts system.

There's nothing to enable - this is the standard way IntenseRP manages credentials now.

You can store **multiple accounts per provider**, let IntenseRP pick one on start, **pin a specific one when you want a predictable startup profile**, and (optionally) **retry a failed request by restarting the browser and rotating to a different identity**.

---

## :material-information: Recommended setup

1. Keep **Persistent Sessions** enabled (it's on by default) so you stay logged in between restarts.
2. If you want auto-login for your provider, enable **Sign In Automatically** and add at least one account in **Saved Accounts**.
3. Keep a backup of your `[config_dir]` (see [Backup & Restore](system.md#backup--restore)).
4. (Optional) Enable:
    - **Prefer the Least Used Account**: spreads usage across accounts
    - **Retry With Another Account**: retries early failures with a rotated identity
    - **Pin** in **Saved Accounts**: forces a specific row to be used on normal startup

---

## :material-lightbulb: The big picture

```mermaid
flowchart TD
    A[Add accounts in Saved Accounts] --> B[Enable Sign In Automatically]
    B --> C[Start provider driver]
    C --> D["An identity is selected<br/>(account + profile)"]
    D --> E[Driver logs in]
    E --> F[API request arrives]
    F --> G[Generate response via provider UI]
    G --> H{Meaningful output?}
    H -->|Yes| I[Forward response to client]
    H -->|No, early failure| J{Retry With Another Account enabled?}
    J -->|No| K[Return error / empty output]
    J -->|Yes| L[Restart driver + rotate identity]
    L --> G
```

Under the hood, accounts are used by the drivers at login time, and by the request retry logic when it decides whether to rotate and try again.

---

## :material-play-circle: Quick setup

1. Open **Settings**.
2. Go to **Provider and Login**.
3. In **Sign-In and Accounts**, (optional) enable **Sign In Automatically**.
4. Open **Saved Accounts** and add one or more accounts for your provider.
5. (Optional) Enable **Prefer the Least Used Account** and/or **Retry With Another Account**.
6. Click **Save**, then **Stop -> Start** the provider driver (so changes take effect).

!!! note "Migration from older versions"
    If you previously used the old per-provider fields (single email/password), IntenseRP automatically imports them into **Saved Accounts** on startup (before you open it).

    If you already have accounts saved for a provider, IntenseRP will not overwrite them with legacy credentials.

### Settings overview

| Setting | Where | What it does |
|---|---|---|
| **Saved Accounts** | Settings -> Provider and Login -> Sign-In and Accounts | Add and manage accounts per provider, including pinning 1 row per provider |
| **Sign In Automatically** | Settings -> Provider and Login -> Sign-In and Accounts | Uses a saved account for login |
| **Prefer the Least Used Account** | Settings -> Provider and Login -> Sign-In and Accounts | Chooses the least recently used account when starting the driver, unless a row is pinned |
| **Retry With Another Account** | Settings -> Provider and Login -> Sign-In and Accounts | On early failures, restarts the driver and retries once with a rotated identity |

---

## :material-account-switch: How account selection works

Accounts are stored per provider (DeepSeek / GLM Chat / Moonshot / QwenLM / Perplexity / Google AI Studio).

When **Sign In Automatically** is enabled, IntenseRP selects an account on driver start and logs in automatically. If it is disabled, you can still log in manually and use **Keep Provider Sessions Signed In** to stay signed in between restarts.

There are basically 3 startup cases:

- If a row is **pinned**, that row wins on normal startup.
- If nothing is pinned and **Prefer the Least Used Account** is disabled, IntenseRP picks a random account from the list.
- If nothing is pinned and **Prefer the Least Used Account** is enabled, IntenseRP prefers the account that was used the longest time ago (accounts that have never been used are preferred first).

This is tracked in an internal "last used" map stored alongside the encrypted credentials.

### Pinning a row

Open the little `...` button on any Saved Accounts row and click **Pin**.

This feature is meant to force a specific account/profile to be used on normal startup. It does not affect the retry logic, so if **Retry With Another Account** is enabled, an early failure can still trigger a rotation away from the pinned row.

The current pinned row (if any) is also indicated in the startup logs with `[PINNED]` next to the profile name, and with a green pin icon in the Saved Accounts list.

!!! note "1 pinned row per provider"
    You can only pin 1 row per provider. Pinning another row automatically unpins the previous one.

---

## :material-cookie: Persistent Sessions (profiles)

Persistent Sessions works the same way as always: it stores a reusable browser profile (cookies, local storage, etc.) so you stay logged in between restarts.

IntenseRP stores one profile per identity (account or manual) under:

```
[config_dir]/playwright_profiles/accounts/deepseek/<hash>/
[config_dir]/playwright_profiles/accounts/glm_chat/<hash>/
[config_dir]/playwright_profiles/accounts/moonshot_kimi/<hash>/
[config_dir]/playwright_profiles/accounts/qwenlm/<hash>/
[config_dir]/playwright_profiles/accounts/perplexity/<hash>/
[config_dir]/playwright_profiles/accounts/aistudio/<hash>/
```

The `<hash>` is derived from your email (SHA-256, truncated). It's only there so your email doesn't show up in folder names.

If no account is selected (for example Auto Login is off / manual login), the profile name falls back to:

```
[config_dir]/playwright_profiles/accounts/<provider>/manual
```

!!! note "Older installs may have Legacy profiles"
    Older versions stored profiles directly under:
    `playwright_profiles/<provider>/`.
    The Settings UI can still list and delete both Legacy and account-based profiles.

---

## :material-refresh: Retry With Another Account

This option is meant to handle cases where a provider fails early and returns no meaningful output (for example, a rate limit / quota style error).

When enabled, each request gets up to **two attempts**. If the first attempt produces no meaningful output, IntenseRP restarts the driver, rotates the identity, and retries once.

!!! note "This restarts the browser"
    The retry is implemented by closing and restarting the provider driver, which means the provider browser window is relaunched.

### What "rotate identity" means

IntenseRP tries two strategies, in this order:

1. Switch to a different **account** (another saved login), if you have more than one.
2. If there's only one account available, create a new **profile slot** for that same account (a fresh browser profile) and restart.

The second option is most useful when **Persistent Sessions** are enabled, because it forces a clean session/profile for the same login.

If a row is pinned, that only affects the normal startup pick. The retry path can still rotate away from it if recovery is needed.

---

## :material-lock: Where account data is stored (and how secure it is)

The Saved Accounts manager stores its data inside your config directory:

```
[config_dir]/accounts/credentials.json.enc
[config_dir]/accounts/usage.json.enc
```

These files are encrypted using the same `settings.key` used for your main settings file:

```
[config_dir]/settings.key
```

!!! note "Security reality check"
    This is encryption-at-rest for the config files, not a password manager. If someone has access to your config directory, they can usually access the key too. Treat `[config_dir]` as sensitive.

---

## :material-chat-alert: Provider notes

**DeepSeek:** if Auto Login is enabled but no DeepSeek accounts are configured, IntenseRP waits for manual login.

**GLM Chat:** IntenseRP can fill email/password, but GLM still requires a CAPTCHA step. Persistent Sessions are strongly recommended so you don't have to repeat the CAPTCHA every start.

**Moonshot:** login is Google-based. Auto Login can try to fill the popup, but Google may still require manual confirmation/challenges depending on your account security settings.

**QwenLM:** standard email/password login. Auto Login can fill credentials automatically.

**Perplexity:** email-code login. Auto Login can fill the email and start the code flow, but you still need to enter the 6-digit code in the browser. Password can be left blank in Saved Accounts.

**Google AI Studio:** Google login with optional credential autofill. Persistent Sessions are strongly recommended because Google may still ask for manual confirmation/challenge steps.

---

## :material-frequently-asked-questions: Quick FAQ

??? question "Where did the provider email/password fields go?"
    Use **Settings -> Provider and Login -> Sign-In and Accounts -> Saved Accounts**.

??? question "Do I need to open Saved Accounts after updating?"
    Usually no. If you had legacy saved credentials, IntenseRP imports them automatically on startup.

??? question "How do I switch accounts?"
    - Enable **Prefer the Least Used Account** to spread usage across accounts, or
    - Pin a specific Saved Accounts row if you want startup to always land on that one, or
    - Use **Switch Account** in the Stop menu, or
    - Enable **Retry With Another Account** so early failures can trigger an automatic rotation.

??? question "Can I see which account is active?"
    There is still no always-visible indicator in the main UI, but startup logs now show the selected profile/email when services launch.

    If the startup choice came from a pinned row, the log line also includes `[PINNED]`.

---

## :material-arrow-right: Related pages

[:material-key: Login & Sessions](login-sessions.md)

[:material-cog: System (config dir, profiles, backups)](system.md)

[:material-bug: Troubleshooting](../hands/troubleshooting.md)


---

<!-- SOURCE: features/formatting.md -->
---
icon: material/format-text
---

# :material-format-text: Formatting

When SillyTavern sends messages to IntenseRP, it doesn't just forward them straight to the active provider. Instead, it squishes everything into a single, neatly formatted prompt that the model can understand better. This page explains how that magic works.

!!! note "Chat route only"
    This formatting pipeline applies to chat-style requests such as `/v1/chat/completions`.

    If you use the legacy `/v1/completions` text-completions route, IntenseRP skips templates, injections, and name scanning there and forwards the raw prompt text instead.

---

## :material-lightbulb: The Big Picture

Here's what happens when you send a message:

```mermaid
flowchart LR
    A[SillyTavern Messages] --> B[Name Detection]
    B --> C[Apply Template]
    C --> D[Join with Divider]
    D --> E[Add Injection]
    E --> F[Send to Provider]
```

1. **Name Detection** - Figure out who's talking (your character, the AI character, etc.)
2. **Apply Template** - Format each message using your chosen template
3. **Join with Divider** - Combine all messages with a separator (usually a newline)
4. **Add Injection** - Optionally prepend or append extra instructions
5. **Send to Provider** - Off it goes!

---

## :material-file-document-edit: Templates

Templates control how each message looks. They use placeholders that get replaced with actual values.

### Placeholders

| Placeholder | What It Becomes |
|-------------|-----------------|
| `{{name}}` | The character's name (e.g., "Sophie", "Jan") |
| `{{role}}` | The role type: "User", "Character", or "System" |
| `{{content}}` | The actual message text |

### Example

Let's say you have a message from your character named "Sophie" that says "Hello there!"

With the template `{{name}}: {{content}}`, it becomes:

```
Sophie: Hello there!
```

With `<{{name}}>{{content}}</{{name}}>`, it becomes:

```xml
<Sophie>Hello there!</Sophie>
```

---

## :material-palette: Presets

Don't want to write your own template? That's fine! I wouldn't either. IntenseRP comes with several built-in presets you can choose from.

![Preset dropdown in Settings](../pics/features/formatting_preset_dropdown.png)

### Classic

The default, simple format. Good for most use cases. Originally used by IntenseRP API.

=== "Classic - Name"

    **Template:** `{{name}}: {{content}}`
    
    **Example output:**
    ```
    Sophie: Hello there!
    Jan: Hey, what's up?
    ```

=== "Classic - Role"

    **Template:** `{{role}}: {{content}}`
    
    **Example output:**
    ```
    Character: Hello there!
    User: Hey, what's up?
    ```

### XML-Like

Wraps messages in XML-style tags. Some models respond well to this structured format.

=== "XML-Like - Name"

    **Template:** `<{{name}}>{{content}}</{{name}}>`
    
    **Example output:**
    ```xml
    <Sophie>Hello there!</Sophie>
    <Jan>Hey, what's up?</Jan>
    ```

=== "XML-Like - Role"

    **Template:** `<{{role}}>{{content}}</{{role}}>`
    
    **Example output:**
    ```xml
    <Character>Hello there!</Character>
    <User>Hey, what's up?</User>
    ```

### Multiline XML-Like

Almost exactly like XML-Like, but with the content placed between opening and closing tags on separate lines. This also matches the old v1 Wrapped/XML-like preset style.

=== "Multiline XML-Like - Name"

    **Template:**
    ```xml
    <{{name}}>
    {{content}}
    </{{name}}>
    ```
    
    **Example output:**
    ```xml
    <Sophie>
    Hello there!
    </Sophie>
    <Jan>
    Hey, what's up?
    </Jan>
    ```

=== "Multiline XML-Like - Role"

    **Template:**
    ```xml
    <{{role}}>
    {{content}}
    </{{role}}>
    ```
    
    **Example output:**
    ```xml
    <Character>
    Hello there!
    </Character>
    <User>
    Hey, what's up?
    </User>
    ```

### Divided

Uses markdown-style headers to separate messages. Visually clear and easy to read.

=== "Divided - Name"

    **Template:** `### {{name}}\n{{content}}`
    
    **Example output:**
    ```markdown
    ### Sophie
    Hello there!
    ### Jan
    Hey, what's up?
    ```

=== "Divided - Role"

    **Template:** `### {{role}}\n{{content}}`
    
    **Example output:**
    ```markdown
    ### Character
    Hello there!
    ### User
    Hey, what's up?
    ```

### Custom

Want to go wild? Select **Custom** and write your own template. Mix and match placeholders however you like!

![Custom template editing](../pics/features/formatting_custom_template.png)

---

## :material-arrow-split-horizontal: Message Divider

The divider is what goes *between* each formatted message. By default, it's just a newline (`\n`), but you can change it to anything.

| Divider | Result |
|---------|--------|
| `\n` (default) | Messages on separate lines |
| `\n\n` | Double-spaced messages |
| `---\n` | Horizontal rules between messages |
| ` ` (space) | All messages on one line (chaos mode) |

!!! tip "Escape Sequences"
    Type `\n` to insert a newline. It'll be converted to an actual line break when formatting. You can just press Enter in the input box too, if you prefer.

---

## :material-account-search: Name Detection

IntenseRP tries to figure out who's who in your conversation. It looks for names in a few different places, depending on what your client sends.

![Name Behavior settings](../pics/features/formatting_name_behavior.png)

### How It Works

IntenseRP checks these sources **in order**:

1. **Message Objects** - The `name` field in each message (or legacy `irp-next` for RossAscends's STMP patcher compat)
2. **IR2 Blocks** - Special tags in system messages
3. **Classic IntenseRP** - Legacy `DATA1`/`DATA2` format

If none of these work, it falls back to generic names: "User" and "Character".

### Message Objects

The OpenAI API format lets you include a `name` field with each message:

```json
{
  "role": "user",
  "name": "Sophie",
  "content": "Hello!"
}
```

When enabled, IntenseRP reads this `name` and uses it for `{{name}}` in your template.

:material-arrow-right: **Settings** → **Formatting** → **Name Behavior** → **Message Objects**

!!! note "STMP patcher compatibility (RossAscends's STMP)"
    If your client (like RossAscends's STMP) sends `irp-next` instead of `name`, IntenseRP treats it exactly like `name` (when Message Objects is enabled).

!!! warning "SillyTavern Setup Required"
    For SillyTavern to actually send these names, you need to configure it:
    
    :material-arrow-right: **SillyTavern** → **User Settings** → **Character Names Behavior** → **Message**
    
    Without this, SillyTavern won't include the `name` field in messages, and IntenseRP won't have anything to detect.

!!! success "Recommended"
    Using Message Objects is the most reliable way to pass character names. If your client supports it, always enable this option first.

### IR2 Blocks

IR2 (short for "IntenseRP 2") is a simple, machine-readable way to embed character names in system messages. It's not a standard - just something I made up to reliably pass names through:

```
[[IR2u]]{{user}}[[/IR2u]]-[[IR2a]]{{char}}[[/IR2a]]
```

This tells IntenseRP that the user is "Sophie" and the AI character is "Jan".

:material-arrow-right: **Settings** → **Formatting** → **Name Behavior** → **IR2 Blocks**

### Classic IntenseRP

The original IntenseRP format from way back:

```
DATA1: "{{char}}" DATA2: "{{user}}"
```

Where `DATA1` is the character name and `DATA2` is the user name. (Yes, it's backwards. Don't ask.)

:material-arrow-right: **Settings** → **Formatting** → **Name Behavior** → **Classic IntenseRP**

!!! note "Priority"
    Methods are checked in order. If Message Objects finds a name, it won't bother checking IR2 or Classic. You can toggle each method on or off depending on what your client sends.

---

## :material-needle: Injection

Sometimes you want to add a little extra instruction to every prompt, like a reminder to stay in character or follow certain rules. That's what injection does.

![Injection settings](../pics/features/formatting_injection.png)

### How It Works

Injection adds your custom text either **before** or **after** all other formatted messages.

| Position | Where It Goes |
|----------|---------------|
| **Before** | At the very beginning of the prompt |
| **After** | At the very end of the prompt |

!!! tip "Injection placeholders"
    Injection content supports these placeholders:

    | Placeholder | Replaced with |
    |---|---|
    | `{{user}}` | Detected user name |
    | `{{char}}` | Detected character name |

    The names come from the same Name Detection system (Message Objects, IR2 blocks, or Classic IntenseRP tags).

### Example

If your injection content is:

```
[Remember: Stay in character at all times]
```

And your position is **Before**, the final prompt looks like:

```
[Remember: Stay in character at all times]
Sophie: Hello there!
Jan: Hey, what's up?
```

### Setting It Up

1. Choose your **Position** (Before or After)
2. Enter your **Content**
3. Save!

!!! tip "Use Cases"
    - Add a "jailbreak" or instruction at the start
    - Append reminders about formatting or behavior
    - Insert context that should always be present

---

## :material-toggle-switch: Disabling Formatting

If you want IntenseRP to pass messages through without any formatting, just turn it off:

:material-arrow-right: **Settings** → **Formatting** → **Apply Formatting** → Off

When disabled, messages are formatted as simple `role: content` pairs:

```
user: Hello there!
assistant: Hey, what's up?
```

---

## :material-frequently-asked-questions: Quick FAQ

??? question "My character names aren't showing up?"
    Make sure at least one name detection method is enabled. If you're using SillyTavern, check that **Character Names Behavior** is set to **Message** in User Settings. Otherwise SillyTavern won't send the names at all.

??? question "Can I use multiple lines in my template?"
    Yes! Use `\n` for newlines in your template. For example: `{{name}}\n{{content}}` puts the name on its own line.

??? question "What if I just want raw messages?"
    Turn off **Apply Formatting** and IntenseRP will pass messages through with minimal processing.

??? question "What's the difference between IR2 and Classic IntenseRP?"
    IR2 is the newer format with XML-like tags (`[[IR2u]]...[[/IR2u]]`). Classic uses `DATA1`/`DATA2` strings. Both do the same thing - they pass character names - but IR2 is cleaner and less likely to be accidentally parsed as content. It's deliberately designed to be written in a way that absolutely no normal user message would ever contain it.

---

## :material-arrow-left: Back to Features

[:material-arrow-left: Features Overview](../features.md)


---

<!-- SOURCE: features/multi-slot-cache.md -->
---
icon: material/layers-triple-outline
---

# :material-layers-triple-outline: Search Older Matching Chats

Search Older Matching Chats is basically **Reuse Matching Chat with a better memory**.

Normally, **Reuse Matching Chat** only remembers the very last prompt/chat it used. With **Search Older Matching Chats** enabled, IntenseRP can keep up to **7** older cached chats around and reuse one of those if the current request matches.

It is **off by default**, and it only works when **Reuse Matching Chat** is also enabled for that provider.

---

## :material-check-decagram: Supported providers

Right now this feature works on:

- DeepSeek
- GLM Chat
- Moonshot / Kimi
- QwenLM

It does **not** work on **Perplexity** or **Google AI Studio** right now.

---

## :material-cog-refresh: How it works

1. IntenseRP still tries the normal **Reuse Matching Chat** flow first.
2. If the current chat is already the right one, it just presses **Regenerate** there like usual.
3. If not, IntenseRP checks the older cached slots for the same prompt + relevant provider state.
4. If it finds a match, it opens that cached chat URL and tries to regenerate there instead.
5. If the regenerate button is missing, that cache entry gets dropped and IntenseRP falls back to sending the request normally.

The cache keeps the **last 7** saved chats per provider/account. When a new one gets added, the oldest one is removed.

If an old cached chat gets reused successfully, it stays where it is. IntenseRP does **not** bump it to the top or reshuffle the cache order.

---

## :material-tune-variant: What counts as a match?

It is not just the prompt text.

IntenseRP also checks the relevant provider-side request state, such as things like:

- the currently selected model (where that provider exposes one)
- whether thinking is enabled
- whether search is enabled
- whether the prompt was sent as a text file

That way it does not accidentally reopen an old chat and regenerate it under the wrong setup.

---

## :material-account-switch: Cache scope

Search Older Matching Chats is scoped **per provider** and **per account**.

That matters because provider chat IDs are usually only valid for the account that created them. A DeepSeek chat from Account A is not something Account B can normally reopen and regenerate.

!!! note "Manual-login fallback"
    When IntenseRP knows which saved account is active, it separates the cache by account email.

    If it cannot know that cleanly (for example a manual-login flow without a saved account), it falls back to the active browser profile instead. That is the safest approximation available across all providers.

---

## :material-alert-outline: DeepSeek special case

DeepSeek has one extra rule here.

If a DeepSeek chat gets content-filtered / censored, IntenseRP does **not** save that chat into the older-chat cache. DeepSeek disables regeneration on censored chats anyway, so keeping those around would just create dead cache entries.

---

## :material-arrow-right: Where to enable it

You enable it in the provider Behavior pages:

- **Provider Behavior** -> **DeepSeek** -> **Search Older Matching Chats**
- **Provider Behavior** -> **GLM Chat** -> **Search Older Matching Chats**
- **Provider Behavior** -> **Moonshot** -> **Search Older Matching Chats**
- **Provider Behavior** -> **QwenLM** -> **Search Older Matching Chats**

And again, it only does anything if **Reuse Matching Chat** is already enabled for that provider.

---

## :material-link-variant: Related pages

- [:material-refresh: DeepSeek Behavior](../providers/deepseek-behavior.md#reuse-matching-chat)
- [:material-refresh: GLM Behavior](../providers/glm-behavior.md#reuse-matching-chat)
- [:material-refresh: Moonshot Behavior](../providers/moonshot-behavior.md#reuse-matching-chat)
- [:material-refresh: QwenLM Behavior](../providers/qwen-behavior.md#reuse-matching-chat)
- [:material-cloud: Provider Support](../advanced/provider-support.md)

---

## :material-arrow-left: Back to Features

[:material-arrow-left: Features](../features.md)


---

<!-- SOURCE: features/chat-auto-deletion.md -->
---
icon: material/delete-clock-outline
---

# :material-delete-clock-outline: Chat Auto-Deletion

## :material-toggle-switch: Delete Chat After Reply

`Delete Chat After Reply` is the setting name. The idea is pretty simple but useful - let IntenseRP use the provider chat for the request, then clean that chat up automatically once the reply is done.

This is meant for people who like the provider browser staying neat instead of filling up with one-off chats all day.

!!! warning "This can be noticeably slower"
    IntenseRP has to do extra browser/API cleanup around every request, so this can slow requests down quite a bit.

---

## :material-check-decagram: Supported providers

Right now this works on:

- DeepSeek
- GLM Chat
- Moonshot / Kimi
- QwenLM

It does **not** apply to **Perplexity** or **Google AI Studio**. Perplexity does not have a stable cleanup path yet, and AI Studio already starts chats with its incognito mode, so there is nothing useful for IntenseRP to auto-delete there.

---

## :material-arrow-right: Where to enable it

You enable it from the provider Behavior page for the provider you are using:

- **Provider Behavior** -> **DeepSeek** -> **Delete Chat After Reply**
- **Provider Behavior** -> **GLM Chat** -> **Delete Chat After Reply**
- **Provider Behavior** -> **Moonshot** -> **Delete Chat After Reply**
- **Provider Behavior** -> **QwenLM** -> **Delete Chat After Reply**

---

## :material-cog-refresh: How it works

After a successful reply finishes, IntenseRP grabs the current provider chat ID and asks the provider to delete that chat.

So that providers don't give us a broken session, IntenseRP creates a new chat right before deleting the old one. That way the session stays alive and we just lose the old chat. If the request is aborted or errors out, IntenseRP leaves the chat alone.

!!! danger "The chat buttons stay in the UI"
    Since we send a constructed request to the provider, the frontend doesn't know the chat was deleted. So the old chat buttons stay there, but they won't work if you click them. Just ignore them, or hit refresh if you want them to disappear.

---

## :material-link-off: On compatibility

This feature does **not** work together with **Reuse Matching Chat** or **Search Older Matching Chats**.

That's not a bug, it's by design. Those features rely on old chats sticking around so IntenseRP can jump back to them, but auto-deletion does the opposite on purpose. So if you turn on auto-deletion, the reuse/search toggles get disabled and vice versa.

---

## :material-shuffle-variant: GLM Repetition Buster

This *does* work with **GLM Chat -> Repetition Buster**.

When GLM sends its throwaway cache-buster prompt, IntenseRP deletes that temporary cache-buster chat as well before sending the real request. So you still get the cache-busting behavior without leaving extra junk behind.

!!! warning "This can make GLM requests even slower"
    The repetition buster already adds extra overhead by sending the cache-buster prompt first, and auto-deletion adds more overhead on top of that by doing extra cleanup after both the cache-buster and the real request. So if you use both, expect GLM requests to be quite a bit slower than usual.

---

## :material-link-variant: Related pages

- [:material-refresh: DeepSeek Behavior](../providers/deepseek-behavior.md#delete-chat-after-reply)
- [:material-refresh: GLM Behavior](../providers/glm-behavior.md#delete-chat-after-reply)
- [:material-refresh: Moonshot Behavior](../providers/moonshot-behavior.md#delete-chat-after-reply)
- [:material-refresh: QwenLM Behavior](../providers/qwen-behavior.md#delete-chat-after-reply)
- [:material-layers-triple-outline: Search Older Matching Chats](multi-slot-cache.md)
- [:material-file-code-outline: Loadouts](../experimental/loadouts.md)

---

## :material-arrow-left: Back to Features

[:material-arrow-left: Features](../features.md)


---

<!-- SOURCE: features/stmp-support.md -->
---
icon: material/account-multiple
---

# :material-account-multiple: STMP Support

IntenseRP can be used as an OpenAI-compatible endpoint for **RossAscends's SillyTavern MultiPlayer (STMP)**.

RossAscends's STMP works fine out of the box, but it currently does **not** send per-message names. That means IntenseRP cannot automatically show the real user/character names unless STMP is patched.

This patcher targets RossAscends's STMP specifically. Other multiplayer projects may have a different code layout.

---

## :material-account-search: Why a patch is needed

IntenseRP can detect names from the standard Chat Completion message object format:

```json
{ "role": "user", "name": "Sophie", "content": "Hello!" }
```

RossAscends's STMP does not include the `name` field, so IntenseRP falls back to generic names ("User" / "Character") unless you use another name-passing method.

---

## :material-puzzle-edit-outline: Using the STMP patcher

1. Open **Help & Extras**
2. Click **STMP Patcher**
3. Select your RossAscends STMP folder (it must contain `server.js`)
4. Confirm the patch
5. Restart STMP

The patcher edits `src/api-calls.js` and creates a backup next to it.

!!! note "Name field compatibility"
    IntenseRP supports both:
    
    - Standard `name`
    - Legacy `irp-next` (used by the v1 patcher)

!!! warning "STMP license"
    RossAscends's STMP is licensed under the GNU AGPL. Patching modifies your local copy. If you run a modified STMP server for other users, make sure you comply with STMP's license requirements.

---

## :material-brush: IntenseRP settings

To make IntenseRP actually use message names:

:material-arrow-right: **Settings** → **Formatting** → **Name Behavior** → **Message Objects**

For more details on name detection, see:

:material-arrow-right: [Formatting → Name Detection](formatting.md#name-detection)


---

<!-- SOURCE: features/login-sessions.md -->
---
icon: material/key
---

# :material-key: Login & Sessions

Managing how you log in to your active provider (DeepSeek / GLM Chat / Moonshot / QwenLM / Perplexity / Google AI Studio) and keeping your session alive between restarts. These two features work together to make your life easier.

---

## :material-login: Auto Login

If you're tired of typing your password every time, auto-login uses a saved account from **Saved Accounts** and enters it automatically when the browser opens.

![Login settings](../pics/getting-started/signin_and_accounts.png)

### Setting It Up

1. Go to **Settings** → **Provider and Login**
2. In **Current Provider**, choose your provider
3. In **Sign-In and Accounts**, toggle on **Sign In Automatically**
4. Open **Saved Accounts** and add an account for your provider
5. Click **Save**

Next time you start IntenseRP, the driver can fill credentials and click login for you.

!!! tip "Multiple accounts / rotation"
    See [:material-account-switch: Accounts & Credentials](accounts.md) for how selection, rotation, and retry-on-failure work.

!!! tip "Want the same startup profile every time?"
    In **Saved Accounts**, use the `...` menu on a row and click **Pin**.

    That tells IntenseRP to start that specific account/profile on the next normal browser launch instead of picking randomly or by least-used.

!!! warning "GLM CAPTCHA"
    GLM Chat requires a CAPTCHA during login. Auto Login can fill your credentials, but you still need to solve the CAPTCHA in the browser window.
    If you don't want to do that every time, enable Persistent Sessions (below).

!!! note "Moonshot login"
    Moonshot uses a Google sign-in popup.
    Auto Login can try to fill the popup automatically, but Google can still require manual confirmation/challenge steps or leave the popup open until you close it yourself.

!!! note "Google AI Studio login"
    Google AI Studio also uses Google sign-in. Auto Login can try to fill the Google flow, but Persistent Sessions are strongly recommended because Google may still require manual confirmation.

!!! note "Perplexity login"
    Perplexity uses email-code login. Auto Login can enter your email and start the code flow, but you still need to type the 6-digit code in the browser window.

### How It Works

When IntenseRP detects you've been redirected to the provider sign-in page:

1. It waits for the login form to appear
2. Fills in your email and password, or just your email for providers that use email-code login
3. Clicks the login button
4. Waits for the redirect back to the chat page

If anything goes wrong (wrong password, captcha, etc.), you'll see an error in the console and can log in manually.

!!! note "Manual Login"
    If Auto Login is disabled, IntenseRP just waits patiently :service_dog: for you to log in yourself. Take your time - it won't time out.

---

## :material-cookie: Persistent Sessions

This one's even better. Instead of logging in every time (even automatically), Persistent Sessions saves your browser profile so you stay logged in between restarts.

!!! note "On by default"
    Persistent Sessions is **enabled by default**. You don't need to do anything to turn it on.

### How It Works

When enabled, IntenseRP uses a "persistent browser context" - basically saving cookies, local storage, and session data to a folder on your computer. Next time you start the app, it loads that profile and you're already logged in.

:material-arrow-right: **Settings** → **Provider and Login** → **Saved Sessions** → **Keep Provider Sessions Signed In**

### Where's the Data Stored?

The browser profile is saved in your config directory (one folder per identity):

```
[config_dir]/playwright_profiles/accounts/<provider>/<identity>/
```

The identity is either:

- a hashed email (when an account is selected), or
- `manual` (when no account is selected).

This folder contains your provider session cookies and browser data. It's automatically created when you first enable Persistent Sessions.

!!! note "Legacy profiles"
    Older versions stored profiles directly under `playwright_profiles/<provider>/`. The Settings UI can still list and delete both Legacy and account-based profiles.

!!! tip "GLM recommendation"
    Persistent Sessions are strongly recommended for GLM Chat, because login requires a CAPTCHA.

!!! tip "Perplexity recommendation"
    Persistent Sessions are strongly recommended for Perplexity, because they reduce how often you need to go through the email-code step.

!!! tip "Best of Both Worlds"
    You can use both features together! Enable Persistent Sessions so you're usually already logged in, and keep Auto Login as a backup for when the session expires.

!!! tip "Pin + Persistent Sessions"
    Pinning works nicely with Persistent Sessions: it makes IntenseRP reopen that account's saved browser profile on startup, which is handy if you want one specific identity to be the default.

---

## :material-delete: Deleting Profiles

If you want to start fresh or log out completely, you can delete a specific saved browser profile (or wipe them all):

- **Delete Profile**: :material-arrow-right: **Settings** → **Provider and Login** → **Saved Sessions** → **Delete Profile** (pick one, click **Delete**)
- **Clear All Profiles**: :material-arrow-right: **Settings** → **Provider and Login** → **Saved Sessions** → **Clear All Profiles**

Deleting a profile folder:

- Removes all cookies and session data
- Logs you out (of that provider, or all providers if you clear all)
- Forces a fresh login next time

!!! warning "This Can't Be Undone"
    Once deleted, you'll need to log in again. If you have Auto Login enabled, this happens automatically. Otherwise, you'll log in manually.

---

## :material-frequently-asked-questions: Quick FAQ

??? question "Do I need both Auto Login and Persistent Sessions?"
    Nope! You can use either one:
    
    - **Just Auto Login**: Logs in fresh every time (slower, but always works)
    - **Just Persistent Sessions**: Stays logged in until the session expires
    - **Both**: Best reliability - persistent session when it works, auto login as fallback

??? question "My session keeps expiring?"
    Provider sessions do expire eventually. If Persistent Sessions isn't keeping you logged in long enough, make sure you also have Auto Login configured as a backup.

??? question "Is my password stored securely?"
    Your credentials are stored locally and encrypted at rest inside your config directory. IntenseRP doesn't send them anywhere except to provider login flows that support credential autofill. If you're concerned, you can skip Auto Login and log in manually each time.

??? question "Can I use this with multiple accounts?"
    Yes. Use **Saved Accounts** to store multiple accounts per provider and rotate between them.
    See [:material-account-switch: Accounts & Credentials](accounts.md).

---

## :material-arrow-left: Back to Features

[:material-arrow-left: Features Overview](../features.md)


---

<!-- SOURCE: features/network-api.md -->
---
icon: material/lan
---

# :material-lan: Network & API

Configure how IntenseRP listens for incoming requests from SillyTavern and other clients. These settings control the port, network accessibility, and authentication.

---

## :material-numeric: Server Port

The port number where IntenseRP's API server listens for requests. Default is `7777`.

:material-arrow-right: **Settings** → **API Server** → **Access** → **Server Port**

![Network settings](../pics/features/api_server.png)

### Changing the Port

If port 7777 is already in use by another application, just pick a different one. Common alternatives are `8080`, `3000`, or any number between `1024` and `65535`.

!!! warning "Update SillyTavern Too"
    If you change the port here, don't forget to update your SillyTavern endpoint to match:
    
    ```
    http://127.0.0.1:YOUR_PORT/v1
    ```

---

## :material-lan-connect: Allow Local Network Access

By default, IntenseRP only accepts connections from your own computer (`localhost` / `127.0.0.1`). Enable LAN availability to let other devices on your network connect.

:material-arrow-right: **Settings** → **API Server** → **Access** → **Allow Local Network Access**

### When to Use This

- Running SillyTavern on a different machine (like a phone or tablet)
- Sharing your IntenseRP instance with others on your home network
- Using a remote desktop or VM setup

### How It Works

| Setting | Server Binds To | Who Can Connect |
|---------|-----------------|-----------------|
| **Off** (default) | `127.0.0.1` | Only this computer |
| **On** | `0.0.0.0` | Any device on your network |

### Finding Your IP

To connect from another device, you'll need your computer's local IP address. On most networks this looks like `192.168.x.x` or `10.x.x.x`.

!!! tip "Show the Server Address in Logs"
    If **Show the Server Address in Logs** is enabled (see below), IntenseRP automatically logs all server addresses to the console when it starts - including your LAN IP. No need to run `ipconfig` or `ip addr`.

=== ":material-microsoft-windows: Windows"

    Open Command Prompt and run:
    ```
    ipconfig
    ```
    Look for "IPv4 Address" under your active network adapter.

=== ":material-linux: Linux"

    Open a terminal and run:
    ```bash
    ip addr
    ```
    Or:
    ```bash
    hostname -I
    ```

Then use that IP in your client's endpoint:
```
http://192.168.1.100:7777/v1
```

!!! tip "Security Note"
    Enabling LAN access means anyone on your local network could potentially use your IntenseRP instance. Consider enabling API keys (below) if you're on a shared network.

---

## :material-monitor-eye: Show the Server Address in Logs

When enabled, IntenseRP prints the server address(es) to the console each time the API server starts. This is on by default.

:material-arrow-right: **Settings** → **API Server** → **Access** → **Show the Server Address in Logs**

With **Allow Local Network Access** off, you'll see:

```
Server running at http://127.0.0.1:7777
```

With **Allow Local Network Access** on, all detected local IPv4 addresses are printed as well:

```
Server running at http://127.0.0.1:7777
Server running at http://192.168.1.100:7777
```

Disable this if you'd rather not have the address logged on every start.

---

## :material-key-variant: Require API Keys

Add an extra layer of security by requiring an API key for all incoming requests. When enabled, clients must include a valid key in the `Authorization` header.

:material-arrow-right: **Settings** → **API Server** → **Security** → **Require API Keys**

### Setting Up API Keys

1. Toggle on **Require API Keys**
2. Add one or more key pairs:

    - **Name**: A label to identify this key (e.g., "SillyTavern", "Phone", "Laptop")
    - **Key**: The actual secret value (make it long and random!)

3. Save your settings

### Using Keys in SillyTavern

In SillyTavern's API connection settings, enter your key in the **API Key** field. SillyTavern will automatically send it as a Bearer token:

```
Authorization: Bearer your-secret-key-here
```

### How Authentication Works

When a request comes in:

1. IntenseRP checks if API keys are enabled
2. If yes, it looks for an `Authorization: Bearer xxx` header
3. It compares the token against your saved keys
4. If there's a match, the request proceeds (and the key name is logged)
5. If not, the request is rejected with a 401 error

!!! note "Multiple Keys"
    You can create multiple keys - one for each device or person. This makes it easy to revoke access for a specific client without affecting others.

---

## :material-api: API Endpoints

IntenseRP exposes an OpenAI-compatible API. Here are the available endpoints:

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/v1/models` | GET | List available models |
| `/v1/chat/completions` | POST | Generate a chat completion |
| `/v1/completions` | POST | Generate a text completion from a raw prompt |

`/v1/completions` is the legacy prompt-based route. Unlike chat completions, it sends your prompt as-is after macro stripping, so chat templates, injections, and name scanning are skipped on purpose.

### Available Models

In normal single-provider mode, `/v1/models` follows the active provider by default.

If you enable **Use Universal Model Names** in **Settings** -> **API Server** -> **Model IDs**, `/v1/models` returns these instead:

| Model ID | Behavior |
|----------|----------|
| `intenserp-auto` | Uses your current provider settings |
| `intenserp-think` | Forces thinking/reasoning on |
| `intenserp-chat` | Forces thinking/reasoning off |

Provider-specific IDs still work either way, and they are still the only valid option in **Providers in Parallel**.

These IDs are behavior presets (modes), not true model selection.

!!! tip "Want the short version?"
    There is a tiny dedicated page for this here: [:material-tag-text-outline: Universal Model Names](universal-model-names.md)

=== ":material-brain: DeepSeek"

    | Model ID | Behavior |
    |----------|----------|
    | `deepseek-auto` | Uses your IntenseRP settings |
    | `deepseek-chat` | Forces DeepThink off |
    | `deepseek-reasoner` | Forces DeepThink on |

=== ":material-chat-processing: GLM Chat"

    | Model ID | Behavior |
    |----------|----------|
    | `glm-auto` | Uses your IntenseRP settings |
    | `glm-chat` | Forces Deep Think off |
    | `glm-reasoner` | Forces Deep Think on |

=== ":material-meteor: Moonshot"

    | Model ID | Behavior |
    |----------|----------|
    | `moonshot-auto` | Uses your IntenseRP settings |
    | `moonshot-chat` | Forces Thinking off |
    | `moonshot-reasoner` | Forces Thinking on |

=== ":material-chat: QwenLM"

    | Model ID | Behavior |
    |----------|----------|
    | `qwen-auto` | Uses your IntenseRP settings |
    | `qwen-chat` | Forces Thinking off |
    | `qwen-reasoner` | Forces Thinking on |

=== ":material-compass: Perplexity"

    | Model ID | Behavior |
    |----------|----------|
    | `perplexity-auto` | Uses your IntenseRP settings |
    | `perplexity-chat` | Forces Thinking off |
    | `perplexity-reasoner` | Forces Thinking on when available |

=== ":material-image-auto-adjust: Google AI Studio"

    | Model ID | Behavior |
    |----------|----------|
    | `aistudio-auto` | Uses your IntenseRP settings |
    | `aistudio-chat` | Suppresses `<think>` output and lowers Thinking Level on supported AI Studio models |
    | `aistudio-reasoner` | Uses your configured Thinking Level and Send Thinking setting |

---

## :material-frequently-asked-questions: Quick FAQ

??? question "What port should I use?"
    Any port between 1024-65535 that isn't already in use. The default `7777` works for most people. Avoid well-known ports like 80, 443, 8080 unless you know what you're doing.

??? question "Can I access IntenseRP from the internet?"
    Not recommended! IntenseRP is designed for local/LAN use. Exposing it to the internet would require port forwarding and proper security measures. If you really need remote access, consider a VPN instead.

??? question "My client can't connect on LAN?"
    Check that:
    
    1. **Allow Local Network Access** is enabled
    2. Your firewall allows connections on the port
    3. You're using the correct local IP (not `localhost`)
    4. Both devices are on the same network

??? question "How do I generate a good API key?"
    Use any password generator or run this in a terminal:
    
    ```bash
    openssl rand -hex 32
    ```
    
    Or just mash your keyboard - as long as it's long and random!

---

!!! tip "Need deeper API details?"
    See [:material-api: API Behavior](../advanced/api-behavior.md) for request flow, streaming, cancellation, and queueing.

---

## :material-arrow-left: Back to Features

[:material-arrow-left: Features Overview](../features.md)


---

<!-- SOURCE: features/universal-model-names.md -->
---
icon: material/tag-text-outline
---

# :material-tag-text-outline: Universal Model Names

This setting gives IntenseRP the same 3 API model IDs in normal single-provider mode, no matter which provider is active. It's **off** by default, since it does get a bit confusing at first, but it can be a nice quality-of-life improvement if you switch providers often or use multiple providers at once.

!!! warning "Providers in Parallel ignores this"
    If you have **Providers in Parallel** enabled, this setting does nothing. You still have to use provider-prefixed model IDs, and `intenserp-*` is invalid.

:material-arrow-right: **Settings** -> **API Server** -> **Model IDs** -> **Use Universal Model Names**

When it's on, `GET /v1/models` returns:

- `intenserp-auto`
- `intenserp-reasoner`
- `intenserp-chat`

So if you switch or hotswap providers, you don't also have to go change the model name in SillyTavern or another client. Nice and boring, in a good way.

Before you use it, though, there are some important things to know:

- Provider-specific IDs like `deepseek-auto` or `glm-chat` still work even when this is enabled.
- `intenserp-reasoner` is the universal version of the normal `*-reasoner` behavior preset.

!!! note "This replaces Better Model Names"
    The old experimental **Better Model Names** setting was removed in `v2.6.3`. This is the replacement.

---

[:material-arrow-left: Network & API](network-api.md)


---

<!-- SOURCE: features/console-logging.md -->
---
icon: material/console
---

# :material-console: Console & Logging

IntenseRP comes with some pretty handy logging features to help you keep an eye on what's happening (and figure out what went wrong when it inevitably does). This page covers the console window, file logging, and how to export logs for debugging.

---

## :material-monitor: The Console Window

The console is a separate window that shows real-time logs with color-coded messages. Very useful for seeing what IntenseRP is up to behind the scenes.

![Console window](../pics/features/console_window.png)

### Enabling the Console

:material-arrow-right: **Settings** → **Logs and Troubleshooting** → **Console Window** → **Open a Console Window**

When you turn this on, a console window pops up showing everything happening in real-time. You can minimize it, but it won't close until you disable it in settings.

!!! tip "When to Use What"

    - **Running from binaries?** Use the console window or file logging as you run in GUI mode.
    - **Running from source?** Terminal logging works great since you already have a terminal open.

### Log Levels

Messages are color-coded so you can spot problems at a glance:

| Level | Color | What It Means |
|-------|-------|---------------|
| :material-circle:{ style="color: #ADB5BD" } **DEBUG** | <span style="color: #ADB5BD">Gray</span> | Detailed internal info (mostly for developers) |
| :material-circle:{ style="color: #66D9EF" } **INFO** | <span style="color: #66D9EF">Cyan</span> | General activity updates |
| :material-circle:{ style="color: #51CF66" } **SUCCESS** | <span style="color: #51CF66">Green</span> | Something completed successfully |
| :material-circle:{ style="color: #FFD43B" } **WARNING** | <span style="color: #FFD43B">Yellow</span> | Something might be off, but not critical |
| :material-circle:{ style="color: #FF6B6B" } **ERROR** | <span style="color: #FF6B6B">Red</span> | Something broke |

### Color Themes

Not a fan of the default colors? Sure then, pick your poison :upside_down:

:material-arrow-right: **Settings** → **Logs and Troubleshooting** → **Console Window** → **Color Theme**

| Palette | Style |
|---------|-------|
| **Modern** | Softer, muted colors (the default) |
| **Classic** | The original IntenseRP API color scheme |
| **Bright** | A brighter, punchier version of Modern |

### Console Appearance

Just a few more tweaks to make it your own:

| Setting | What It Does |
|---------|-------------|
| **Lines to Keep** | How many lines to keep before old ones get trimmed (default: 500) |
| **Text Size** | Text size in the console (default: 10 but I prefer 12) |
| **Wrap Lines** | Soft-wrap long lines to reduce horizontal scrolling |
| **Auto-Scroll** | When to follow new logs: Always / Bottom only / Never |
| **Keep the Console on Top** | Keep the console above other windows |

!!! warning "Keep the Console on Top"
    This can sometimes cause issues on startup - the console might grab focus or get in the way. Only enable it if you really need it.

---

## :material-routes: Log Routing

When the console is enabled, you get some control over where logs end up:

| Setting | What It Does |
|---------|-------------|
| **Also Show Logs in the Main Window** | Shows logs in the Activity Log on the main window |
| **Also Print Logs to the Terminal** | Prints logs to the terminal (useful if you're running from source) |

!!! note
    If the console is disabled, both of these are forced on so you don't miss anything important.

---

## :material-filter: Logging Levels

Each output target has its own minimum severity threshold. Messages below the chosen level are silently dropped for that target, so you can keep your terminal quiet while still logging everything to a file, for example.

:material-arrow-right: **Settings** → **Logs and Troubleshooting** → **Logging Levels**

| Setting | Controls | Default |
|---------|----------|---------|
| **Terminal** | What gets printed to the terminal | Debug |
| **Console Window** | What appears in the console window | Debug |
| **Activity Log** | What shows up in the Activity Log (main window) | Success |
| **Logfiles** | What gets written to log files | Debug |

### Severity Order

Levels are ordered from most verbose to least verbose:

**Debug** → **Success** → **Info** → **Warning** → **Error**

Setting a target to "Warning" means it only receives Warning and Error messages. Setting it to "Debug" means it gets everything.

!!! tip "Practical Defaults"
    The defaults are tuned so the Activity Log stays clean (no debug noise) while everything else captures full detail. If you're hunting a specific issue, try setting the relevant target to Debug temporarily.

---

## :material-file-document: File Logging

But what if you want to keep logs for later? Enter Logfiles - IntenseRP can save logs to timestamped files for you to review or share.

:material-arrow-right: **Settings** → **Logs and Troubleshooting** → **Log to Files** → **Log to Files**

![Logfiles settings](../pics/features/logfiles.png)

### Configuration

| Setting | What It Does | Default |
|---------|-------------|---------|
| **Folder** | Where log files get saved | `logs` |
| **Files to Keep** | How many files to keep before deleting the oldest | 5 |
| **Max File Size** | Maximum size per file before it rotates | 10 MB |

### How Rotation Works

When a log file hits the max size:

1. The current file is closed
2. Old lines get trimmed from the beginning
3. If there are too many files, the oldest one is deleted

This keeps logs from growing indefinitely and eating up your disk space.

### Log File Names

Files get timestamped names:

```
logs/
  log_2025-12-19_11_49_00.txt
  log_2025-12-19_12_15_30.txt
  log_2025-12-19_12_30_05.txt
```

---

## :material-download: Export and Cleanup

Sometimes you need to save whatever's currently in the console - maybe to share with someone or just review later. That's what dumping is for.

### How to Dump

1. Open the console window
2. Hit the **Dump** button in the top-right corner
3. Pick a directory (or it'll use your default dump directory)
4. Done! A file appears with a timestamp: `condump_2100-01-01_00-00-01.txt`

### Dump Settings

:material-arrow-right: **Settings** → **Logs and Troubleshooting** → **Export and Cleanup**

| Setting | What It Does |
|---------|-------------|
| **Ask Before Clearing the Console** | Ask before clearing the console (on by default) |
| **Export Folder** | Default folder for dumps (leave blank to ask each time) |

---

## :material-bug: Bug Report Bundles

!!! warning "This is off by default and requires opt-in"
    The Bug Report feature is disabled by default. You have to enable it in settings to start generating bug report bundles. The internal log and prompt snapshots are NEVER saved with these disabled, and are automatically deleted when you turn the feature off.

If you want something a little more structured than manually collecting logs, there is now a dedicated **Bug Report** tool in **Help & Extras**.

It can bundle together:

- a private internal diagnostics log
- the latest saved prompt snapshots
- a `latest-prompt.txt` shortcut for the newest saved prompt
- metadata files with timestamps

:material-arrow-right: **Settings** -> **Logs and Troubleshooting** -> **Bug Reports**

The Bug Report settings are off by default. You have to opt in to:

- **Keep an Internal Log**
- **Also Save the Last Prompt**

!!! note "Separate from normal logfile settings"
    The private internal diagnostics log is its own thing. It does not depend on the console window or normal **Log to Files** being enabled.

### Privacy and redaction

The bug-report log tries to redact a few common sensitive details automatically before it gets written to disk:

- full URLs are reduced to the scheme + domain
- email addresses become labels like `[email 1]`
- API key names become `[API key name]`
- IPv4 addresses become `XXX.XXX.XXX.XXX` while keeping ports

That helps, but it does **not** make the bundle safe by default. Prompt snapshots are still prompt snapshots, and system paths can still reveal usernames or folder structures. Always review the contents of a bug report bundle before sharing it, and redact anything you don't want to share.

### Where to find it

1. Click **Tools**
2. Click **Bug Report**
3. Pick where to save the `.zip`

:material-arrow-right: [Bug Report tool reference](../util-reference/bug-report.md)

---

## :material-bug: Troubleshooting with Logs

When things go sideways, logs are your best friend. Usually that's where you'll be going to figure out what went wrong.

!!! tip "Want a full troubleshooting checklist?"
    See [:material-bug: Troubleshooting](../hands/troubleshooting.md) for common fixes and how to file a good bug report.

### What to Look For

1. **ERROR messages** - Usually tell you exactly what blew up
2. **WARNING messages** - Might hint at the root cause
3. **Timing** - When did it break? What happened right before?

### Sharing Logs

If you need to share logs with the developer or community:

1. **Create a Bug Report zip**, dump the console, or grab the log file
2. **Review the contents** before sharing (see the big scary warning below)
3. Upload to a paste service or attach to your bug report on GitHub (pretty sure it can handle 15kb of text)

!!! danger "Review Before Sharing!"
    Log files, console dumps, and bug-report bundles can contain sensitive stuff:
    
    - **Your provider email address** (shows up during auto-login)
    - **Your selected startup profile/account** (logged when services launch, with `[PINNED]` if that startup pick was pinned)
    - **File paths** that might reveal your username or folder structure
    - **Message content** in debug logs or saved prompt snapshots
    - **API keys** if you're debugging auth issues
    
    :material-alert::material-alert::material-alert::material-alert: **Always check and redact any personal info before sharing logs publicly!** :material-alert::material-alert::material-alert::material-alert:

### Common Error Patterns

??? example "Browser won't launch"
    Look for errors mentioning:

    - `Failed to launch` - Browser installation issue
    - `chromium` or `playwright` - Missing browser components
    - `ENOENT` - File or directory not found

??? example "Login failing"
    Look for:

    - `sign_in` - Being redirected to login page
    - `Error during auto-login` - Credential or form problems
    - Timeout errors - Page not loading fast enough

??? example "Request errors"
    Look for:
    
    - `HTTP` status codes (401, 403, 500, etc.)
    - `Connection refused` - Server not reachable
    - `Timeout` - Request took too long

---

## :material-format-list-checks: Quick Reference

### Console Settings

| Setting | Default | What It Does |
|---------|---------|-------------|
| Open a Console Window | Off | Shows the console window |
| Also Show Logs in the Main Window | On | Shows logs in main window |
| Also Print Logs to the Terminal | On | Prints to terminal |
| Lines to Keep | 500 | Lines before trimming |
| Text Size | 10 | Console text size |
| Wrap Lines | Off | Soft-wrap long lines |
| Auto-Scroll | Always | Auto-scroll behavior |
| Color Theme | Modern | Color scheme |
| Keep the Console on Top | Off | Keeps console above other windows |

### Logging Levels

| Setting | Default | What It Does |
|---------|---------|-------------|
| Terminal | Debug | Minimum severity for terminal output |
| Console Window | Debug | Minimum severity for the console window |
| Activity Log | Success | Minimum severity for the Activity Log |
| Logfiles | Debug | Minimum severity for log files |

### Logfiles

| Setting | Default | What It Does |
|---------|---------|-------------|
| Log to Files | Off | Saves logs to files |
| Folder | `logs` | Where files go |
| Files to Keep | 5 | Files before rotation |
| Max File Size | 10 MB | Size before rotation |

### Export and Cleanup

| Setting | Default | What It Does |
|---------|---------|-------------|
| Ask Before Clearing the Console | On | Ask before clearing |
| Export Folder | (blank) | Default dump location |

---

## :material-arrow-left: Back to Features

[:material-arrow-left: Features Overview](../features.md)


---

<!-- SOURCE: features/hotswaps.md -->
---
icon: material/swap-horizontal
---

# :material-swap-horizontal: Hotswaps

Hotswaps let you switch between AI providers without opening the Settings window. Instead of navigating to **Provider and Login**, changing **Current Provider**, saving, stopping, and starting again, you can do it all in one or two clicks.

---

## :material-cog-outline: How It Works

![Hotswap Modal](../pics/features/hotswap_modal.png)

When you trigger a Hotswap, IntenseRP shows a small dialog with the providers you're **not** currently using. Pick one, and IntenseRP will:

1. Update your **Provider** setting to the new provider
2. If services are running, automatically restart the browser (stop + start)
3. If services are running, launch the new provider's web UI

That's it. Your other settings (credentials, behavior toggles, etc.) are untouched.

!!! tip "No data loss"
    Hotswapping is equivalent to changing **Current Provider** in Settings and clicking Start again. Your browser profiles, saved accounts, and behavior settings for each provider are preserved.

---

## :material-tune: Hotswap Button Style

You can choose **how** the Hotswap shortcut appears in the UI:

:material-arrow-right: **Settings** -> **Interface** -> **Main Window** -> **Hotswap Button Style**

### Stop Menu (default)

Adds a **Hotswap** option to the chevron dropdown on the **Stop** button - right alongside **Restart** and **Switch Account**.

I personally like this option more, since it keeps all the "big" controls together in one place, but it's a bit less discoverable than the Discrete mode.

### Discrete

Adds a small icon button to the **left of the Help button**. The button shows your current provider's icon:

| Provider | Icon |
|---|---|
| DeepSeek | :material-fishbowl: Whale |
| GLM Chat | Z |
| Moonshot | :material-moon-waning-crescent: Eclipse |
| QwenLM | (whatever the Qwen logo is meant to represent) |
| Perplexity | Perplexity logo |
| Google AI Studio | Sparkle tile |

The button is only visible while services are running. Click it to open the same provider-selection dialog.

### Persistent Discrete

Uses the same small icon button as **Discrete**, but it stays visible even when services are stopped.

- If services are running: behavior is identical to **Discrete** (it restarts to apply the new provider).
- If services are stopped: it just switches your Provider setting (no restart, and it will not start anything).

!!! note "Switching modes"
    Changing **Hotswap Button Style** takes effect immediately (you won't need to restart). If you switch from **Stop Menu** to **Discrete** (or vice versa) while services are running, the UI updates right away. Thanks to the magic of Qt6!

---

## :material-help-circle: FAQ

??? question "Does Hotswap log me out?"
    Not by itself. If you have **Persistent Sessions** enabled, each provider keeps its own browser profile, so switching providers is seamless. If you **don't** have Persistent Sessions, you'll need to log in to the new provider (same as a normal restart with a different provider selected).

??? question "Can I Hotswap while the browser is stopped?"
    By default, no. The Hotswap option only appears when services are running.

    If you set **Hotswap Button Style** to **Persistent Discrete**, the Hotswap button stays visible while stopped and will switch your Provider setting without starting or restarting services.

??? question "What about accounts?"
    Hotswap changes the provider but doesn't rotate accounts/identities.

    If you want to rotate the active identity for the current provider, use **Switch Account** in the chevron menu.
    For selection/rotation behavior, see [:material-account-switch: Accounts & Credentials](accounts.md).

---

## :material-format-list-checks: Quick Reference

| Setting | Where | Default |
|---|---|---|
| **Hotswap Button Style** | Interface -> Main Window | Stop Menu |

| Experience | Location | Visible when |
|---|---|---|
| Stop Menu | Chevron dropdown (Stop button) | Services running |
| Discrete | Small button left of Help | Services running |
| Persistent Discrete | Small button left of Help | Always |

---

## :material-arrow-left: Back to Features

[:material-arrow-left: Features Overview](../features.md)


---

<!-- SOURCE: features/system.md -->
---
icon: material/cog
---

# :material-cog: System

This page covers the "maintenance" side of IntenseRP Next v2: where settings live, how to move/backup them, session/profile management, and how updates work.

---

## :material-cog-outline: Where to Find These Settings

These controls are spread across a few of the newer Settings sections:

- :material-arrow-right: **Settings** → **Provider and Login** → **Saved Sessions** (profiles + session cleanup)
- :material-arrow-right: **Settings** → **Provider and Login** → **Browser Environment** (locale + optional timezone override)
- :material-arrow-right: **Settings** → **Advanced** → **Config Storage** (config directory location)
- :material-arrow-right: **Settings** → **Interface** → **Main Window** / **Updates** (queue panel, hotswap button, version checks)
- :material-arrow-right: **Settings** → **Logs and Troubleshooting** → **Logging Levels** (per-target log severity)

---

## :material-cookie: Persistent Sessions

Persistent Sessions keeps you logged in between restarts by storing a reusable Playwright browser profile (cookies, local storage, etc.).

:material-arrow-right: **Settings** → **Provider and Login** → **Saved Sessions** → **Keep Provider Sessions Signed In**

### How It Works

When enabled, IntenseRP launches Chromium using a **persistent browser context**. The profile is stored inside your config directory:

```
[config_dir]/playwright_profiles/accounts/<provider>/<identity>/
```
The `<provider>` is one of `deepseek`, `glm_chat`, or `moonshot_kimi`. The `<identity>` is either a hashed email (when an account is selected) or `manual` (when no account is selected).

Next time you start the app, it loads that same profile, so you usually won't see a login page at all.

!!! tip "Best Reliability"
    Keep **Auto Login** enabled as a fallback. If your session expires, Persistent Sessions won't help, but Auto Login will still sign you in automatically.

---

## :material-earth: Browser Locale and Timezone

IntenseRP can now nudge provider pages toward a more predictable browser environment at launch time.

:material-arrow-right: **Settings** → **Provider and Login** → **Browser Environment**

There are two knobs here:

- **Preferred Browser Locale** defaults to **English (en-US)**. This uses Playwright's locale emulation, which affects things like `navigator.language`, the `Accept-Language` header, and locale-sensitive formatting.
- **Browser Timezone** is optional and defaults to **System Default**. Right now the built-in override is **New York (`America/New_York`)**.

This is intentionally a best-effort hint. Locale can help with providers that otherwise open in a non-English UI, especially on fresh sessions. IntenseRP requires the locale to be English for all drivers to work (because of some hooks we rely on), so this can be reasonable to set even if you don't care about the locale itself.

!!! warning "It doesn't guarantee a perfect environment"
    - Saved site preferences, account preferences, cookies, or local storage can still override it.
    - Timezone spoofing only changes what the browser reports. It does **not** change your IP geolocation, so forcing the wrong timezone can sometimes make a site more suspicious, not less.

!!! note "Practical recommendation"
    Keeping the locale on **English (en-US)** is pretty reasonable for IntenseRP, because **all** drivers currently expect English UI text anyway. The timezone override is more situational, so it's left off by default.

---

## :material-delete: Delete Profile

If the saved session gets weird (stuck login, expired cookies, endless redirects), Delete Profile lets you remove a specific saved browser profile so you can start fresh.

:material-arrow-right: **Settings** → **Provider and Login** → **Saved Sessions** → **Delete Profile**

What this does:

- Lets you pick a profile from a dropdown:
  - `[Legacy] <Provider>`
  - `[Account] <Provider> - <email>`
- Deletes the selected profile folder under `[config_dir]/playwright_profiles/`
- Logs you out (cookies/local storage are removed)
- Forces a fresh login on next start

!!! warning "This can't be undone"
    Deleting a profile wipes the saved session data. If you don't have Auto Login enabled, you'll need to log in manually next time.

---

## :material-skull-scan: Clear All Profiles

If you want a full reset, Clear All Profiles deletes **all** saved browser profiles (Legacy and Accounts).

:material-arrow-right: **Settings** → **Provider and Login** → **Saved Sessions** → **Clear All Profiles**

What this does:

- Deletes `[config_dir]/playwright_profiles/`
- Logs you out of all providers and saved accounts
- Forces a fresh login on next start

!!! danger "This can't be undone"
    This is a fresh start for Persistent Sessions. If you don't have Auto Login enabled, you'll need to log in manually next time.

---

## :material-folder-cog: Where Settings Live

IntenseRP stores all the important local stuff in a single **config directory**, including:

- `settings.json.enc` - your settings (encrypted at rest)
- `settings.key` - the encryption key used to read/write settings
- `appflags.json.enc` - hidden persistent app flags (encrypted at rest)
- `accounts/` - saved accounts + usage data (encrypted at rest)
- `playwright_profiles/` - browser profiles (Persistent Sessions)

### What is `[config_dir]` exactly?

`[config_dir]` is whatever directory IntenseRP is currently using as its config root. You can change it via **Config Storage Location** (below).

If you want to see the exact active path on disk:

1. Open the folder where the app executable is located
2. Find `config_dir.txt`
3. Open it with Notepad / any text editor

That file contains the active config directory path.

!!! note "Security Reality Check"
    The settings file is encrypted, but the key (`settings.key`) lives right next to it. This protects against casual snooping, but it's not meant as strong protection if someone has access to your files. Treat your config directory as sensitive.

---

## :material-database-cog: Config Storage Location Presets

:material-arrow-right: **Settings** → **Advanced** → **Config Storage** → **Config Storage Location**

This dropdown controls where IntenseRP stores `config_data` (settings, keys, profiles).

| Preset | Typical path | Best for |
|---|---|---|
| **Relative** | Next to the app (`<app-folder>/config_data/`) | Portable installs, USB drives, keep everything in one folder |
| **Windows AppData** | `%APPDATA%\\IntenseRP Next\\config_data\\` | Standard Windows installs, backups via user profile |
| **Linux User Data** | `$XDG_DATA_HOME/IntenseRP Next/config_data/` (or `~/.local/share/...`) | Standard Linux installs |
| **Custom** | You choose | Advanced layouts (separate drive, synced folder, etc.) |

!!! info "OS-specific options"
    You'll only see **Windows AppData** on Windows, and **Linux User Data** on Linux.

---

## :material-truck-fast: Migrating Config Storage

Changing config storage is a little more involved, because IntenseRP needs to move your existing settings/profile to the new location, but luckily it can do that for you automatically.

### Steps

1. Go to **Settings** → **Advanced**
2. Under **Config Storage**, choose a new **Config Storage Location**
3. If you pick **Custom**, set **Custom Config Directory**
4. Click **Save**
5. Confirm the migration prompt

After a successful migration, IntenseRP restarts automatically.

### Important safety behavior

During migration, IntenseRP will:

- Copy the entire current config directory to the new location
- Refuse "dangerous" targets (overlapping folders, filesystem roots, app folder, etc.)
- Refuse non-empty target folders that don't look like an IntenseRP config directory
- Replace the destination contents when it's allowed to proceed

!!! warning "Pick a dedicated folder"
    If you use **Custom**, point it to an empty folder (or a folder that already contains an IntenseRP config). Don't point it at "Documents", "Desktop", or any folder with unrelated files.

---

## :material-content-save: Backup & Restore

IntenseRP Next v2 includes a built-in backup/import tool that packages your active config directory into a `.zip`.

### In-app backup/import (recommended)

1. Open **Help** (main window) -> **Backup / Import Settings**
2. Click **Backup to .zip** and choose a save location
3. To restore, click **Import from .zip** and select your backup zip

After backup/import, settings reload automatically. Import replaces the contents of your active `[config_dir]`.

!!! warning "Import overwrites your current config"
    Import replaces your active config directory contents. Create a backup zip first if you want an easy rollback.

!!! tip "Stop services for reliable imports"
    If Persistent Sessions are enabled and the browser is running, profile files can be in use. Click **Stop** in the main window before importing.

!!! tip "Portable Backups"
    If you use **Relative**, you can usually back up by copying the whole app folder. `config_data/` lives inside it.

### Manual backup (advanced)

1. Close IntenseRP
2. Copy your entire `[config_dir]/` somewhere safe

That backup includes your settings, API keys, and (if enabled) your persistent browser profile.

### Manual restore (advanced)

1. Close IntenseRP
2. Replace the contents of your active `[config_dir]/` with the backup

---

## :material-format-list-bulleted: Request Queue Preview

If you have requests piling up or taking a while, this panel can help you see what's going on.

:material-arrow-right: **Settings** → **Interface** → **Main Window** → **Show the Request Queue Panel**

For what it shows (and why requests queue in the first place), see [:material-api: API Behavior](../advanced/api-behavior.md#request-queue-preview).

It also includes 2 quick actions at the bottom:

- **Stop** (square) - abort the current request and disconnect the client
- **Clear Queue** (trash) - cancel everything queued after the current request

---

## :material-filter: Logging Levels

Also under **Logs and Troubleshooting**, you can set a minimum severity threshold for each logging target (**Terminal**, **Console Window**, **Activity Log**, **Logfiles**) independently.

:material-arrow-right: **Settings** → **Logs and Troubleshooting** → **Logging Levels**

For full details and the severity order, see [:material-console: Console & Logging - Logging Levels](console-logging.md#logging-levels).

---

## :material-update: Updates

:material-arrow-right: **Settings** → **Interface** → **Updates**

![Application settings](../pics/features/updates.png)

### How the update check works

When you check for updates, IntenseRP downloads the latest `version.json` from GitHub.

`version.json` is a JSON object with 4 keys:

- `version` - SemVer-style version string
- `aua` - whether the update is auto-updateable (`true`/`false`)
- `severity` - 1-4 (`optional`, `normal`, `important`, `critical`)
- `pu` - post-update button mode: `survey`, `discord`, or `none`

IntenseRP compares only `version` to decide if an update is available. `aua` can disable Auto-Update for specific releases. `pu` only affects the button shown after the updated app starts.

For the project's same-version hotfix tags, the checker treats the suffixes as release steps in this order: plain release -> `-update`/`-major` -> `-patch` -> `-revN`.

!!! note "Requires internet access"
    If GitHub is blocked (network restrictions, firewall, captive portal), update checks will fail.

### If an update is available

You'll get an "Update Available" dialog and can choose a method based on how you installed the app:

- **Auto-Update** - available only in packaged builds on Windows/Linux
- **Git** - available only when running from source (a git checkout)

=== ":material-download: Auto-Update"

    - Downloads the release archive
    - Stages an update payload
    - Runs a small updater and restarts the app

    !!! warning "Not available on source runs"
        If you're running `python main.py`, Auto-Update is disabled.

=== ":material-git: Git"

    Close the app, then update from your repo folder:

    ```bash
    git pull
    # NOTE: If you use a virtual environment, activate it first
    source venv/bin/activate
    # END NOTE
    pip install -r requirements.txt
    python main.py
    ```

    !!! warning "Not available in the .exe/.zip build"
        Packaged builds don't include a git checkout, so Git updating is disabled there.

### Debug: `--fakeUpdate`

You can force-show the "Update Installed" dialog (without actually installing an update) by launching IntenseRP with:

```bash
--fakeUpdate
```

=== ":material-microsoft-windows: Packaged build (Windows)"

    ```powershell
    .\\intenserp-next-v2.exe --fakeUpdate
    ```

=== ":material-linux: Packaged build (Linux)"

    ```bash
    ./intenserp-next-v2 --fakeUpdate
    ```

=== ":material-language-python: Source run"

    ```bash
    python main.py --fakeUpdate
    ```

---

## :material-bug: Troubleshooting

!!! tip "More issues?"
    See [:material-bug: Troubleshooting](../hands/troubleshooting.md) for a broader checklist (network, auth, provider issues, and bug report info).

??? question "Persistent Sessions is enabled, but I still get logged out"
    Provider sessions can expire. If it happens frequently:

    - Enable **Sign In Automatically** as a fallback (:material-arrow-right: **Settings** → **Provider and Login** → **Sign-In and Accounts**)
    - Use **Delete Profile** (or **Clear All Profiles**) if the stored profile is corrupted or stuck

??? question "Config migration failed / was refused"
    Common reasons:

    - The target folder is not empty and doesn't look like an IntenseRP config directory
    - The target is a filesystem root (e.g. `C:\\`, `/`)
    - The target overlaps the current config directory
    - The target contains (or is) the app folder

    Fix:

    - Choose a new empty folder for **Custom**
    - Or choose **Relative / AppData / Linux User Data**

??? question "After changing Config Storage Location, my settings look reset"
    That usually means IntenseRP is now pointing at a *new* (empty) config directory.

    - Check `config_dir.txt` to confirm the active path
    - Switch back to the previous config storage location
    - Or restore your backup into the active `[config_dir]`

??? question "Update checks always fail"
    - Make sure you have internet access
    - Check that GitHub isn't blocked by your network/firewall
    - Try again later (GitHub can rate-limit or temporarily error)

---

## :material-format-list-checks: Quick Reference

| Item | Where it lives |
|---|---|
| Active config directory pointer | `<app-folder>/config_dir.txt` |
| Encrypted settings file | `[config_dir]/settings.json.enc` |
| Settings encryption key | `[config_dir]/settings.key` |
| Encrypted app flags file | `[config_dir]/appflags.json.enc` |
| Persistent browser profile | `[config_dir]/playwright_profiles/accounts/<provider>/<identity>/` |

---

## :material-arrow-left: Back to Features

[:material-arrow-left: Features Overview](../features.md)


---

<!-- SOURCE: providers/deepseek-behavior.md -->
---
icon: providers/deepseek
---

# :providers-deepseek: DeepSeek Behavior

This page covers the toggles and options that control how IntenseRP interacts with DeepSeek. Most of these are simple on/off switches, but a few have some nuance worth knowing about.

---

## :material-head-cog: DeepThink

DeepThink is DeepSeek's reasoning mode. When enabled, the model "thinks through" problems step-by-step before giving you an answer. This can make responses smarter and more thorough, but also slower and sometimes changes the tone. (for better or worse!)

### Enable DeepThink

Toggles the DeepThink button in DeepSeek's interface.

:material-arrow-right: **Settings** → **Provider Behavior** → **DeepSeek** → **Enable DeepThink**

### Send DeepThink

When enabled, the model's thinking process is included in the response, wrapped in `<think>` tags:

```
<think>
Let me consider how to approach this...
The user seems to want a casual conversation.
I should respond in a friendly way.
</think>

Hey! What's up?
```

If disabled, you only get the final response - the thinking happens behind the scenes but isn't sent to SillyTavern.

:material-arrow-right: **Settings** → **Provider Behavior** → **DeepSeek** → **Send DeepThink**

### Model Override

You can also control DeepThink per-request using the model name in SillyTavern:

| Model Name | Behavior |
|------------|----------|
| `deepseek-auto` | Uses your IntenseRP settings |
| `deepseek-chat` | Forces DeepThink **off** |
| `deepseek-reasoner` | Forces DeepThink **on** |

This is handy if you want to quickly switch modes without digging into settings.

---

## :material-magnify: Search

Toggles DeepSeek's web search feature. When enabled, the model can look things up online to provide more accurate or up-to-date information.

:material-arrow-right: **Settings** → **Provider Behavior** → **DeepSeek** → **Enable Search**

!!! note
    Search results aren't directly included in the response - the model just uses them to inform its answer. You won't see citations or links unless the model decides to include them.

---

## :material-file-upload: File Upload Mode

Instead of typing your message into DeepSeek's chat box, IntenseRP can upload it as a text file attachment. This is useful for very long prompts that might hit DeepSeek's input limits.

:material-arrow-right: **Settings** → **Provider Behavior** → **DeepSeek** → **Send As Text File**

### File Upload Timeout

When uploading files, DeepSeek takes a moment to process them before the send button becomes active. This setting controls how long IntenseRP waits (in seconds) before giving up.

:material-arrow-right: **Settings** → **Provider Behavior** → **DeepSeek** → **File Upload Timeout**

Default is 15 seconds, which should be plenty for most cases. Increase it if you're on a slow connection/PC or uploading very large prompts.

---

## :material-timer-sand: First Chunk Timeout

This controls how long IntenseRP waits for DeepSeek's response stream to actually start after the request has been sent.

:material-arrow-right: **Settings** -> **Provider Behavior** -> **DeepSeek** -> **First Chunk Timeout (s)**

Default is 45 seconds.

If DeepSeek is being slow to wake up, or your machine/browser is not the fastest, raising this can help avoid false timeout errors.

!!! note
    This timeout is mainly about the start of the response stream, not the full generation time. Once the stream is active, the normal idle timeout logic takes over.

---

## :material-shield-off: Anti-Censorship

DeepSeek has a content filter that sometimes triggers with a "Sorry, that's beyond my current scope" message. When Anti-Censorship is enabled, IntenseRP catches this and terminates the response cleanly instead of letting the refusal message through.

:material-arrow-right: **Settings** → **Provider Behavior** → **DeepSeek** → **Anti-Censorship**

!!! warning "What It Doesn't Do"
    This doesn't bypass the filter or unblock content. It just hides the refusal message. In 99.9% of cases, it will only happen at the end of a response, meaning you'll get the entire answer anyway.

### How It Works

When IntenseRP detects a `CONTENT_FILTER` status in the response stream:

1. It stops processing the response
2. Closes any open `<think>` tags (if DeepThink was active)
3. Signals the response as complete
4. The refusal message never reaches SillyTavern

---

## :material-refresh: Reuse Matching Chat

When you send the exact same prompt twice in a row, IntenseRP can regenerate the previous response instead of creating a brand new chat. This keeps things tidy and can sometimes give you a different (hopefully better) answer.

:material-arrow-right: **Settings** → **Provider Behavior** → **DeepSeek** → **Reuse Matching Chat**

### How It Works

1. IntenseRP caches the last prompt you sent (plus the effective DeepSeek settings used for it)
2. When a new request comes in, it compares the prompt and settings against the cache
3. If they match, it clicks the "Regenerate" button instead of starting fresh
4. If they don't match (or the button isn't available), it creates a new chat as usual

!!! note "Settings Changes"
    If you change DeepThink, Search, or Send As Text File, IntenseRP will start a new chat even if the prompt is identical. This makes sure the new settings actually apply to the request.

!!! tip "Swipe in SillyTavern"
    This is especially useful with SillyTavern's "swipe" feature. Each swipe sends the same prompt again, and **Reuse Matching Chat** makes sure you're regenerating rather than cluttering up DeepSeek with duplicate chats.

!!! note "Censorship"
    DeepSeek automatically disables the regenerate button if the last response was censored. In that case, **Reuse Matching Chat** won't work, and IntenseRP will start a new chat instead.

!!! tip "Search Older Matching Chats"
    If you want **Reuse Matching Chat** to remember more than just the latest chat, enable **Provider Behavior** -> **DeepSeek** -> **Search Older Matching Chats** as well.

    It keeps up to 7 older cached DeepSeek chats per account, and if one of them matches the current prompt/settings, IntenseRP can reopen that chat and regenerate there instead.

    DeepSeek censorship still blocks this. If a chat gets content-filtered, IntenseRP skips saving it to the multi-slot cache.

---

## :material-delete-clock-outline: Delete Chat After Reply

If you want DeepSeek's own chat list to stay cleaner, IntenseRP can delete the completed DeepSeek chat after a successful reply finishes.

:material-arrow-right: **Settings** -> **Provider Behavior** -> **DeepSeek** -> **Delete Chat After Reply**

!!! warning "Slower requests"
    This adds extra cleanup work after each request, so it can slow requests down quite a bit.

!!! note "No chat reuse here"
    This does **not** work together with **Reuse Matching Chat** or **Search Older Matching Chats**.

    If you enable auto-deletion, IntenseRP has to throw the chat away on purpose, so there is nothing left to regenerate later.

See also: [:material-delete-clock-outline: Chat Auto-Deletion](../features/chat-auto-deletion.md)

---

## :material-code-tags: Per-Message Macros

You can add simple `[[...]]` macros to the *latest* user message in SillyTavern to override certain DeepSeek Behavior settings for that request only.

All macros are stripped from the message before sending it to DeepSeek.

| Macro | Effect |
|------|--------|
| `[[think]]`, `[[r1]]` | Force DeepThink on |
| `[[nothink]]`, `[[r0]]` | Force DeepThink off |
| `[[search]]` | Force Search on |
| `[[nosearch]]` | Force Search off |
| `[[file]]` | Force Send As Text File on |
| `[[nofile]]` | Force Send As Text File off |

!!! note "Scope"
    Only macros from the latest user message apply. They do not persist across requests.

---

## :material-format-list-checks: Quick Reference

| Setting | What It Does | Default |
|---------|--------------|---------|
| **Enable DeepThink** | Toggles reasoning mode | Off |
| **Send DeepThink** | Includes thinking in response | Off |
| **Enable Search** | Allows web search | Off |
| **Send As Text File** | Uploads prompt as .txt | Off |
| **File Upload Timeout** | Seconds to wait for upload | 15 |
| **First Chunk Timeout** | Seconds to wait for the response stream to start | 45 |
| **Anti-Censorship** | Hides refusal messages | Off |
| **Reuse Matching Chat** | Regenerates on duplicate prompts | Off |
| **Delete Chat After Reply** | Deletes the completed DeepSeek chat after a successful reply | Off |

---

## :material-arrow-left: Back to Providers

[:material-arrow-left: Providers Overview](../providers.md)


---

<!-- SOURCE: providers/glm-behavior.md -->
---
icon: providers/zai
---

# :providers-zai: GLM Behavior

This page covers the toggles and options that control how IntenseRP interacts with **GLM Chat** (chat.z.ai).

!!! warning "Beta quality"
    The GLM driver is still somewhat beta-like. It is mostly usable for daily driving, but you may occasionally run into quirks or instability. For a deep dive into known quirks and timing settings, see [:material-wrench-clock: GLM Quirks](../advanced/glm-quirks.md).

---

## :material-tune: Modes (model IDs)

In IntenseRP Next v2, the `model` you select in SillyTavern is mostly a **mode selector**, not a true model picker.

For GLM, these model IDs map to simple behavior presets:

| Model ID | Behavior |
|---|---|
| `glm-auto` | Uses your IntenseRP settings |
| `glm-chat` | Forces Deep Think **off** and never emits `<think>` |
| `glm-reasoner` | Forces Deep Think **on** (Send Deep Think follows your setting) |

!!! note "About real GLM model selection"
    IntenseRP can also switch GLM's *real* model picker in the web UI.

    :material-arrow-right: **Settings** -> **Provider Behavior** -> **GLM Chat** -> **Model**

    Supported options:

    - **GLM-5.1** (recommended for rp)
    - **GLM-5-Turbo**
    - **GLM-5V-Turbo**
    - **GLM-5**
    - **GLM-4.7**

    Right now, **GLM-5V-Turbo** is also the only GLM model where IntenseRP exposes the separate **Enable Tools** toggle. On other GLM models, that setting is forced off.

    !!! warning "Fallback behavior"
        If your selected model is not present in the dropdown (UI changes / rollout), IntenseRP logs a warning and selects the **first available** model instead.

---

## :material-head-cog: Deep Think

Deep Think is GLM's reasoning mode. When enabled, GLM produces an internal reasoning trace before (or alongside) the final answer.

### Enable Deep Think

Toggles the Deep Think button in GLM's interface.

:material-arrow-right: **Settings** -> **Provider Behavior** -> **GLM Chat** -> **Enable Deep Think**

### Send Deep Think

When enabled, IntenseRP includes GLM's reasoning in the response, wrapped in `<think>` tags.

:material-arrow-right: **Settings** -> **Provider Behavior** -> **GLM Chat** -> **Send Deep Think**

---

## :material-magnify: Search

GLM Chat Search can be toggled via IntenseRP.

GLM streams internal tool/search payloads into the same response stream (wrapped in `<glm_block>...</glm_block>`). IntenseRP parses these blocks and forwards search queries and results in clean Markdown (inside the thinking block if Send Deep Think is enabled, or as standard blockquotes if disabled) so they do not break client markdown parsers.

:material-arrow-right: **Settings** -> **Provider Behavior** -> **GLM Chat** -> **Enable Search**

---

## :material-wrench: Tools

Some GLM models now expose a separate **Tools** button next to **Search** and **Deep Think**.

IntenseRP supports that toggle too, but currently only on **GLM-5V-Turbo**. If you pick any other GLM model, **Enable Tools** is automatically forced off instead of pretending everything is fine and then wandering into the UI looking confused.

:material-arrow-right: **Settings** -> **Provider Behavior** -> **GLM Chat** -> **Enable Tools**

!!! warning "Very heavily recommended to leave off"
    Leave **Enable Tools** disabled unless you are intentionally poking at it.

    GLM's Tools UI is still unstable, and IntenseRP does **not** support those tool outputs yet. The toggle exists mostly so advanced users can experiment, not because this is a polished or recommended workflow.

!!! note "Separate from Search"
    **Enable Tools** is its own toggle. It does not replace **Enable Search**, and turning on one does not automatically turn on the other.

!!! note "Loadout-aware"
    This setting works with **Loadouts** just like the other GLM Behavior fields. If a loadout enables Tools but the selected GLM model does not support it, IntenseRP still forces it back off at runtime.

---

## :material-calculator: Count Tokens

GLM's backend reports token usage near the end of a response stream. When enabled, IntenseRP captures these values and returns them in the OpenAI-style `usage` fields (`prompt_tokens`, `completion_tokens`, `total_tokens`). This is enabled by default.

:material-arrow-right: **Settings** -> **Provider Behavior** -> **GLM Chat** -> **Count Tokens**

!!! note "Caching"
    Sometimes GLM reports cached prompt tokens as `usage.prompt_tokens_details.cached_tokens`.

---

## :material-file-upload: File Upload Mode

Instead of typing your message into GLM's chat box, IntenseRP can upload it as a text file attachment. This is useful for very long prompts that might hit input limits.

:material-arrow-right: **Settings** -> **Provider Behavior** -> **GLM Chat** -> **Send As Text File**

### File Upload Timeout

When uploading files, GLM can take a moment before the send button becomes active. This setting controls how long IntenseRP waits (in seconds) before giving up.

:material-arrow-right: **Settings** -> **Provider Behavior** -> **GLM Chat** -> **File Upload Timeout**

Default is 15 seconds. Increase it if you're on a slow connection/PC or uploading very large prompts.

### Text File Filler

GLM won't let you send a file with an empty textbox as it needs *some* text alongside it. By default IntenseRP pastes a single `.` (dot) as filler, but you can change this to whatever you want.

:material-arrow-right: **Settings** -> **Provider Behavior** -> **GLM Chat** -> **Text File Filler**

This setting only appears when **Send As Text File** is enabled.

---

## :material-refresh: Reuse Matching Chat

Reuse Matching Chat tries to keep chats tidy: when you send the exact same prompt twice in a row, IntenseRP clicks GLM's "Regenerate" instead of creating a brand new chat. This is done with the goal of reducing clutter in the chat history and generally just speeding up the workflow.

:material-arrow-right: **Settings** -> **Provider Behavior** -> **GLM Chat** -> **Reuse Matching Chat**

!!! note "Pick one"
    On GLM, you can use either **Reuse Matching Chat** (+ optional **Search Older Matching Chats**) or **Repetition Buster**.

    They are opposite strategies, so IntenseRP only uses one of them at a time.

!!! warning "Known issue (GLM)"
    Reuse Matching Chat is currently unreliable with GLM Chat. The option may error out even though your request still completes normally.

    If you want to experiment with it anyway, try enabling **Refresh After Generation** under **Settings -> Provider Behavior -> GLM Chat -> Quirks**. This reloads the page after each response and can sometimes restore the UI state so Regenerate becomes available again.

!!! tip "Search Older Matching Chats"
    GLM also supports **Provider Behavior** -> **GLM Chat** -> **Search Older Matching Chats**.

    That lets IntenseRP keep up to 7 older cached GLM chats per account and try reopening one of those when the current prompt matches.

    Same point as above, though: if GLM's regenerate UI is being annoying that day, **Search Older Matching Chats** inherits the same annoyance because it still depends on the Regenerate button working.

### :material-shuffle-variant: Repetition Buster

Repetition Buster is basically the opposite of **Reuse Matching Chat**.

Instead of trying to reuse the same chat, IntenseRP checks whether the current prompt matches the **immediately previous** one for the active GLM account/profile. That last-prompt memory is kept across restarts, because GLM's own caching can survive them too. If it matches, IntenseRP opens a throwaway fresh chat, sends a random **128-character** string there, and then opens another fresh chat for your real prompt.

That random string is just a cache buster. The whole idea is to disturb GLM's context caching before the real request goes out, which can help if you're worried about suspiciously repetitive duplicate generations.

:material-arrow-right: **Settings** -> **Provider Behavior** -> **GLM Chat** -> **Repetition Buster**

!!! note "No Search Older Matching Chats here"
    **Search Older Matching Chats** only works with **Reuse Matching Chat**, because it reopens an older chat and presses **Regenerate** there.

    Repetition Buster does the opposite. It intentionally burns one throwaway chat and then starts another brand new one for the real request.

---

## :material-delete-clock-outline: Delete Chat After Reply

If you want GLM's chat history cleaned up automatically, IntenseRP can delete the completed GLM chat after a successful reply finishes.

:material-arrow-right: **Settings** -> **Provider Behavior** -> **GLM Chat** -> **Delete Chat After Reply**

!!! warning "Slower requests"
    This adds extra cleanup work after each request, so it can slow requests down quite a bit.

!!! note "No Reuse Matching Chat here"
    This does **not** work together with **Reuse Matching Chat** or **Search Older Matching Chats**.

!!! tip "Repetition Buster still works"
    GLM's **Repetition Buster** is still compatible with this.

    IntenseRP deletes the temporary cache-buster chat too before it sends the real request.

See also: [:material-delete-clock-outline: Chat Auto-Deletion](../features/chat-auto-deletion.md)

---

## :material-key: Login notes (CAPTCHA)

GLM requires a CAPTCHA during login. Even with Auto Login enabled, you must complete the CAPTCHA in the browser window, since it's not really possible to reliably automate that step.

!!! tip "Use Persistent Sessions"
    Persistent Sessions are strongly recommended for GLM. They help you avoid solving the CAPTCHA on every start.

See: [:material-key: Login & Sessions](../features/login-sessions.md)

---

## :material-translate: UI language requirement

The GLM driver currently expects the GLM web UI language to be English (`en-US`). If GLM is set to another language, IntenseRP may fail to find buttons/toggles reliably.

If you see a warning about GLM UI language:

1. Change GLM language to **English (en-US)** in the GLM browser window
2. Reload the page (F5 / Ctrl+R)
3. Retry / restart the browser from IntenseRP if needed

---

## :material-code-tags: Per-message macros

You can add simple `[[...]]` macros to the *latest* user message in SillyTavern to override certain GLM Behavior settings for that request only.

All macros are stripped from the message before sending it to GLM.

| Macro | Effect |
|------|--------|
| `[[think]]`, `[[r1]]` | Force Deep Think on |
| `[[nothink]]`, `[[r0]]` | Force Deep Think off |
| `[[search]]` | Force Search on |
| `[[nosearch]]`, `[[no_search]]` | Force Search off |
| `[[tool]]`, `[[tools]]` | Force Tools on |
| `[[notool]]`, `[[notools]]`, `[[no_tool]]`, `[[no_tools]]` | Force Tools off |
| `[[file]]` | Force Send As Text File on |
| `[[nofile]]` | Force Send As Text File off |

!!! note "Search macros"
    Search macros like `[[search]]` / `[[nosearch]]` override the **Enable Search** setting for that request only.

!!! note "Tools macros"
    Tools macros only do anything on **GLM-5V-Turbo**. On unsupported GLM models, IntenseRP ignores the request and keeps Tools off.

!!! note "Scope"
    Only macros from the latest user message apply. They do not persist across requests.

---

## :material-wrench-clock: Quirks & Timing

GLM has a few quirks worth knowing about, that could look as broken (but really they can be pretty easy to work around). These are covered briefly on this page (see individual sections above), but if you want the full picture including all the timing knobs and workarounds:

:material-arrow-right: [:material-wrench-clock: GLM Quirks (full page)](../advanced/glm-quirks.md)

---

## :material-format-list-checks: Quick Reference

| Setting | What It Does | Default |
|---------|--------------|---------|
| **Model** | Selects GLM's real model picker (UI) | GLM-5 |
| **Enable Deep Think** | Toggles GLM reasoning mode | Off |
| **Send Deep Think** | Includes thinking in response | Off |
| **Count Tokens** | Returns token usage in API responses | On |
| **Enable Search** | Enables GLM search | Off |
| **Enable Tools** | Enables GLM's separate Tools button on GLM-5V-Turbo | Off |
| **Send As Text File** | Uploads prompt as .txt | Off |
| **File Upload Timeout** | Seconds to wait for upload | 15 |
| **Text File Filler** | Text pasted alongside the uploaded file | `.` |
| **Reuse Matching Chat** | Regenerates on duplicate prompts | Off (unstable for GLM) |
| **Delete Chat After Reply** | Deletes the completed GLM chat after a successful reply | Off |
| **Repetition Buster** | Sends a throwaway cache-buster prompt before duplicate prompts | Off |
| **First Chunk Timeout** | Seconds to wait for the response stream to start | 45 |
| **Refresh After Generation** | Reloads the GLM page after each response | Off |

---

## :material-arrow-left: Back to Providers

[:material-arrow-left: Providers Overview](../providers.md)


---

<!-- SOURCE: providers/moonshot-behavior.md -->
---
icon: providers/moonshot
---

# :providers-moonshot: Moonshot Behavior

This page covers the toggles and options that control how IntenseRP interacts with **Moonshot** (`kimi.com`).

!!! note "Model IDs"
    Moonshot exposes three API behavior presets:
    `moonshot-auto`, `moonshot-chat`, and `moonshot-reasoner`.
    These are behavior modes, not separate backend model selection.

---

## :material-login: Authentication

Kimi uses a Google sign-in popup rather than a normal in-page email/password form.

IntenseRP can now try a best-effort **Auto Login** flow there by pasting your saved Google email/password into the popup and pressing `Enter` between steps.

That said, Google is still Google. It may decide to ask for extra confirmation, show an account chooser, demand 2FA, or just leave the popup hanging there. When that happens, IntenseRP falls back to manual completion and waits for you to finish the flow.

**Persistent Sessions are still strongly recommended.** If your Google session stays alive, Kimi becomes much less annoying to use.

!!! info "Multiple profiles"
    There's rate limiting as well, so you can still set up multiple Kimi accounts/profiles.

    Open **Settings -> Provider and Login -> Sign-In and Accounts -> Saved Accounts** and add multiple accounts under Moonshot.

    IntenseRP uses those values for Moonshot's Google popup Auto Login when **Auto Login** is enabled, and each row also gets its own browser profile/session.

    You may wish to log in with different Google accounts in each profile to further reduce the risk of rate limits.

## :material-head-cog: Thinking

Kimi exposes reasoning through model mode selection in the web UI.

### Enable Thinking

Switches Kimi to **K2.6 Thinking** before sending a request.
When disabled, IntenseRP switches to **K2.6 Instant**.

:material-arrow-right: **Settings** -> **Provider Behavior** -> **Moonshot** -> **Enable Thinking**

### Send Thinking

When enabled, reasoning content is included in API output, wrapped in `<think>` tags.
When disabled, only final answer text is forwarded.

:material-arrow-right: **Settings** -> **Provider Behavior** -> **Moonshot** -> **Send Thinking**

!!! warning "Model downgrading"
    As part of a paywall strategy, Kimi will downgrade to K2.6 Instant (if you're on their Free plan) when you enable Thinking mode. This is a provider-side change and not something IntenseRP can control. They say it's because of high demand, but really it probably just means they're trying to force you to pay `¯\_(ツ)_/¯`.

---

## :material-magnify: Search

Toggles Kimi search tooling in the web UI.

:material-arrow-right: **Settings** -> **Provider Behavior** -> **Moonshot** -> **Enable Search**

!!! warning "Search + Thinking"
    Kimi can emit multi-stage reasoning when Search and Thinking are both enabled.
    Some clients (including SillyTavern) may not parse this perfectly.

!!! danger "On a personal note"
    Do not enable Search and Thinking at the same time. Just don't. It's a mess and IntenseRP sometimes breaks trying to handle it.

---

## :material-shield-check: Provider guardrails (automatic)

Kimi's Memory feature can inject account-level context into chats.

To keep chats predictable, IntenseRP watches Kimi's startup settings response and auto-disables Memory if it sees it enabled.

This is done from the browser context, so it uses your active Kimi session and cookies rather than a separate HTTP client.

---

## :material-file-upload: File Upload Mode

Instead of typing your message into Kimi's editor, IntenseRP can upload it as a text file attachment.

:material-arrow-right: **Settings** -> **Provider Behavior** -> **Moonshot** -> **Send As Text File**

### File Upload Timeout

Controls how long IntenseRP waits (in seconds) for the send button to become enabled after upload.

:material-arrow-right: **Settings** -> **Provider Behavior** -> **Moonshot** -> **File Upload Timeout**

Default is 15 seconds.

### Text File Filler

Kimi won't let you send a file with an empty textbox as it needs *some* text alongside it. By default IntenseRP pastes a single `.` (dot) as filler, but you can change this to whatever you want.

:material-arrow-right: **Settings** -> **Provider Behavior** -> **Moonshot** -> **Text File Filler**

This setting only appears when **Send As Text File** is enabled.

---

## :material-shield-off: Anti-Censorship

When enabled, IntenseRP suppresses refusal-like stream events (when detected) and closes the response cleanly.

:material-arrow-right: **Settings** -> **Provider Behavior** -> **Moonshot** -> **Anti-Censorship**

!!! warning "What It Doesn't Do"
    This does not bypass provider filtering. It only suppresses refusal-style output from being forwarded to the client.

---

## :material-refresh: Reuse Matching Chat

When enabled, IntenseRP tries to click Kimi's regenerate action if:

1. The new prompt is identical to the cached last prompt
2. Effective behavior settings are also identical

Otherwise it starts a fresh chat.

:material-arrow-right: **Settings** -> **Provider Behavior** -> **Moonshot** -> **Reuse Matching Chat**

!!! tip "Search Older Matching Chats"
    If you enable **Provider Behavior** -> **Moonshot** -> **Search Older Matching Chats**, IntenseRP keeps up to 7 older cached Kimi chats per account instead of only remembering the latest one.

    When one of those older chats matches the current prompt/settings, IntenseRP can reopen it and use Kimi's regenerate action there.

---

## :material-delete-clock-outline: Delete Chat After Reply

If you want Kimi's chat list to stay tidier, IntenseRP can delete the completed chat after a successful reply finishes.

:material-arrow-right: **Settings** -> **Provider Behavior** -> **Moonshot** -> **Delete Chat After Reply**

!!! warning "Slower requests"
    This adds extra cleanup work after each request, so it can slow requests down quite a bit.

!!! note "No chat reuse here"
    This does **not** work together with **Reuse Matching Chat** or **Search Older Matching Chats**.

See also: [:material-delete-clock-outline: Chat Auto-Deletion](../features/chat-auto-deletion.md)

---

## :material-code-tags: Per-Message Macros

You can add `[[...]]` macros to the latest user message to override behavior for that request only.
All macros are stripped before sending.

| Macro | Effect |
|------|--------|
| `[[think]]`, `[[r1]]` | Force Thinking on |
| `[[nothink]]`, `[[r0]]` | Force Thinking off |
| `[[search]]` | Force Search on |
| `[[nosearch]]`, `[[no_search]]` | Force Search off |
| `[[file]]` | Force Send As Text File on |
| `[[nofile]]` | Force Send As Text File off |

---

## :material-format-list-checks: Quick Reference

| Setting | What It Does | Default |
|---------|--------------|---------|
| **Enable Thinking** | Switches Kimi mode between Instant and Thinking | Off |
| **Send Thinking** | Includes reasoning in response | Off |
| **Enable Search** | Toggles Kimi search | Off |
| **Send As Text File** | Uploads prompt as .txt | Off |
| **File Upload Timeout** | Seconds to wait for upload | 15 |
| **Text File Filler** | Text pasted alongside the uploaded file | `.` |
| **Anti-Censorship** | Suppresses refusal-like outputs | Off |
| **Reuse Matching Chat** | Regenerates on duplicate prompts | Off |
| **Delete Chat After Reply** | Deletes the completed Kimi chat after a successful reply | Off |

---

## :material-arrow-left: Back to Providers

[:material-arrow-left: Providers Overview](../providers.md)


---

<!-- SOURCE: providers/qwen-behavior.md -->
---
icon: providers/qwen
---

# :providers-qwen: QwenLM Behavior

This page covers the toggles and options that control how IntenseRP interacts with **QwenLM** (`chat.qwen.ai`).

---

## :material-tune: Modes (model IDs)

In IntenseRP Next v2, the `model` you select in SillyTavern is mostly a **mode selector**, not a true model picker.

For QwenLM, these model IDs map to simple behavior presets:

| Model ID | Behavior |
|---|---|
| `qwen-auto` | Uses your IntenseRP settings |
| `qwen-chat` | Forces Thinking **off** and never emits `<think>` |
| `qwen-reasoner` | Forces Thinking **on** (Send Thinking follows your setting) |

---

## :material-chip: Real Qwen model selection (web UI)

IntenseRP can also switch QwenLM's *real* model picker in the web UI:

:material-arrow-right: **Settings** -> **Provider Behavior** -> **QwenLM** -> **Model**

The list is intentionally "what Qwen shows in the dropdown". If your selected model is missing (UI rollout / region / UI change), IntenseRP logs a warning and keeps going.

---

## :material-head-cog: Thinking

QwenLM exposes three thinking modes in the web UI: **Auto**, **Thinking**, and **Fast**.

IntenseRP keeps it simple:

- **Enable Thinking** -> selects **Thinking**
- Thinking disabled -> selects **Fast**

### Enable Thinking

:material-arrow-right: **Settings** -> **Provider Behavior** -> **QwenLM** -> **Enable Thinking**

### Send Thinking

When enabled, IntenseRP includes QwenLM's thinking *summaries* in the response, wrapped in `<think>` tags.

:material-arrow-right: **Settings** -> **Provider Behavior** -> **QwenLM** -> **Send Thinking**

!!! note "Thinking content"
    QwenLM sends a short thinking summary stream. This is what IntenseRP forwards (not hidden internal chain-of-thought).

---

## :material-magnify: Search

QwenLM Web search can be toggled via IntenseRP.

Qwen streams tool/search payloads into the same response stream. IntenseRP dynamically parses these search chunks and streams them in clean Markdown (inside the thinking block if Send Thinking is enabled, or as standard blockquotes if disabled) so they do not break client markdown parsers.

:material-arrow-right: **Settings** -> **Provider Behavior** -> **QwenLM** -> **Enable Search**

---

## :material-calculator: Count Tokens

QwenLM reports token usage during the response stream. When enabled, IntenseRP captures those values and returns them in the OpenAI-style `usage` fields (`prompt_tokens`, `completion_tokens`, `total_tokens`). This is enabled by default.

:material-arrow-right: **Settings** -> **Provider Behavior** -> **QwenLM** -> **Count Tokens**

---

## :material-file-upload: File Upload Mode

Instead of typing your message into QwenLM's chat box, IntenseRP can upload it as a text file attachment. This is useful for very long prompts that might hit input limits.

:material-arrow-right: **Settings** -> **Provider Behavior** -> **QwenLM** -> **Send As Text File**

!!! warning "QwenLM file uploads are flaky"
    QwenLM does not handle files very reliably right now. If you are sending important context (system prompts, lore, character sheets), you will usually get better results by keeping File Upload Mode **off** and sending plain text instead.

### Text File Message

Optional text that IntenseRP pastes into QwenLM *alongside* the uploaded file.

Leave it empty to send a file-only message.

:material-arrow-right: **Settings** -> **Provider Behavior** -> **QwenLM** -> **Text File Message**

!!! info "Helps a lot"
    QwenLM treats files as attachments rather than part of the message content, so it can be helpful to include a short message like "Context attached, please read it before answering" to make sure the model knows to look at the file.

### File Upload Timeout

After uploading, the send button can take a moment to become available. This setting controls how long IntenseRP waits (in seconds) before giving up.

:material-arrow-right: **Settings** -> **Provider Behavior** -> **QwenLM** -> **File Upload Timeout**

### Message Send Timeout

QwenLM doesn't render the send button until there's something to send (typed text or an uploaded file). This timeout controls how long IntenseRP waits for the send button to appear in normal (non-file) mode.

:material-arrow-right: **Settings** -> **Provider Behavior** -> **QwenLM** -> **Message Send Timeout (s)**

---

## :material-shield-check: Provider guardrails (recommended)

QwenLM has a couple of web settings that can silently change how your prompt gets sent (for example, turning big messages into file attachments).

To keep things predictable, IntenseRP tries to auto-disable these when the driver starts:

- Large Text as File
- Split Large Chunks
- Memory
- History Memory

If any of those get changed, you might see the Qwen tab reload once. That is normal.

---

## :material-refresh: Reuse Matching Chat

Reuse Matching Chat tries to keep chats tidy: when you send the exact same prompt twice in a row, IntenseRP clicks Qwen's "Regenerate" instead of creating a brand new chat. Especially useful if you swipe a lot in SillyTavern and want to hit ratelimits less.

:material-arrow-right: **Settings** -> **Provider Behavior** -> **QwenLM** -> **Reuse Matching Chat**

!!! tip "Search Older Matching Chats"
    QwenLM also supports **Provider Behavior** -> **QwenLM** -> **Search Older Matching Chats**.

    That keeps up to 7 older cached Qwen chats per account, so IntenseRP can reopen a matching older conversation and regenerate there instead of only checking the most recent one.

---

## :material-delete-clock-outline: Delete Chat After Reply

If you want Qwen's chat list cleaned up automatically, IntenseRP can delete the completed Qwen chat after a successful reply finishes.

:material-arrow-right: **Settings** -> **Provider Behavior** -> **QwenLM** -> **Delete Chat After Reply**

!!! warning "Slower requests"
    This adds extra cleanup work after each request, so it can slow requests down quite a bit.

!!! note "No chat reuse here"
    This does **not** work together with **Reuse Matching Chat** or **Search Older Matching Chats**.

See also: [:material-delete-clock-outline: Chat Auto-Deletion](../features/chat-auto-deletion.md)

---

## :material-key: Login notes

QwenLM supports Auto Login (email + password). Persistent Sessions are still recommended, since they reduce how often you need to log in.

See: [:material-key: Login & Sessions](../features/login-sessions.md)

---

## :material-translate: UI language requirement

The QwenLM driver currently expects the Qwen web UI language to be English (`en` / `en-US`). If QwenLM is set to another language, IntenseRP may fail to find buttons/toggles reliably.

If you see a warning about QwenLM UI language:

1. Change QwenLM language to **English**
2. Reload the page (F5 / Ctrl+R)
3. Retry / restart the browser from IntenseRP if needed

---

## :material-code-tags: Per-message macros

You can add simple `[[...]]` macros to the *latest* user message in SillyTavern to override certain QwenLM Behavior settings for that request only.

All macros are stripped from the message before sending it to QwenLM.

| Macro | Effect |
|------|--------|
| `[[think]]`, `[[r1]]` | Force Thinking on |
| `[[nothink]]`, `[[r0]]` | Force Thinking off |
| `[[search]]` | Force Search on |
| `[[nosearch]]`, `[[no_search]]` | Force Search off |
| `[[file]]` | Force Send As Text File on |
| `[[nofile]]` | Force Send As Text File off |

!!! note "Scope"
    Only macros from the latest user message apply. They do not persist across requests.

---

## :material-format-list-checks: Quick Reference

| Setting | What It Does | Default |
|---------|--------------|---------|
| **Model** | Selects QwenLM's real model picker (UI) | Qwen3.5-Plus |
| **Enable Thinking** | Switches QwenLM into Thinking (vs Fast) | Off |
| **Send Thinking** | Includes thinking summaries in response | Off |
| **Count Tokens** | Returns token usage in API responses | On |
| **Enable Search** | Enables QwenLM Web search | Off |
| **Send As Text File** | Uploads prompt as .txt | Off |
| **Text File Message** | Text pasted alongside uploaded file | (empty) |
| **File Upload Timeout** | Seconds to wait after upload | 20 |
| **Message Send Timeout (s)** | Seconds to wait for send button | 8 |
| **Reuse Matching Chat** | Regenerates on duplicate prompts | Off |
| **Delete Chat After Reply** | Deletes the completed Qwen chat after a successful reply | Off |

---

## :material-arrow-left: Back to Providers

[:material-arrow-left: Providers Overview](../providers.md)


---

<!-- SOURCE: providers/perplexity-behavior.md -->
---
icon: providers/perplexity
---

# :providers-perplexity: Perplexity Behavior

This page covers the settings that control how IntenseRP interacts with **Perplexity** (`perplexity.ai`).

Perplexity is powerful, but its web app is fairly strict. IntenseRP drives the same composer you use in the browser, watches the `perplexity_ask` stream, and forwards only the assistant answer text to the OpenAI-compatible API.

!!! warning "Free tier limitations"
    It really only makes sense to use Perplexity with a paid (Pro or higher) account. IntenseRP can work with free accounts, but the experience is rough due to being locked mainly to the Sonar 2 model without Thinking controls. It's also heavily rate-limited, so expect slow responses and possible temporary blocks if you send too many requests.

!!! danger "Special thanks"
    Huge **thank you** to [Yurushia](https://github.com/twgok123) for their financial support and giving me access to a paid Perplexity account for development and testing. Without them, this integration quite literally would not exist. So, wholeheartedly, thank you!! 💙

---

## :material-tune: Modes (model IDs)

In IntenseRP Next v2, the `model` you select in SillyTavern is mostly a **behavior preset**, not the same thing as Perplexity's paid model picker.

For Perplexity, these model IDs map to simple behavior presets:

| Model ID | Behavior |
|---|---|
| `perplexity-auto` | Uses your IntenseRP settings |
| `perplexity-chat` | Forces Thinking off |
| `perplexity-reasoner` | Forces Thinking on when the account/model allows it |

---

## :material-chip: Real Perplexity model selection (web UI)

IntenseRP can switch Perplexity's real model picker in the web UI when your account exposes it:

:material-arrow-right: **Settings** -> **Provider Behavior** -> **Perplexity** -> **Model**

Current options:

- `Best (Auto)`
- `Sonar 2`
- `GPT-5.4`
- `GPT-5.5`
- `Gemini 3.1 Pro`
- `Claude Sonnet 4.6`
- `Claude Opus 4.7`
- `Kimi K2.6`
- `Nemotron 3 Super`

!!! note "Paid-account controls"
    Perplexity only exposes model and Thinking controls on paid accounts. Free accounts can still send prompts, but IntenseRP skips those controls and uses whatever the Perplexity UI allows.

---

## :material-head-cog: Thinking

### Enable Thinking

When enabled, IntenseRP tries to toggle Perplexity Thinking before sending the prompt.

:material-arrow-right: **Settings** -> **Provider Behavior** -> **Perplexity** -> **Enable Thinking**

Some models force Thinking on, and some account tiers do not expose the toggle. In those cases IntenseRP logs what happened and keeps the request moving.

### Send Thinking

Perplexity does not currently expose usable thinking traces in the intercepted stream. The setting exists for mode/loadout consistency, but IntenseRP does **not** forward `<think>` content for Perplexity yet.

:material-arrow-right: **Settings** -> **Provider Behavior** -> **Perplexity** -> **Send Thinking**

---

## :material-magnify: Search

Perplexity Web search can be toggled through the composer tools menu.

:material-arrow-right: **Settings** -> **Provider Behavior** -> **Perplexity** -> **Enable Search**

!!! note "Search payloads"
    Perplexity streams search/source data around the answer. IntenseRP strips those provider-specific payloads and forwards only the assistant text.

---

## :material-file-upload: File Upload Mode

Instead of pasting your full prompt into Perplexity's editor, IntenseRP can upload it as a text file.

:material-arrow-right: **Settings** -> **Provider Behavior** -> **Perplexity** -> **Send As Text File**

If Perplexity indicates that the upload cap is reached, IntenseRP falls back to pasting the prompt as normal text for that request.

### Text File Message

Optional text pasted alongside the uploaded prompt file.

:material-arrow-right: **Settings** -> **Provider Behavior** -> **Perplexity** -> **Text File Message**

### File Upload Timeout

Controls how long IntenseRP waits for the send button to become available after selecting the file.

:material-arrow-right: **Settings** -> **Provider Behavior** -> **Perplexity** -> **File Upload Timeout**

### Message Send Timeout

Controls how long IntenseRP waits for the send button to appear after text entry in normal, non-file mode.

:material-arrow-right: **Settings** -> **Provider Behavior** -> **Perplexity** -> **Message Send Timeout (s)**

---

## :material-key: Login notes

Perplexity uses email-code login. Auto Login can enter the saved email and click through the first step, but you still need to type the 6-digit code in the browser window.

!!! warning "Persistent Sessions strongly recommended"
    Perplexity sessions are much nicer when the browser profile stays signed in. Keep **Persistent Sessions** on unless you have a specific reason to reset the provider profile each time.

See: [:material-key: Login & Sessions](../features/login-sessions.md)

---

## :material-translate: UI language requirement

The Perplexity driver currently expects the web UI language to be English (`en` / `en-US`). If the page is in another language, IntenseRP may fail to find the Sign In label, model menu, or tools menu reliably.

If you see a warning about Perplexity UI language:

1. Change Perplexity language to **English**
2. Reload the page (F5 / Ctrl+R)
3. Retry / restart the browser from IntenseRP if needed

---

## :material-code-tags: Per-message macros

You can add simple `[[...]]` macros to the latest user message in SillyTavern to override certain Perplexity Behavior settings for that request only.

All macros are stripped from the message before sending it to Perplexity.

| Macro | Effect |
|------|--------|
| `[[think]]`, `[[r1]]` | Force Thinking on |
| `[[nothink]]`, `[[r0]]` | Force Thinking off |
| `[[search]]` | Force Search on |
| `[[nosearch]]`, `[[no_search]]` | Force Search off |
| `[[file]]` | Force Send As Text File on |
| `[[nofile]]` | Force Send As Text File off |

!!! note "Scope"
    Only macros from the latest user message apply. They do not persist across requests.

---

## :material-format-list-checks: Quick Reference

| Setting | What It Does | Default |
|---------|--------------|---------|
| **Model** | Selects Perplexity's real model picker (paid accounts) | Best (Auto) |
| **Enable Thinking** | Toggles Perplexity Thinking where available | Off |
| **Send Thinking** | Reserved; no thinking traces are forwarded yet | Off |
| **Enable Search** | Enables Perplexity Web search | Off |
| **Send As Text File** | Uploads prompt as .txt | Off |
| **Text File Message** | Text pasted alongside uploaded file | (empty) |
| **File Upload Timeout** | Seconds to wait after upload | 20 |
| **Message Send Timeout (s)** | Seconds to wait for send button | 8 |

---

## :material-arrow-left: Back to Providers

[:material-arrow-left: Providers Overview](../providers.md)


---

<!-- SOURCE: providers/aistudio-behavior.md -->
---
icon: providers/aistudio
---

# :providers-aistudio: Google AI Studio Behavior

This page covers the toggles and options that control how IntenseRP interacts with **Google AI Studio** (`aistudio.google.com`).

---

## :material-tune: Modes (model IDs)

In IntenseRP Next v2, the `model` you select in SillyTavern is still mostly a **behavior preset**, not a true AI Studio model picker.

For Google AI Studio, these model IDs map to the following behavior:

| Model ID | Behavior |
|---|---|
| `aistudio-auto` | Uses your IntenseRP settings |
| `aistudio-chat` | Suppresses `<think>` output and lowers Thinking Level on supported AI Studio models |
| `aistudio-reasoner` | Uses your configured Thinking Level and Send Thinking setting |

!!! note "Why chat mode works differently here"
    Google AI Studio's supported thinking models do not expose a true "thinking off" switch the way some other providers do.

    So IntenseRP approximates a chat-like mode by:

    - lowering Thinking Level to the minimum available (when the model supports it), and
    - suppressing `<think>` output to the client

---

## :material-chip: Real AI Studio model selection (web UI)

Google AI Studio has a real model picker in the web UI:

:material-arrow-right: **Settings** -> **Provider Behavior** -> **Google AI Studio** -> **Model**

Currently supported:

- `Gemini 3.1 Pro`
- `Gemini 3.1 Flash Lite`
- `Gemini 3 Flash`
- `Gemini 2.5 Pro`
- `Gemini 2.5 Flash`
- `Gemini 2.5 Flash Lite`
- `Gemma 4 26B-A4B`
- `Gemma 4 31B`

This is separate from the API `aistudio-*` behavior presets.

---

## :material-login: Authentication

Google AI Studio uses a Google login flow. IntenseRP supports both:

- **Manual login**
- **Auto Login** (best-effort Google form autofill)

!!! warning "Persistent Sessions strongly recommended"
    Google can still ask for manual confirmation, CAPTCHAs, or extra account checks even when Auto Login is enabled.

    In practice, **Persistent Sessions** are the main quality-of-life feature here. If your Google session stays alive, AI Studio becomes much smoother to use.

!!! note "First-use legal acknowledgement"
    On accounts that have never used AI Studio before, Google may show a legal / terms acknowledgement modal after login.

    IntenseRP now detects that modal, notifies you, and waits for **you** to accept it manually before continuing with setup.

### Auto Login Redirect Timeout

If Auto Login fills your credentials but Google does not return to AI Studio quickly enough, IntenseRP falls back to manual completion.

:material-arrow-right: **Settings** -> **Provider Behavior** -> **Google AI Studio** -> **Auto Login Redirect Timeout (s)**

Default is 15 seconds.

---

## :material-head-cog: Thinking

Google AI Studio exposes **Thinking Level** instead of a simple on/off reasoning toggle.

### Enable Thinking

When enabled, IntenseRP uses your configured **Thinking Level** on supported AI Studio models.

When disabled, IntenseRP falls back to the lowest available level instead.

:material-arrow-right: **Settings** -> **Provider Behavior** -> **Google AI Studio** -> **Enable Thinking**

### Thinking Level

Controls the level IntenseRP selects on supported AI Studio models:

- `Minimal`
- `Low`
- `Medium`
- `High`

:material-arrow-right: **Settings** -> **Provider Behavior** -> **Google AI Studio** -> **Thinking Level**

!!! note "Gemini 2.5 Flash, Flash Lite, and Pro"
    Gemini 2.5 Flash, Flash Lite, and Pro use a manual thinking budget instead of the newer Thinking Level dropdown.

    For **Gemini 2.5 Flash** and **Gemini 2.5 Flash Lite**, `Minimal` turns Thinking Mode off. `Low`, `Medium`, and `High` turn Thinking Mode on and set the manual budget to `8192`, `16384`, and `24576`. Flash Lite's manual budget range starts at `512`.

    For **Gemini 2.5 Pro**, Thinking Mode is always on, so `Minimal`, `Low`, `Medium`, and `High` map to `128`, `8192`, `16384`, and `32768`.

!!! note "Gemma 4 models"
    Gemma 4 models currently expose `Minimal` and `High`. When your configured level lands between those two, IntenseRP picks the nearest available level.

### Send Thinking

When enabled, AI Studio thinking summaries are included in the API response, wrapped in `<think>` tags.

:material-arrow-right: **Settings** -> **Provider Behavior** -> **Google AI Studio** -> **Send Thinking**

---

## :material-magnify: Search and URL Context

Google AI Studio exposes two browsing-style tools in the web UI:

### Enable Search

Toggles **Grounding with Google Search**.

:material-arrow-right: **Settings** -> **Provider Behavior** -> **Google AI Studio** -> **Enable Search**

### Enable URL Context

Toggles **URL Context** browsing.

:material-arrow-right: **Settings** -> **Provider Behavior** -> **Google AI Studio** -> **Enable URL Context**

!!! note "Gemma 4 models"
    Gemma 4 models force Google Search grounding on and do not expose URL Context in AI Studio, so IntenseRP treats Search as enabled and skips the URL Context toggle for them.

!!! note "Grounding payloads"
    AI Studio can emit extra grounding/search payloads into the same response stream. IntenseRP strips those provider-specific payloads and forwards only the assistant text.

---

## :material-text-box-edit: System Prompt Field

AI Studio has its own **System Instructions** box, and IntenseRP can optionally use it for the leading `system` messages in your chat.

:material-arrow-right: **Settings** -> **Provider Behavior** -> **Google AI Studio** -> **Use System Prompt Field**

When this is enabled, IntenseRP:

- pulls consecutive `system` messages from the start of the request
- pastes them into AI Studio's native System Instructions UI
- removes those leading `system` messages from the normal chat prompt before sending
- also moves your configured prompt injection there when **Injection Position** is set to `Before`

Anything after the first non-`system` message stays in the normal prompt on purpose. Mid-chat `system` messages are left alone, because AI Studio's separate system field is global to the whole chat and mixing both behaviors would get weird fast.

!!! note "Startup cleanup"
    AI Studio stores system instructions in browser local storage. When this option is enabled, IntenseRP clears that local cache once on page load and refreshes the tab so old instructions do not pile up.

---

## :material-file-upload: File Upload Mode

Google AI Studio can now upload the prompt as a text file through its native media picker flow.

:material-arrow-right: **Settings** -> **Provider Behavior** -> **Google AI Studio** -> **Send As Text File**

This is a best-effort implementation because AI Studio does not expose a clean direct file input - it opens a native picker from the media menu instead.

!!! note "First upload on a fresh AI Studio account"
    On accounts that have not uploaded media before, AI Studio may show a copyright acknowledgement dialog after you pick the file.

    IntenseRP now waits briefly for that dialog and clicks **Agree to the copyright acknowledgement** automatically when it appears.

### Text File Message

Optional text to send alongside the uploaded prompt file.

Leave it empty to try file-only requests.

:material-arrow-right: **Settings** -> **Provider Behavior** -> **Google AI Studio** -> **Text File Message**

### File Upload Timeout

Controls how long IntenseRP waits (in seconds) for the send button to become available after the file is selected.

:material-arrow-right: **Settings** -> **Provider Behavior** -> **Google AI Studio** -> **File Upload Timeout**

---

## :material-tune: Sampling and output controls

Google AI Studio is currently the only provider in IntenseRP that applies all 3 of these OpenAI-style request controls in the web UI:

- `temperature`
- `top_p`
- `max_tokens`

You can set defaults in Settings, and request-level API values still win when provided.

### Temperature

:material-arrow-right: **Settings** -> **Provider Behavior** -> **Google AI Studio** -> **Temperature**

Default is `1.0`.

### Top P

:material-arrow-right: **Settings** -> **Provider Behavior** -> **Google AI Studio** -> **Top P**

Default is `0.95`.

### Max Output Tokens

:material-arrow-right: **Settings** -> **Provider Behavior** -> **Google AI Studio** -> **Max Output Tokens**

Default is `65536`.

Gemma 4 models are capped at `32768`, so IntenseRP clamps larger request or settings values before applying the web UI control.

---

## :material-shield-off: Safety Filters

On first AI Studio startup, IntenseRP automatically moves AI Studio's safety sliders to their lowest position once for that browser session.

!!! warning "What it does"
    This does not guarantee uncensored output. It only lowers the safety sliders that AI Studio exposes in the UI.

---

## :material-shield-off: Anti-Censorship

Google AI Studio can hard-block a reply on the backend. When that happens, you usually get either:

- no usable assistant text in the stream, or
- a turn in the UI that shows **Content blocked** in the **Safety Ratings** button area

:material-arrow-right: **Settings** -> **Provider Behavior** -> **Google AI Studio** -> **Anti-Censorship**

When this is enabled, IntenseRP does an invasive recovery flow:

1. It watches the intercepted AI Studio response and the latest assistant turn for a hard-block signal
2. If the turn is blocked, IntenseRP edits that assistant message in-place
3. It replaces the blocked turn with your configured **Replacement Message**
4. It sends your configured **Continue Nudge** as a normal text message
5. It retries this up to 3 follow-up nudges

Blocked attempts stay hidden from the API stream. As soon as a recovery attempt reaches real assistant answer text again, that retry streams normally.

!!! note "Not the same as DeepSeek"
    DeepSeek anti-censorship is basically a frontend workaround. AI Studio's version is more of a backend recovery trick, because the censorship is enforced deeper in the request/response flow.

!!! warning "Reuse Matching Chat gets disabled for that chat"
    If IntenseRP detects hard censorship in the current AI Studio chat, it clears that chat out of the clean-regeneration cache.

    In plain English: the next identical request will start fresh instead of trying to regenerate inside that now-cursed chat.

### CAARS (Cupcake's AIStudio AntiCensorship Ratelimit Saver)

> "We've been trying to reach you about your caar's extended warranty."

CAARS is an optional prelude for AI Studio Anti-Censorship. It only appears when **Anti-Censorship** is enabled.

When enabled, IntenseRP sends the original prompt to a secondary **Savior Model** first, with that model's thinking level pushed as low as AI Studio allows. The default is `Gemini 3.1 Flash Lite`, since it's cheap and close enough to latest for this little warm-up act. IntenseRP waits until either the savior request finishes on its own or the assistant turn has produced 5 meaningful visible text updates. If the 5-update threshold wins while the savior is still running, IntenseRP clicks AI Studio's **Stop** button. Then it edits that savior assistant turn and replaces it with your configured **Replacement Message**, even if the turn was not blocked.

After that, IntenseRP switches back to your normal AI Studio **Model** and sends your configured **Continue Nudge**. The main model's answer is the one that streams back to the API. If the main model gets hard-censored too, the normal Anti-Censorship edit + continue retry flow still runs.

!!! note "Reuse Matching Chat"
    CAARS starts a fresh AI Studio chat for the prelude and skips **Reuse Matching Chat** for that request. It needs the savior turn and the main continuation to live in the same fresh chat.

### Savior Model

The AI Studio model used for the CAARS prelude.

Default is `Gemini 3.1 Flash Lite`.

:material-arrow-right: **Settings** -> **Provider Behavior** -> **Google AI Studio** -> **Savior Model**

### Replacement Message

Text used to replace the blocked assistant turn before IntenseRP sends the continue nudge.

Default is `.`.

:material-arrow-right: **Settings** -> **Provider Behavior** -> **Google AI Studio** -> **Replacement Message**

### Continue Nudge

Text IntenseRP sends as the next user message after a blocked assistant turn is replaced.

Default is `Continue.`.

:material-arrow-right: **Settings** -> **Provider Behavior** -> **Google AI Studio** -> **Continue Nudge**

!!! tip "Sent as plain text"
    The continue nudge is always typed into the composer normally.

    Even if **Send As Text File** is enabled for the original prompt, IntenseRP does **not** upload the nudge as a file.

---

## :material-refresh: Reuse Matching Chat

When enabled, IntenseRP tries to click AI Studio's regenerate action if:

1. The new prompt matches the cached last prompt
2. Effective AI Studio settings also match

Otherwise it opens a fresh chat.

:material-arrow-right: **Settings** -> **Provider Behavior** -> **Google AI Studio** -> **Reuse Matching Chat**

!!! note "No Search Older Matching Chats here (yet)"
    Google AI Studio does **not** support **Search Older Matching Chats** right now.

    So for AI Studio, **Reuse Matching Chat** only checks the currently remembered latest chat instead of trying older cached conversations.

!!! note "Blocked chats are skipped"
    If AI Studio hard-censors a turn and **Anti-Censorship** kicks in, IntenseRP clears that chat from the clean-regeneration cache instead of reusing it later.

---

## :material-translate: UI language requirement

The Google AI Studio driver currently expects the AI Studio UI language to be English (`en` / `en-US`).

If you see a warning about the language:

1. Switch your Google account language to **English**
2. Reload the AI Studio tab
3. Retry / restart the browser from IntenseRP if needed

---

## :material-code-tags: Per-message macros

You can add `[[...]]` macros to the latest user message to override behavior for that request only.
All macros are stripped before sending.

| Macro | Effect |
|------|--------|
| `[[think]]` | Use the configured Thinking Level |
| `[[nothink]]`, `[[r0]]` | Force the lowest available Thinking Level and suppress `<think>` output |
| `[[r1]]`, `[[r2]]`, `[[r3]]`, `[[r4]]` | Pick a Thinking Level tier (mapped per model) |
| `[[search]]` | Force Search on |
| `[[nosearch]]`, `[[no_search]]` | Force Search off |
| `[[url]]`, `[[urlcontext]]` | Force URL Context on |
| `[[nourl]]`, `[[no_url]]` | Force URL Context off |
| `[[nocaars]]`, `[[nocars]]` | Disable CAARS for this request |

`[[nocaars]]` / `[[nocars]]` only matters when AI Studio Anti-Censorship and CAARS are both enabled. Otherwise it has nothing to turn off.

!!! tip "Model-name suffixes"
    You can also append a Thinking Level suffix directly to the API model string, for example:

    - `aistudio-auto-high`
    - `aistudio-auto-low`
    - `aistudio-auto-r4`

    IntenseRP strips that suffix, applies the Thinking Level override, then processes the remaining `aistudio-*` behavior preset as normal.

---

## :material-format-list-checks: Quick Reference

| Setting | What It Does | Default |
|---------|--------------|---------|
| **Model** | Selects AI Studio's real model picker | Gemini 2.5 Flash |
| **Enable Thinking** | Uses a higher Thinking Level on supported AI Studio models | Off |
| **Thinking Level** | Picks the Thinking Level when Thinking is enabled | Medium |
| **Send Thinking** | Includes AI Studio thinking summaries in response | Off |
| **Enable Search** | Toggles Google Search grounding | Off |
| **Enable URL Context** | Toggles URL Context browsing | Off |
| **Use System Prompt Field** | Moves leading system messages into AI Studio's System Instructions UI | Off |
| **Send As Text File** | Uploads the prompt through AI Studio's media picker | Off |
| **Text File Message** | Optional text sent alongside the uploaded file | (empty) |
| **File Upload Timeout** | Seconds to wait for the send button after file selection | `20` |
| **Anti-Censorship** | Detects blocked AI Studio turns and runs the edit + continue workaround | Off |
| **CAARS** | Runs a savior model prelude before the main AI Studio model | Off |
| **Savior Model** | Model used for the CAARS prelude | `Gemini 3.1 Flash Lite` |
| **Replacement Message** | Text used to replace a blocked assistant turn before retrying | `.` |
| **Continue Nudge** | Follow-up user message sent after a blocked turn | `Continue.` |
| **Temperature** | Default temperature | `1.0` |
| **Top P** | Default top-p value | `0.95` |
| **Max Output Tokens** | Default output token budget | `65536` |
| **Auto Login Redirect Timeout (s)** | Wait before falling back to manual Google completion | `15` |
| **Reuse Matching Chat** | Regenerates on duplicate prompts | Off |

---

## :material-arrow-left: Back to Providers

[:material-arrow-left: Providers Overview](../providers.md)


---

<!-- SOURCE: experimental/loadouts.md -->
---
icon: material/file-code-outline
---

# :material-file-code-outline: Loadouts (Experimental)

When Loadouts are enabled, IntenseRP lets you edit provider-specific **Formatting** + **Provider Behavior** presets directly inside Settings, then switch the active one per provider. In simple terms, it's like having multiple named profiles per provider that you can jump between on the fly.

---

## :material-toggle-switch: Enable it

:material-arrow-right: **Settings** -> **Advanced** -> **Experimental Features** -> **Enable Loadouts**

That toggle does 2 things:

- it turns on the loadout editor inside **Provider Behavior**
- it adds a matching loadout card inside **Formatting**

Both editor cards stay synced while the Settings window is open, so changing the provider or the loadout in 1 place updates the other one immediately.

---

## :material-view-dashboard-outline: How editing works

With Loadouts enabled, **Provider Behavior** keeps the provider switch at the top, and adds a new loadout dropdown under it.

**Formatting** gets its own blue loadout card with the same provider switch and the same dropdown, so you can jump between providers/loadouts without bouncing back and forth between sections.

DO NOTE that the provider switch selects which provider's loadouts you are editing, so you can't edit Moonshot loadouts while the provider switch is on DeepSeek, and so on.

If a provider has no loadouts yet, the dropdown stays empty except for the add control.

---

## :material-plus-circle-outline: Creating and deleting loadouts

Open the dropdown and hit the `+` row at the bottom. That turns the dropdown into an input field for the new loadout name. You can confirm with **Enter** or the check button.

New loadouts are provider-scoped, so if you are looking at **Moonshot**, the new entry belongs to Moonshot and only shows up under Moonshot later.

### Deleting

After you create at least 1 loadout for a provider, a trash icon appears next to the item when you hover over it. Click that to delete the loadout. Pretty simple.

The list refreshes immediately inside Settings. Unlike the old version of this system in v2.6.3, the list is updated immediately after creating or deleting loadouts, so you don't have to close and reopen anything.

---

## :material-swap-horizontal: Switching the active runtime loadout

The **Stop** button menu has **Switch Loadout** while Loadouts are enabled.

That menu action changes the active runtime loadout for the currently selected provider.

If the runtime is already running and you switch from the Stop menu, IntenseRP restarts the affected provider lane so the newly selected loadout really takes effect. In normal single-provider mode, that's still just the current provider. In **Providers in Parallel**, the other provider windows stay up instead of getting dragged into the restart party.

Remote Control gets the same idea with **Switch Loadouts**. When Loadouts are enabled, the remote page hides **Switch Models** and uses the loadout switcher instead, since the model setting lives inside the selected loadout.

---

## :material-play-circle-outline: Runtime behavior

Loadouts are provider-specific, and the active loadout for each provider is independent from the others. You can have a "Creative" and "Analysis" loadout for DeepSeek, and a "Balanced" loadout for GLM, and a "Fast" loadout for Moonshot, and switch between them whenever you want.

Provider-specific toggles inside those loadouts behave the same way they do outside loadouts. So if a GLM loadout enables **Tools**, that still only takes effect when the selected GLM UI model actually supports it. No bonus chaos mode there.

If Loadouts are enabled but the provider you are about to run has no loadouts yet, startup is blocked until you create at least 1 for that provider (otherwise IntenseRP wouldn't know which one to use).

---

## :material-source-branch: Providers in Parallel

Loadouts also work with **Providers in Parallel**.

Internally, IntenseRP keeps the active loadout name per provider, so parallel runtimes do not cross the streams and accidentally send AI Studio settings into Moonshot or anything equally cursed.

---

## :material-file-replace-outline: Legacy `loadouts.json` migration

Old `loadouts.json` files are no longer used for normal runtime behavior.

If IntenseRP finds a legacy `loadouts.json` from the older v2.6.3-style system, it will try a 1-time migration, during which it will import the legacy loadouts into the encrypted GUI-backed settings store. If it succeeds, it also deletes the legacy file to avoid confusion.

If the migration fails, the file is left alone so you can fix it and try again later.

---

## :material-flag-outline: Re-running the legacy migration

The 1-time migration is guarded by an app flag. If you want to re-run it, clear app flags with:

```bash
--clearFlags
```

That resets the migration guard, so the next launch can try importing the legacy file again.

!!! danger "Don't mess with app flags unless you know what you're doing"
    App flags are used for various one-time guards and migrations. This clears **all** of them, which can have unintended consequences if you are not careful.

See also:

[:material-arrow-right: App Flags](../advanced/app-flags.md)

---

## :material-arrow-left: Back to Experimental

[:material-arrow-left: Experimental Overview](../experimental.md)


---

<!-- SOURCE: experimental/providers-in-parallel.md -->
---
icon: material/source-branch
---

# :material-source-branch: Providers in Parallel (Experimental)

This one is exactly what it sounds like: instead of keeping just 1 provider browser alive, IntenseRP can keep multiple provider browsers open at the same time and route requests between them.

It is neat, and can actually save you time if you use a lot of different models often, BUT it is also *extremely* heavy on resources, and it is still a bit rough around the edges.

!!! warning "Experimental and heavy"
    This feature opens extra browser windows and keeps their sessions loaded in memory.

    If your machine is already struggling with 1 provider window, this setting will make things much worse. RAM usage can easily jump from ~200-300MB to ~1-2GB with 3+ providers active.

---

## :material-toggle-switch: Enable it

:material-arrow-right: **Settings** -> **Advanced** -> **Experimental Features** -> **Run Providers in Parallel**

After you enable it, you also get per-provider toggles right under that setting.

- The **current provider** is always forced on.
- The other toggles let you choose which other providers you want to keep alive in parallel.
- If you also want requests themselves to overlap, turn on **Parallelize API Request Queue** after this.
- If you also want multiple account-backed instances for the same provider, turn on **Full Parallelization** after the queue mode.
- Changes only apply after you **restart the browser** with **Stop -> Start**.

If fewer than 2 providers end up enabled, IntenseRP quietly falls back to the normal single-provider behavior.

---

## :material-monitor-multiple: What actually happens

When the feature is active, IntenseRP launches 1 browser window per selected provider.

Each provider keeps using its own normal stuff (accounts, sessions, cookies, etc.) but they all run at the same time instead of just 1.

At startup, each provider also logs which profile/account it selected. If one of those startup picks came from a pinned Saved Accounts row, the log line includes `[PINNED]`.

!!! warn "Might not be worth it"
    Most of those browser windows are idle until you send a request that belongs to them. Do keep that in mind if you don't jump between providers often, as the extra windows will just consume resources without much benefit.

---

## :material-api: Model routing

While this mode is active, routing is done by the **provider-prefixed model IDs**:

- `deepseek-auto` / `deepseek-chat` / `deepseek-reasoner`
- `glm-auto` / `glm-chat` / `glm-reasoner`
- `moonshot-auto` / `moonshot-chat` / `moonshot-reasoner`
- `qwen-auto` / `qwen-chat` / `qwen-reasoner`
- `perplexity-auto` / `perplexity-chat` / `perplexity-reasoner`
- `aistudio-auto` / `aistudio-chat` / `aistudio-reasoner`

`GET /v1/models` returns the variants for every enabled provider.

!!! warning "Universal Model Names doesn't work here"
    If you have **Use Universal Model Names** enabled, it is ignored while **Providers in Parallel** is active. You have to use the provider-prefixed model IDs above, and `intenserp-*` is not valid.

If you send a model ID that belongs to a provider you did **not** enable, IntenseRP returns an error instead of guessing.

---

## :material-lan-pending: Queue behavior

On its own, this feature keeps multiple provider lanes alive and routes requests to the correct one by model ID.

If you leave **Parallelize API Request Queue** off, requests are still handled one at a time globally. They just get sent to the correct already-running provider lane when their turn comes up.

If you turn **Parallelize API Request Queue** on as well, the queue becomes lane-aware:

- requests for the **same lane** still stay serialized
- requests for **different lanes** can run side by side

So you can queue a `deepseek-*` request and a `glm-*` request and let them work in parallel, while 2 `glm-*` requests still line up behind the same GLM lane unless Full Parallelization adds more GLM lanes.

[:material-arrow-right: Read Parallel Request Queue docs](parallel-request-queue.md)

If you turn **Full Parallelization** on after that, enabled providers can get more than 1 account-backed lane. That is the same-provider version: 2 DeepSeek requests can overlap only when DeepSeek has multiple full-parallel instances available.

[:material-arrow-right: Read Full Parallelization docs](full-parallelization.md)

---

## :material-alert-circle-outline: Good to know

- Browser restarts are still required after changing the provider selection for this feature.
- If one of the managed provider browser windows crashes or gets closed, IntenseRP currently stops the parallel runtime and expects you to start it again.
- This feature does not rewrite provider behavior logic. It mostly reuses the normal provider drivers and runs more than 1 of them at once.

If you want something stable and lightweight, the normal single-provider mode is still the safer choice.


---

<!-- SOURCE: experimental/parallel-request-queue.md -->
---
icon: material/lan-connect
---

# :material-lan-connect: Parallel Request Queue (Very Experimental)

Parallel Request Queue builds on **Providers in Parallel**.

Providers in Parallel keeps multiple provider browsers alive. This setting lets the API queue use those active provider lanes at the same time, instead of making every request wait behind one global queue.

In practice, this means a DeepSeek request and a GLM Chat request can run side by side, while same-provider requests wait for that provider's lane unless **Full Parallelization** is enabled too.

!!! warning "Very experimental"
    This touches API request routing, cancellation, and the Request Queue panel. It is useful, but it is still new enough that you should expect rough edges.

    If you want the safest behavior, leave this disabled.

---

## :material-toggle-switch: Enable It

:material-arrow-right: **Settings** -> **Advanced** -> **Experimental Features** -> **Run Providers in Parallel**

First enable **Run Providers in Parallel** and pick at least one extra provider.

Then enable:

:material-arrow-right: **Settings** -> **Advanced** -> **Experimental Features** -> **Parallelize API Request Queue**

Restart the browser with **Stop -> Start** after changing either setting.

If **Providers in Parallel** is disabled, **Parallelize API Request Queue** is forced off as well. The router needs more than 1 active lane to do anything useful.

---

## :material-routes: How Routing Works

When multiple providers are active, API requests use provider-prefixed model IDs such as `deepseek-auto`, `glm-chat`, or `aistudio-reasoner`.

The router uses that model ID to pick the provider lane:

- `deepseek-*` goes to the DeepSeek lane
- `glm-*` goes to the GLM Chat lane
- `moonshot-*` goes to the Moonshot lane
- `qwen-*` goes to the QwenLM lane
- `perplexity-*` goes to the Perplexity lane
- `aistudio-*` goes to the Google AI Studio lane

Each lane still processes its own requests in order. The new part is that different lanes are allowed to work at the same time.

!!! tip "Want same-provider lanes too?"
    Full Parallelization builds on this queue mode and can launch multiple account-backed lanes for the same enabled provider.

    [:material-arrow-right: Read Full Parallelization docs](full-parallelization.md)

---

## :material-format-list-bulleted: Request Queue Panel

The **Request Queue Panel** can now show more than one request as processing.

Each request card has a small action button:

- processing requests get a **Stop** action for that specific request
- pending requests get a **Cancel** action for that specific request

The footer buttons are still bulk actions. **Stop** aborts all active requests, and **Clear Queue** cancels all requests that are still waiting.

This gives you both quick cleanup and more precise control when multiple clients are using the API.

---

## :material-memory: Resource Notes

This can use more resources than plain **Providers in Parallel**.

Providers in Parallel already keeps extra browser sessions alive. Parallel Request Queue can make those sessions actively generate at the same time, so RAM, CPU, and provider-side concurrency pressure can all go up.

If your machine is already struggling with multiple provider windows, this setting probably is not the best first thing to try.

---

## :material-alert-circle-outline: Current Limits

- Changes apply on the next browser start.
- Requests for the same provider lane are still serialized unless Full Parallelization adds more lanes.
- If a managed provider browser crashes, the parallel runtime may stop and ask you to start it again.
- Full Parallelization is available separately and is even heavier than this queue mode.

If you are sharing the API with multiple clients, this can make queue behavior much more useful. Keep it disabled unless you are comfortable testing experimental behavior.

---

## :material-arrow-left: Back to Experimental

[:material-arrow-left: Experimental Overview](../experimental.md)


---

<!-- SOURCE: experimental/full-parallelization.md -->
---
icon: material/source-branch-plus
---

# :material-source-branch-plus: Full Parallelization (Extremely Experimental)

Full Parallelization is the heavier sibling of **Providers in Parallel** and **Parallel Request Queue**.

Providers in Parallel can keep different provider browsers alive. Parallel Request Queue lets those provider lanes work at the same time. Full Parallelization adds one more step: it can launch more than 1 browser instance for the same enabled provider, backed by different saved accounts/profiles.

That means you can parallelize across providers and across accounts for the same provider. It is powerful, and it's also very much a feature you DON'T want to enable on weaker hardware or without a specific need for it.

!!! warning "This is the heavy one"
    Each extra instance is another live provider browser. RAM, CPU, provider-side limits, login state, and account risk all matter more here.

    Keep this disabled unless you are intentionally testing high-throughput API usage.

---

## :material-toggle-switch: Enable It

:material-arrow-right: **Settings** -> **Advanced** -> **Experimental Features**

Enable these in order:

1. **Run Providers in Parallel**
2. **Parallelize API Request Queue**
3. **Full Parallelization**

After Full Parallelization is on, the enabled provider toggles get an **Instances** number input underneath them. The current provider counts as enabled, even if its toggle is forced on.

Restart the browser with **Stop -> Start** after changing these settings.

---

## :material-account-multiple: Accounts and Instance Counts

Each extra same-provider lane needs a saved account/profile. IntenseRP will not launch more account-backed instances for a provider than the number of selectable saved accounts for that provider.

If you ask for 3 DeepSeek instances but only have 2 usable DeepSeek accounts saved, IntenseRP launches 2 and logs a warning. If there are no saved accounts, it falls back to one normal manual lane instead (it can't invent accounts out of thin air after all).

The default instance count is **1**.

!!! tip "Least-used account selection"
    If **Prefer the Least Used Account** is enabled, startup account selection favors accounts with older last-used timestamps before newer ones.

---

## :material-routes: Request Routing

When multiple instances are running for a provider, new requests prefer the least-loaded available lane first. Within equally loaded lanes, IntenseRP uses service-start usage tracking:

- lanes that have not been used during this service run are picked first
- if several lanes are equally unused, one is picked randomly
- after every lane has been used, the least-recently-used lane is picked next

So with 3 active lanes, traffic spreads across the available accounts instead of piling onto the first browser.

---

## :material-refresh-alert: Retry Behavior

If **Retry With Another Account** is enabled and one full-parallel instance hits an early empty/rate-limit-like failure, only that instance restarts.

It tries to rotate to a spare saved account that is not already allocated to another running instance. If no spare account is available, that instance is closed and stays offline until the next full service restart.

Other running instances keep going.

---

## :material-alert-circle-outline: Current Limits

- Requires **Parallelize API Request Queue**.
- Changes apply on the next browser start.
- Instance counts are capped by saved accounts for that provider.
- Manual browser crashes can still stop the parallel runtime.
- Model and loadout settings remain provider-level, so same-provider instances share those choices.

This is meant for testing throughput, not for making the default setup more relaxing. The normal single-provider path is still the calmest option.

---

## :material-arrow-left: Back to Experimental

[:material-arrow-left: Experimental Overview](../experimental.md)


---

<!-- SOURCE: experimental/remote-control.md -->
---
icon: material/remote-desktop
---

# :material-remote-desktop: Remote Control

Remote Control gives you a small browser UI for controlling a running IntenseRP instance from another device.

This feature is for those moments when you are, say, lying on the couch and want to restart the server or check logs without walking back to your PC. :)

!!! warning "LAN Use Recommended"
    It is meant for **localhost / LAN** use, best if you don't expose it to the public internet (unless you know what you're doing).

The remote page is served by the same FastAPI server as the OpenAI-compatible API, so it only exists while services are running. No running server means no remote page. This is done to reduce the overall impact, as otherwise we'd have two separate servers to maintain and secure instead of one + a supervisor.

!!! warning "Experimental"
    Remote Control is a beta feature and might not make it to later releases. Expect tweaks, UI changes, and occasional weird bugs. It is not yet considered stable, so use with caution.

    If you enable it, keeping a backup of your `[config_dir]` (see [Backup & Restore](../features/system.md#backup--restore)) is a very good idea.

---

## :material-toggle-switch: Enable It

:material-arrow-right: **Settings** -> **Advanced** -> **Experimental Features** -> **Enable Remote Control**

You can also set:

:material-arrow-right: **Settings** -> **Advanced** -> **Experimental Features** -> **Remote Control Password**

When enabled, the remote UI lives at:

```text
http://YOUR_HOST:YOUR_PORT/remote
```

If **Show the Server Address in Logs** is enabled in **Settings -> API Server -> Access**, IntenseRP logs the remote URL when services start up (useful if you forgot the URL or are connecting from another device).

---

## :material-remote-desktop: What You Actually Get

![Remote Control UI](../pics/experimental/rcmain.png)

The remote page is intentionally tiny and simple. Right now it can do simple actions like **Stop**, **Restart**, **Hotswap**, **Switch Account**, and **Switch Models** / **Switch Loadouts**, as well as show you live logs + some minor stuff.

??? info "Hotswap targets"
    For Hotswap specifically, it shows every provider except the one you're currently using, so Google AI Studio now appears there as well.

??? info "Switch Models vs Switch Loadouts"
    If **Loadouts** are enabled, Remote Control uses **Switch Loadouts** instead of **Switch Models**, because the selected model is part of the active loadout. If Loadouts are disabled, providers that support direct model switching still show **Switch Models**.

??? info "Providers in Parallel"
    When **Providers in Parallel** is active and Loadouts are disabled, **Switch Models** gets a provider dropdown too. It only shows providers with a real model list, then lets you pick draft model changes and confirm them together. Single-provider mode keeps the simpler "tap a model and switch" behavior.

!!! note "Not a full dashboard"
    I intentionally did NOT recreate the entire UI in the remote page. Unlike the desktop app, this is not meant to be a full management dashboard, but rather a quick control panel for common actions when you're away from the host PC.

---

## :material-lock: Passwords and Tokens

![Remote Control Login](../pics/experimental/rcpass.png)

If you want, you can set a password for the remote UI. This adds a simple login gate to prevent unauthorized access. By default none is set, you'll just get straight into the remote page.

That is allowed. Whether it is a good idea depends entirely on your network and your level of faith in the people/devices on it.

If you set a password:

- the remote UI asks for it before letting you in
- each device/session gets its own token after successful login
- tokens last **15 minutes** but are renewed on each use
- up to **5** successful remote sessions are kept at once
- older sessions are pruned
- changing the password invalidates the existing remote sessions

!!! note "Stored locally"
    Remote session data is stored in an encrypted local JSON file, just like the rest of IntenseRP's config secrets. The active session handling still happens in memory while the server is running.

To disable the password, just clear the field and save. This invalidates all existing sessions and lets anyone who can access the remote page in without a password.

---

## :material-shield-lock: IP Whitelist Still Applies

Remote Control also respects the existing IP whitelist.

If **Settings -> API Server -> Security -> Restrict Access by IP Address** is enabled, only whitelisted IPs can open the remote page, fetch logs, or perform remote actions.

This is especially useful if you know your device's IP and want to keep the remote UI passwordless, or if you want an extra layer of security on top of the password.

---

## :material-connection: Reconnect Flow

![Reconnect Screen](../pics/experimental/rcrecon.png)

Some actions in the remote UI disconnect you because they restart or stop the very server that serves the page.

When that happens, you are redirected to a simple reconnect page that you can use to refresh the connection once the server is back up. This is intentional and expected behavior.

Those actions are:

- **Stop**
- **Restart**
- **Switch Account**
- **Hotswap**
- **Switch Loadouts**

Why? Because they all stop/restart the server underneath the page. After that, the remote UI shows a reconnect screen. Once the API server is back, you can reconnect and resume control without reopening the page.

---

## :material-help-circle: Quick FAQ

??? question "Why can't I open the remote page when services are stopped?"
    Because the remote page is served by the same FastAPI server as the API itself.

    If the server is not running, there is nothing listening at `/remote`.

??? question "Can I use Remote Control without a password?"
    Yes. Leave **Remote Control Password** blank.

    In that case, access control comes from your bind address / LAN setup / IP whitelist. This can be fine on a trusted local setup, but use common sense.

??? question "Does it share API keys with the normal API?"
    No. Remote Control has its own optional password-based login flow.

    API keys are for API clients.
    Remote Control password is for the browser UI.

??? question "Why did Stop / Restart / Hotswap disconnect me?"
    Because those actions restart or shut down the very server that is serving the page.

    The disconnect is expected. The reconnect screen is the intended flow.

??? question "Can I have multiple remote devices signed in?"
    Yes. Up to **5** successful remote sessions are kept at once.

    If you keep signing in from more devices than that, the older ones get pruned.


---

<!-- SOURCE: advanced/provider-support.md -->
---
icon: material/cloud
---

# :material-cloud: Provider Support

IntenseRP Next v2 is designed to support multiple providers by driving their web apps and intercepting the underlying network requests.

Today, **DeepSeek**, **GLM Chat (Z.ai)**, **Moonshot**, **QwenLM**, **Perplexity**, and **Google AI Studio** are implemented and usable.

Search Older Matching Chats is currently supported on **DeepSeek**, **GLM Chat**, **Moonshot**, and **QwenLM**. **Perplexity** does not support chat reuse yet, and **Google AI Studio** still only has the regular single-slot Reuse Matching Chat flow for now.

!!! note "GLM status (important)"
    The GLM driver is still beta-like. It is mostly usable, but:

    - Search is supported (search results are not sent to the client)
    - Login requires solving a CAPTCHA (Persistent Sessions are strongly recommended)
    - GLM model selection is supported (GLM-5.1 / GLM-5-Turbo / GLM-5V-Turbo / GLM-5 / GLM-4.7) via **Settings -> Provider Behavior -> GLM Chat -> Model**
    - Reuse Matching Chat is currently unreliable with GLM

!!! warning "Web apps change"
    Provider drivers depend on the provider's web UI and internal API shapes. If a provider updates their frontend, a driver may break until it is updated.

---

## :material-connection: How providers work (in v2)

All providers follow the same general approach:

1. Launch a real browser session (Playwright/Patchright)
2. Log in (manual or auto-login, depending on settings)
3. Trigger a generation in the provider UI (type/upload + click send)
4. Intercept the provider's internal streaming request
5. Convert the provider stream into OpenAI-style SSE deltas (`/v1/chat/completions` or `/v1/completions`)

This is why IntenseRP can present an OpenAI-compatible API even though the underlying provider is a normal web chat app.

---

## :material-flag-checkered: Provider lifecycle stages

Every provider goes through the same lifecycle:

Queued :material-arrow-right: Planning :material-arrow-right: Prototyping :material-arrow-right: Driver Implementation :material-arrow-right: Integration :material-arrow-right: Verification :material-arrow-right: Stable

### :material-palette: Stage legend (icon + color coded)

| Stage | Indicator | What it means |
|---|---|---|
| **Queued** | :material-clock-outline:{ style="color: #ADB5BD" } | In the backlog, not started |
| **Planning** | :material-lightbulb-outline:{ style="color: #74C0FC" } | Design/requirements work |
| **Prototyping** | :material-flask-outline:{ style="color: #B197FC" } | Early experiments, not production-ready |
| **Driver Implementation** | :material-hammer-wrench:{ style="color: #FF922B" } | Building the provider driver (UI + interception) |
| **Integration** | :material-connection:{ style="color: #63E6BE" } | Wiring driver into the app and API surface |
| **Verification** | :material-shield-check:{ style="color: #FFD43B" } | Stress testing, edge cases, reliability |
| **Stable** | :material-check-circle:{ style="color: #51CF66" } | Considered reliable for normal use |

---

## :material-format-list-bulleted: Current provider roadmap

Providers are prioritized in this order:

| Provider | Priority | Current stage |
|---|---:|---|
| **DeepSeek** | 1 | :material-check-circle:{ style="color: #51CF66" } **Stable** |
| **GLM Chat** | 2 | :material-check-circle:{ style="color: #51CF66" } **Stable (mostly)** |
| **Moonshot** | 3 | :material-shield-check:{ style="color: #FFD43B" } **Verification** |
| **Google AI Studio** | 4 | :material-shield-check:{ style="color: #FFD43B" } **Verification** |
| **QwenLM** | 5 | :material-shield-check:{ style="color: #FFD43B" } **Stable** |
| **Perplexity** | 6 | :material-hammer-wrench:{ style="color: #FF922B" } **Driver Implementation** |

!!! note "What 'Verification' means for Moonshot"
    Moonshot is implemented and usable, but this is the first integration pass. Expect selector and stream-shape adjustments as the provider UI evolves.

!!! note "Google AI Studio status"
    Of all the providers, Google AI Studio is the weirdest and most complex, so it is taking extra time to verify and stabilize. It is usable, but expect some rough edges until it's fully verified. Breakage is also possible, especially if Google updates the AI Studio web UI.

!!! note "Perplexity status"
    Perplexity is implemented as an early integration. It can send prompts and stream answer text, but chat reuse/regeneration and thinking-trace forwarding are not supported yet.

---

## :material-arrow-right: Related pages

<div class="grid cards" markdown>

-   :providers-deepseek: **DeepSeek Behavior**

    DeepThink, Search, anti-censorship, and more.

    [:arrow_right: DeepSeek Behavior](../providers/deepseek-behavior.md)

-   :providers-zai: **GLM Behavior**

    Deep Think, modes, Search status, and GLM-specific notes.

    [:arrow_right: GLM Behavior](../providers/glm-behavior.md)

-   :providers-moonshot: **Moonshot Behavior**

    Thinking, Search, file uploads, and Kimi-specific caveats.

    [:arrow_right: Moonshot Behavior](../providers/moonshot-behavior.md)

-   :providers-qwen: **QwenLM Behavior**

    Thinking, Web search, model selection, and token counting.

    [:arrow_right: QwenLM Behavior](../providers/qwen-behavior.md)

-   :providers-perplexity: **Perplexity Behavior**

    Model selection, Thinking, Search, uploads, and email-code login notes.

    [:arrow_right: Perplexity Behavior](../providers/perplexity-behavior.md)

-   :providers-aistudio: **Google AI Studio Behavior**

    AI Studio model selection, Thinking Level, Search, URL Context, and sampling controls.

    [:arrow_right: Google AI Studio Behavior](../providers/aistudio-behavior.md)

-   :material-key: **Login & Sessions**

    Auto login and persistent sessions.

    [:arrow_right: Login & Sessions](../features/login-sessions.md)

-   :material-lan: **Network & API**

    Ports, LAN access, and API key auth.

    [:arrow_right: Network & API](../features/network-api.md)

-   :material-api: **API Behavior**

    Request flow, streaming, cancellation, and queueing.

    [:arrow_right: API Behavior](api-behavior.md)

</div>

---

## :material-arrow-left: Back to Advanced

[:material-arrow-left: Advanced](../advanced.md)


---

<!-- SOURCE: advanced/api-behavior.md -->
---
icon: material/api
---

# :material-api: API Behavior

This page documents how the built-in OpenAI-compatible API behaves at runtime: what routes exist, how streaming works, and why requests are queued instead of running in parallel.

!!! note "Implementation detail"
    This is based on the current FastAPI + driver implementation (`api.py`, `deepseek_driver.py`, `glm_driver.py`, `moonshot_driver.py`, `qwen_driver.py`, `aistudio_driver.py`, `main.py`). If a provider changes their web app, behavior may need to change as well.

---

## :material-routes: Routes

IntenseRP currently exposes three OpenAI-style endpoints:

| Endpoint | Method | Purpose |
|---|---:|---|
| `/v1/models` | GET | List available model IDs |
| `/v1/chat/completions` | POST | Generate a chat completion (streaming or non-streaming) |
| `/v1/completions` | POST | Generate a legacy text completion from a raw prompt |

If **API Keys** are enabled, both routes require:

```
Authorization: Bearer YOUR_KEY
```

---

## :material-robot: Models and what they mean

The API reports provider-specific "model" IDs, but they are best thought of as **behavior presets**.

In normal single-provider mode, `GET /v1/models` follows the currently selected provider by default.

If **Settings -> API Server -> Model IDs -> Use Universal Model Names** is enabled, single-provider mode shows these instead:

| Model ID | Behavior |
|---|---|
| `intenserp-auto` | Uses your current provider settings |
| `intenserp-think` | Forces thinking/reasoning on |
| `intenserp-chat` | Forces thinking/reasoning off |

Provider-prefixed IDs still continue to work either way. **Providers in Parallel** always stays on the provider-prefixed IDs.

### DeepSeek

These map to DeepSeek UI toggles:

| Model ID | DeepThink | Send DeepThink |
|---|---|---|
| `deepseek-auto` | Uses your settings | Uses your settings |
| `deepseek-chat` | Forced off | Forced off |
| `deepseek-reasoner` | Forced on | Uses your settings |

### GLM Chat

These map to GLM UI toggles:

| Model ID | Deep Think | Send Deep Think |
|---|---|---|
| `glm-auto` | Uses your settings | Uses your settings |
| `glm-chat` | Forced off | Forced off |
| `glm-reasoner` | Forced on | Uses your settings |

### Moonshot

Moonshot model IDs are behavior presets:

| Model ID | Thinking | Send Thinking |
|---|---|---|
| `moonshot-auto` | Uses your settings | Uses your settings |
| `moonshot-chat` | Forced off | Forced off |
| `moonshot-reasoner` | Forced on | Uses your settings |

### QwenLM

QwenLM model IDs are behavior presets:

| Model ID | Thinking | Send Thinking |
|---|---|---|
| `qwen-auto` | Uses your settings | Uses your settings |
| `qwen-chat` | Forced off | Forced off |
| `qwen-reasoner` | Forced on | Uses your settings |

### Perplexity

Perplexity model IDs are behavior presets:

| Model ID | Thinking | Send Thinking |
|---|---|---|
| `perplexity-auto` | Uses your settings | No thinking traces forwarded yet |
| `perplexity-chat` | Forced off | Forced off |
| `perplexity-reasoner` | Forced on when available | No thinking traces forwarded yet |

### Google AI Studio

Google AI Studio model IDs are also behavior presets:

| Model ID | Thinking Level | Send Thinking |
|---|---|---|
| `aistudio-auto` | Uses your settings | Uses your settings |
| `aistudio-chat` | Lowers Thinking Level on supported AI Studio models | Forced off |
| `aistudio-reasoner` | Uses your configured Thinking Level | Uses your settings |

!!! info "What these IDs are (and are not)"
    These IDs are not true model selection. IntenseRP uses them to decide which provider UI toggles to click before sending.

    For providers with a real web UI model picker (GLM Chat, QwenLM, Perplexity, Google AI Studio), that *real* model is selected via **Provider Behavior**. The API `*-auto` / `*-chat` / `*-reasoner` IDs still remain behavior presets.

!!! note "AI Studio anti-censorship retries"
    When **Settings -> Provider Behavior -> Google AI Studio -> Anti-Censorship** is enabled, IntenseRP may temporarily hold a blocked AI Studio attempt, edit the blocked turn in the web UI, and send up to 3 continue nudges. Once a retry starts producing real assistant text, that recovered attempt streams normally again.

    If **CAARS** is enabled, AI Studio first runs a hidden savior-model prelude in the browser, edits that turn, then streams only the main model's continuation back to the API.

---

## :material-arrow-decision-outline: Request flow (high level)

At a high level, a request goes through these layers:

1. Client calls `POST /v1/chat/completions` or `POST /v1/completions`
2. IntenseRP enqueues the request (FIFO)
3. A queue worker dequeues the request
4. The driver either formats chat messages or forwards a raw text-completion prompt, then drives the selected provider UI and intercepts its network stream
5. IntenseRP forwards the stream to the client (or accumulates it and returns a single JSON response)

```mermaid
sequenceDiagram
    participant C as Client
    participant A as IntenseRP API (FastAPI)
    participant Q as Request Queue
    participant D as Provider Driver (Playwright)
    participant DS as Provider Backend

    C->>A: POST /v1/chat/completions or /v1/completions
    A->>Q: enqueue (request)
    Q->>D: worker dequeues request
    D->>DS: proxied stream of provider request
    DS-->>D: SSE chunks
    D-->>A: OpenAI-style chunk(s)
    A-->>C: SSE (stream=true) or JSON (stream=false)
```

---

## :material-lan-pending: Concurrency and queueing

By default, IntenseRP processes **one generation at a time**.

- Incoming requests are put into an internal queue.
- A single worker pulls from that queue and calls the driver.
- Requests are handled in order (first in, first out).

!!! tip "Why no parallel requests?"
    The current provider implementation drives a single live browser session and installs network interception on that page. Running multiple generations in parallel would conflict with UI state and interception handlers, so requests are serialized on purpose.

!!! note "Experimental parallel modes"
    **Providers in Parallel**, **Parallel Request Queue**, and **Full Parallelization** can add more runtime lanes. Those modes are documented under [:material-flask-outline: Experimental](../experimental.md) because they are much heavier and still rougher than the normal queue.

What this means in practice:

- If multiple clients send requests at once, later requests will wait.
- If your client retries aggressively, you may unintentionally build up a queue.

## :material-format-list-bulleted: Request Queue Preview (UI) { #request-queue-preview }

If you want to see the queue without guessing (or digging through logs), IntenseRP can show an optional panel in the main window.

:material-arrow-right: **Settings** → **Interface** → **Main Window** → **Show the Request Queue Panel**

Once enabled, it shows the request currently being processed (if any), plus any waiting requests.

Each entry includes a short request ID (useful when matching things up with logs), when it was added, request type, message count or prompt length, model, streaming mode, and the API key name (if you have API keys enabled).

You can drag the divider to resize it if you don't like the default width.

At the bottom of the panel, there are 2 queue controls:

- **Stop** (square) - aborts the currently active request and disconnects the client
- **Clear Queue** (trash) - cancels all queued requests after the current one

---

## :material-signal: Streaming (`stream: true`)

When you set `stream: true`, the API responds with `Content-Type: text/event-stream` and yields OpenAI-style SSE `data:` frames:

```json
{
  "id": "chatcmpl-custom",
  "object": "chat.completion.chunk",
  "created": 1730000000,
  "model": "deepseek-auto",
  "choices": [
    { "index": 0, "delta": { "content": "Hello" }, "finish_reason": null }
  ]
}
```

The stream ends with:

```
data: [DONE]
```

!!! note "Usage in streams"
    For GLM Chat and QwenLM, if **Count Tokens** is enabled in the provider Behavior settings, IntenseRP emits one extra final chunk with `usage` (and `choices: []`) right before `data: [DONE]`.

### Text completions stream shape

For `POST /v1/completions`, IntenseRP still streams over SSE, but the payload uses the legacy completions shape:

```json
{
  "id": "cmpl-custom",
  "object": "text_completion",
  "created": 1730000000,
  "model": "deepseek-auto",
  "choices": [
    { "text": "Hello", "index": 0, "logprobs": null, "finish_reason": null }
  ]
}
```

### Disconnect behavior

If a streaming client disconnects, IntenseRP will:

1. Mark the request as aborted
2. Stop forwarding chunks
3. Ask the driver to stop the generation in the active provider UI

---

## :material-file-document: Non-streaming (`stream: false`)

When you set `stream: false`, the server still generates via streaming internally, but it accumulates all `delta.content` pieces into one final response:

- `choices[0].message.content` is the concatenated text
- `usage` GLM Chat and QwenLM can populate it when **Count Tokens** is enabled in the provider Behavior settings

!!! note "Compatibility fields"
    `temperature`, `top_p`, and `max_tokens` are accepted for OpenAI compatibility.

    Right now, Google AI Studio is the only provider that actively applies them in the web UI. Other providers currently ignore them.

---

## :material-code-string: Text Completions (`POST /v1/completions`)

This route is the old prompt-based API shape. Instead of sending a chat transcript, you send one raw `prompt`, and IntenseRP forwards that prompt as-is after stripping recognized macros.

Right now, IntenseRP supports one prompt per request on this route. If a client sends multiple prompts in one `/v1/completions` call, the request is rejected instead of trying to fan out multiple browser generations at once.

That means the usual chat-only formatting layers are skipped here on purpose:

- No chat templates
- No injection block
- No name scanning / name substitution
- No system-message splitting tricks

On Google AI Studio specifically, this also means IntenseRP will not try to use the separate **System Instructions** field for text completions, even if you normally have that feature enabled for chat requests.

!!! warning "Macros"
    Macros still work, but they are resolved directly from the raw prompt text. If the same prompt contains conflicting macros, the latest occurrence wins. In practice that makes them behave more like inline toggles while the prompt is being read top-to-bottom.

---

## :material-alert-circle: Errors and status codes

Common status codes:

| Code | When it happens |
|---:|---|
| 401 | API keys enabled and key is missing/invalid |
| 422 | Request JSON doesn't match the expected schema |
| 503 | Driver is not running (for example, browser not started) |

For debugging, the fastest path is usually:

- Enable the console and/or logfiles
- Reproduce once
- Inspect the last warnings/errors

[:material-console: Console & Logging](../features/console-logging.md)

---

## :material-arrow-right: Related pages

<div class="grid cards" markdown>

-   :material-lan: **Network & API**

    Ports, LAN access, and API key auth.

    [:arrow_right: Network & API](../features/network-api.md)

-   :material-cloud: **Provider Support**

    Provider roadmap and lifecycle stages.

    [:arrow_right: Provider Support](provider-support.md)

-   :material-bug: **Troubleshooting**

    Common fixes and bug report checklist.

    [:arrow_right: Troubleshooting](../hands/troubleshooting.md)

-   :material-console: **Console & Logging**

    How to capture and share logs safely.

    [:arrow_right: Console & Logging](../features/console-logging.md)

</div>

---

## :material-arrow-left: Back to Advanced

[:material-arrow-left: Advanced](../advanced.md)


---

<!-- SOURCE: advanced/ip-whitelist.md -->
---
icon: material/shield-lock-outline
---

# :material-shield-lock-outline: IP Whitelist

Let's say you share a network with other people, or you expose IntenseRP through a tunnel to use it publicly. That's perfectly fine! But also insecure. Anyone on the same network or with access to the tunnel could potentially access your IntenseRP API and control it.

To avoid that, IP Whitelist lets you limit API access to specific IP addresses.

By default, it is off, and IntenseRP allows API access from any IP if that's the case.

:material-arrow-right: **Settings** -> **API Server** -> **Security** -> **Restrict Access by IP Address**

---

## When It Helps

- You enabled **Allow Local Network Access**
- You are running IntenseRP on a shared or open network
- You are exposing IntenseRP through a tunnel and want a tighter allowlist

---

## How To Use It

1. Turn on **Use IP Whitelist**
2. Add the IP addresses you want to allow
3. Save your settings

Once enabled, only those IPs can access the API. Everything else is blocked. **Make sure to add your own IP if you want to keep using the API!**

IntenseRP will also log all blocked access attempts, so you can check the console if you suspect something is trying to access your API without permission.

Example entries:

- `127.0.0.1`
- `192.168.1.50`

!!! note "Local Use"
    If you connect locally, add your local address, or else you'll lock yourself out. Some setups may also use `::1` instead of `127.0.0.1`.

!!! tip "Tunnels And Proxies"
    Some tunnels or reverse proxies may make IntenseRP see the tunnel or proxy IP instead of the original device IP. If something gets blocked unexpectedly, whitelist the IP that IntenseRP actually sees. I'm still working on improving this, though, since there's a reason you use a tunnel in the first place.

---

## :material-arrow-left: Back to Advanced

[:material-arrow-left: Advanced](../advanced.md)


---

<!-- SOURCE: advanced/glm-quirks.md -->
---
icon: material/wrench-clock
---

# :material-wrench-clock: GLM Quirks

GLM Chat (chat.z.ai) works well as a provider, but it has a few quirks you should know about. This page goes deeper into the timing settings, known issues, and workarounds that can make your experience smoother.

For the main GLM settings and behavior toggles, see [:material-chat-processing: GLM Behavior](../providers/glm-behavior.md).

---

## :material-timer-sand: Timeout & Timing Settings

![GLM Timing Settings](../pics/advanced/glm-quirks.png)

GLM's web UI can be a bit sluggish sometimes, especially on slower machines or unstable connections. IntenseRP exposes a few timing knobs under **Provider Behavior** so you can tune things to your setup.

:material-arrow-right: **Settings** -> **Provider Behavior** -> **GLM Chat** -> **Quirks**

### UI Click Timeout

How long (in milliseconds) IntenseRP waits for a UI element (button, dropdown, toggle) to become clickable before giving up.

| | |
|---|---|
| **Setting** | UI Click Timeout (ms) |
| **Default** | 3000 ms (3 seconds) |
| **Minimum** | 500 ms |

If you're seeing timeout errors when IntenseRP tries to toggle Deep Think or switch models, try bumping this up to 5000 or even 8000. Slow machines, high CPU load, or a busy browser can all cause elements to take longer to appear.

### Post-Action Delay

A small pause (in milliseconds) that IntenseRP inserts after UI actions like opening a new chat or switching models. This gives the GLM interface a moment to settle before IntenseRP tries to do the next thing.

| | |
|---|---|
| **Setting** | Post-Action Delay (ms) |
| **Default** | 500 ms |
| **Minimum** | 0 ms |

If you notice IntenseRP clicking things "too fast" for the UI to keep up (actions getting swallowed or ignored), raise this. On very fast machines you can lower it for snappier response times.

### Message Send Timeout

How long (in seconds) IntenseRP waits for the send button to become active after typing or pasting your message into the text box. This is **not** the file upload timeout - that one lives under [:material-file-upload: File Upload Mode](../providers/glm-behavior.md#file-upload-mode).

| | |
|---|---|
| **Setting** | Message Send Timeout (s) |
| **Default** | 5 seconds |
| **Minimum** | 1 second |

GLM occasionally takes a moment to "process" the pasted text before the send button lights up. If you're getting send-timeout errors, try raising this to 10 or 15.

### First Chunk Timeout

How long (in seconds) IntenseRP waits for GLM's response stream to actually begin after the request has already been sent.

| | |
|---|---|
| **Setting** | First Chunk Timeout (s) |
| **Default** | 45 seconds |
| **Minimum** | 5 seconds |

This is handy for the exact annoying case where GLM accepted the request, but the first visible response data takes a while to show up. Slow machines, overloaded browsers, or GLM servers being hammered can all make this happen.

If you're seeing "timed out waiting for intercepted first chunk" errors, try bumping this up to 60 or 90.

### Refresh After Generation

If enabled, IntenseRP waits 2 seconds after GLM finishes a response, then refreshes (reloads) the GLM Chat page.

This can sometimes restore GLM's front-end state and make Reuse Matching Chat less flaky.

| | |
|---|---|
| **Setting** | Refresh After Generation |
| **Default** | Off |
| **Delay** | 2 seconds (fixed) |

!!! warning "Tradeoff"
    This reloads the GLM page after every request, which can feel slower and may briefly flicker the UI.

---

## :material-file-upload: File Upload Timeout (recap)

This is actually a separate setting from the quirks trio above, but it's worth mentioning here since it's also timing-related.

When **Send As Text File** is enabled, IntenseRP uploads your prompt as a `.txt` file. GLM needs a moment to process the upload before the send button is active.

:material-arrow-right: **Settings** -> **Provider Behavior** -> **GLM Chat** -> **File Upload Timeout**

| | |
|---|---|
| **Default** | 15 seconds |

If you're on a slow connection or uploading very large prompts, raise this. If uploads keep timing out even at high values, check your network connection.

---

## :material-shield-lock: CAPTCHA on Login

GLM's login flow includes a CAPTCHA that IntenseRP **cannot** solve automatically. Even if you have Auto Login enabled and your credentials saved, you'll still need to complete the CAPTCHA manually in the browser window.

### What to do

1. Start the browser from IntenseRP
2. Wait for the login page to load
3. Complete the CAPTCHA in the Chromium window
4. IntenseRP handles the rest (filling credentials, clicking submit)

### Avoiding the CAPTCHA altogether

Enable **Persistent Sessions**. Once you've logged in and the session is saved, IntenseRP reuses that session on future starts so that there are no more logins and thus no more CAPTCHAs.

:material-arrow-right: **Settings** -> **Provider and Login** -> **Saved Sessions** -> **Keep Provider Sessions Signed In**

!!! tip "Strongly recommended for GLM"
    Persistent Sessions are the single best quality-of-life improvement for GLM users. The CAPTCHA is annoying, and skipping it entirely makes the experience much smoother.

See: [:material-key: Login & Sessions](../features/login-sessions.md)

---

## :material-refresh: Reuse Matching Chat Instability

Reuse Matching Chat (reusing the same chat when you send an identical prompt) is **unreliable** with GLM Chat. The "Regenerate" action sometimes errors out even though GLM actually processes the request normally. In 99.9% of cases it will not even appear at all.

If you want to experiment with it anyway, try enabling **Refresh After Generation** under **Settings -> Provider Behavior -> GLM Chat -> Quirks**. This reloads the page after every response and can sometimes restore the UI state so Regenerate becomes available again.

If your main goal is not "reuse the same chat" but more like "please stop acting weird on duplicate prompts", GLM also has **Repetition Buster**. That is the opposite strategy: IntenseRP sends a random 128-character throwaway prompt in a fresh chat, then opens another fresh chat for the real request.

That means it creates extra chats on purpose, but it also avoids depending on GLM's flaky **Regenerate** button.

---

## :material-translate: UI Language Requirement

The GLM driver expects the web UI to be in **English (en-US)**. If GLM's interface is set to Chinese or another language, IntenseRP may fail to locate buttons, toggles, and selectors.

### How to fix

1. Open the GLM browser window (it appears when you click Start)
2. Find the language setting in GLM's UI
3. Switch to **English (en-US)**
4. Refresh the page (F5 / Ctrl+R)
5. Restart from IntenseRP if needed

!!! info "IntenseRP checks for you"
    IntenseRP performs a language check on startup. If it detects a non-English GLM interface, it'll show a warning dialog and let you decide whether to continue or stop.

---

## :material-format-list-bulleted: Model Fallback Behavior

IntenseRP lets you pick which GLM model to use (GLM-5.1, GLM-5-Turbo, GLM-5V-Turbo, GLM-5, GLM-4.7) via **Settings -> Provider Behavior -> GLM Chat -> Model**.

But GLM's web UI doesn't always have every model available. Models come and go depending on rollouts, A/B testing, or maintenance. If IntenseRP can't find your selected model in the dropdown:

1. It logs a warning ("Selected model not found, falling back...")
2. It selects the **first available model** in the dropdown instead
3. Generation proceeds normally with the fallback model

This is a silent fallback that will just log a message (warning). Keep an eye on the Activity Log or Console if you suspect your model selection isn't being honored.

---

## :material-text-box-outline: Text File Filler

GLM won't let you send a file attachment with a completely empty text box. It requires *some* text alongside the upload. By default, IntenseRP pastes a single `.` (dot) as filler, but you can change this to anything you want.

:material-arrow-right: **Settings** -> **Provider Behavior** -> **GLM Chat** -> **Text File Filler**

This is a minor quirk, but worth knowing about if you notice a stray dot in your GLM chat history when using File Upload mode.

!!! info "Same for Kimi"
    Kimi also requires text alongside file uploads, so this setting applies to both GLM and Kimi providers (though each provider has its own separate filler text in case you want different ones).



---

## :material-format-list-checks: Quick Reference

| Quirk | Impact | Fix / Workaround |
|---|---|---|
| **CAPTCHA on login** | Must solve manually | Use Persistent Sessions |
| **UI language must be English** | Buttons not found | Change GLM UI to en-US |
| **Reuse Matching Chat unreliable** | Spurious errors | Use Repetition Buster, disable Reuse Matching Chat, or try Refresh After Generation |
| **Model not in dropdown** | Silent fallback | Check logs, update IntenseRP |
| **Slow UI clicks** | Timeout errors | Increase UI Click Timeout |
| **Send button delayed** | Send timeout | Increase Message Send Timeout |
| **Slow response start** | First chunk timeout | Increase First Chunk Timeout |
| **File upload stalls** | Upload timeout | Increase File Upload Timeout |
| **Text box can't be empty** | Upload fails | Keep Text File Filler set |

---

## :material-arrow-left: Back to Advanced

[:material-arrow-left: Advanced](../advanced.md)


---

<!-- SOURCE: advanced/app-flags.md -->
---
icon: material/flag-outline
---

# :material-flag-outline: App Flags

App Flags are hidden persistent key/value entries used for internal one-time behaviors (for example migrations).

They are not exposed in the Settings UI.

---

## :material-database-lock: Storage and encryption

App Flags are stored in your active config directory:

```
[config_dir]/appflags.json.enc
```

This file is encrypted using the same key as regular settings:

```
[config_dir]/settings.key
```

---

## :material-list-box-outline: Current usage

Right now, App Flags are used to track a couple of 1-time migration helpers:

- `accounts.legacy_credentials_imported`
- `loadouts.legacy_json_migrated`

What they mean:

- `accounts.legacy_credentials_imported`
  IntenseRP already imported legacy per-provider credentials into Saved Accounts.
- `loadouts.legacy_json_migrated`
  IntenseRP already attempted the old `loadouts.json` -> GUI loadouts migration.

---

## :material-console: `--clearFlags`

You can clear all App Flags by launching IntenseRP with:

```bash
--clearFlags
```

### What it does

- Clears all entries from `appflags.json.enc`
- Exits immediately after clearing
- Does not delete normal settings, account credentials, or browser profiles

### Examples

=== ":material-microsoft-windows: Packaged build (Windows)"

    ```powershell
    .\intenserp-next-v2.exe --clearFlags
    ```

=== ":material-linux: Packaged build (Linux)"

    ```bash
    ./intenserp-next-v2 --clearFlags
    ```

=== ":material-language-python: Source run"

    ```bash
    python main.py --clearFlags
    ```

!!! warning "This resets one-time guards"
    Clearing flags can re-enable one-time actions on next launch.

    That includes the old `loadouts.json` import guard, so `--clearFlags` can make IntenseRP try the legacy loadouts migration again.

---

## :material-arrow-left: Back to Advanced

[:material-arrow-left: Advanced Overview](../advanced.md)


---

<!-- SOURCE: util-reference/help-extras.md -->
---
icon: material/help-box
---

# :material-help-box: Help & Extras

The **Help & Extras** window is a small launcher for tools and project resources.

![Help & Extras window](../pics/util-reference/help_extras.png)

---

## :material-cursor-default-click: How to open it

From the main window:

1. Click **Tools**
2. The **Help & Extras** window opens

---

## :material-view-grid: What's inside

### :material-bug: Bug Report

Creates a troubleshooting `.zip` from the private internal diagnostics log and the latest saved prompt snapshots.

You need to enable the Bug Report settings first, otherwise the tool just tells you to collect things manually instead.

:material-arrow-right: [Bug Report](bug-report.md)

### :material-backup-restore: Backup / Import Settings

Back up your active config directory to a `.zip`, or restore one.

:material-arrow-right: [Backup & Import Settings](backup-import-settings.md)

### :material-web: Browser Manager

Shows the current Playwright/Patchright Chromium executable path and lets you **Install**, **Reinstall**, or **Delete** the browser bundle IntenseRP uses.

If the API/browser services are still running, it will stop you and ask you to shut everything down first.

:material-arrow-right: [Browser Manager](browser-manager.md)

### :material-puzzle-edit-outline: STMP Patcher

Patches **RossAscends's STMP** so it includes per-message names, which makes name detection in IntenseRP much more reliable.

:material-arrow-right: [STMP Patcher](stmp-patcher.md)

### :material-transfer: Migrate from v1

Imports settings from **IntenseRP Next v1.5.3+** by reading `save/config.enc` + `save/secret.key` from your old install folder.

This is a guided flow (it will ask you to pick your v1 folder), but you should still manually review your settings after.

:material-arrow-right: [Migration Guide](../migration.md)

### :material-account-group: Contributors

Shows a scrollable list of contributors. Clicking a card opens their profile.

:material-arrow-right: [Contributors](contributors.md)

### :material-chat: Discord Server

Opens the IntenseRP Next Discord server for quick questions, shared troubleshooting, and casual feedback.

:material-arrow-right: [Join Discord](https://discord.gg/4Gvjk2RdsK)

### :material-source-repository: GitHub

Opens the main IntenseRP Next GitHub repository.

:material-arrow-right: [Open Repository](https://github.com/LyubomirT/intense-rp-next)

### :material-book-open-page-variant: Docs

Opens the main documentation page.

:material-arrow-right: [Open Docs](https://intense-rp-next.readthedocs.io/en/latest/)

### :material-heart: Donate

Opens the optional financial support section in the docs.

:material-arrow-right: [Support the Project](../hands/support.md#financial-support-optional)

---

## :material-arrow-left: Back

[:material-arrow-left: Util Reference](../util-reference.md)


---

<!-- SOURCE: util-reference/bug-report.md -->
---
icon: material/bug
---

# :material-bug: Bug Report

This window creates a quick `.zip` bundle you can attach to a GitHub issue or share privately for troubleshooting.

It is meant to save time when something is broken, not to replace normal backups.

---

## :material-cursor-default-click: How to open it

1. Open **Help & Extras**
2. Click **Bug Report**

---

## :material-toggle-switch: Before it works

The tool is opt-in. It only has anything useful to export if you turn on one or both of these first:

:material-arrow-right: **Settings** -> **Logs and Troubleshooting** -> **Bug Reports**

- **Keep an Internal Log**
- **Also Save the Last Prompt**

If both are off, the window will refuse to create a bundle and tell you to either enable them first or collect files manually.

---

## :material-folder-zip: What goes into the zip

Depending on what you enabled, the bundle can include:

- `internal-log.txt`
- `latest-prompt.txt`
- `latest-system-prompt.txt` for Google AI Studio, when the separate system prompt field was used
- `latest-prompt-metadata.json`
- `prompts/prompt-index.json`
- provider-specific prompt files and metadata inside `prompts/`

The prompt index and metadata files include timestamps, so you can tell when each saved prompt snapshot was captured. The newest saved prompt is also exported separately as `latest-prompt.txt`.

---

## :material-shield-alert: Privacy notes

This feature can still include sensitive data, so treat the bundle like something you would not casually toss into a public chat.

The internal diagnostics log tries to redact a few things automatically:

- full URLs are trimmed down to just the scheme + domain
- email addresses are replaced with labels like `[email 1]`
- API key names are replaced with `[API key name]`
- IPv4 addresses are replaced with `XXX.XXX.XXX.XXX` while keeping ports

That helps, but it is not magic. Prompts are still prompts, file paths can still be revealing, and there may be context you do not want to share.

!!! warning "Still review before sharing"
    The bundle is safer than dumping raw debug logs, but it is not guaranteed to be scrubbed perfectly. Give it a quick look before uploading it anywhere public.

---

## :material-progress-clock: How export works

When you click **Create Bug Report Zip**, the window asks where to save it, then builds the archive in a background thread. That part is on purpose, so the UI does not freeze on slower machines.

The default file name looks like this:

`irp-bug-report-YYYYMMDD-HHMMSS.zip`

---

## :material-note-text: Note about storage

Prompt snapshots are stored per provider. If you are using **Providers in Parallel**, the bundle can include more than one saved prompt snapshot, and the prompt index will show which one was captured most recently overall.

Also, if you turn the Bug Report settings back off later, IntenseRP clears those saved diagnostics artifacts right after saving settings. So this is not a hidden forever-archive.

!!! warning "About disabling"
    The log and prompt storage being deleted also means that you won't be able to create a bug report bundle with anything useful in it until you turn those settings back on and reproduce the issue again.

---

## :material-arrow-left: Back

[:material-arrow-left: Util Reference](../util-reference.md)


---

<!-- SOURCE: util-reference/backup-import-settings.md -->
---
icon: material/backup-restore
---

# :material-backup-restore: Backup & Import Settings

This window is for making a quick `.zip` backup of your current IntenseRP Next v2 config directory, or restoring one later.

![Backup & Import Settings window](../pics/util-reference/backup_import_settings.png)

---

## :material-cursor-default-click: How to open it

1. Open **Help & Extras**
2. Click **Backup / Import Settings**

---

## :material-folder: What gets backed up

The backup is made from your **active config directory** (shown at the top of the window). By default, it includes everything useful for restoring the app:

- `settings.json.enc` (your encrypted settings)
- `settings.key` (the encryption key for your settings)
- `appflags.json.enc` and other small state files
- `playwright_profiles/` (used for Persistent Sessions)
- `accounts/` (Saved Accounts credentials and usage state)

!!! note "Tip: stop services for a cleaner backup"
    If the browser/services are running, some profile files can be in use. For the most complete backup, click **Stop** in the main window first.

### :material-tune: Customize

Click **Customize** to choose what Backup and Import should use:

- **Settings & State** keeps your settings, app state, small caches, and similar config files.
- **Profiles** keeps browser profile data used by Persistent Sessions.
- **Credentials** keeps Saved Accounts data. Credentials-only backups still include `settings.key` internally so IntenseRP can safely re-encrypt them during import.

All three are enabled by default. Turning off **Profiles** can make a backup/import much faster when you only want to carry settings or accounts to another install.

---

## :material-archive-arrow-up: Backup to .zip

1. Click **Backup to .zip**
2. Choose where to save the file
3. Done

By default, the file name looks like:

`intenserp-next-config-backup-YYYYMMDD-HHMMSS.zip`

If some files are locked, the backup can still succeed, but it may warn that it skipped files.

---

## :material-archive-arrow-down: Import from .zip

With all Customize options enabled, Import restores a backup by **replacing the contents** of your active config directory, and then reloading settings automatically.

If you turn some options off, Import only updates the selected parts found in the `.zip` and leaves the rest of your active config directory alone.

1. Click **Import from .zip**
2. Select a backup `.zip`
3. Confirm the warning
4. Wait for the import to finish

!!! warning "Profiles can be locked"
    If **Persistent Sessions** are enabled and the browser/services are running, import can fail because profile files are in use. Stop services first and retry.

---

## :material-arrow-left: Back

[:material-arrow-left: Util Reference](../util-reference.md)


---

<!-- SOURCE: util-reference/browser-manager.md -->
---
icon: material/web
---

# :material-web: Browser Manager

The **Browser Manager** window will deal with the Playwright-managed Chromium browser for you.

It shows the current Chromium executable path IntenseRP will use, and gives you quick controls to install, reinstall it cleanly, or remove it entirely.

!!! warning "Stop services first"
    If the API/browser services are already running, Browser Manager will block changes and ask you to stop everything from the main window first.

---

## :material-help-circle: Why not just install once and forget about it?

Recently an issue has come up where a WAF (Web Application Firewall) on some providers (GLM and Qwen so far) blocks the installed Playwright browser from using them (perhaps due to it being outdated, or just a weird quirk of the WAF). The resolution to that issue was to reinstall the browser, which made it work again. The Browser Manager essentially gives you the tools to do exactly that, without needing to mess with command lines or hidden folders.


## :material-cursor-default-click: How to open it

From the main window:

1. Click **Tools**
2. Click **Browser Manager**

---

## :material-file-cabinet: What it shows

![Browser Manager window](../pics/util-reference/browser_manager.png)

At the top, you get the current browser executable path. If Chromium is already installed, that path points directly to the Playwright/Patchright executable IntenseRP launches. If nothing is installed yet, the window tells you that too.

---

## :material-playlist-edit: Actions

### Install

Appears when no browser installation is currently detected.

Browser Manager installs the Chromium bundle IntenseRP needs, then refreshes the status/path right away.

### Reinstall

Removes the current browser installation, downloads a fresh one, then refreshes the path.

This is handy when the browser install got corrupted, half-updated, or outdated.

### Delete

Removes the local Playwright browser installation used by IntenseRP.

You can always come back later and click **Install** again.

---

## :material-arrow-left: Back

[:material-arrow-left: Util Reference](../util-reference.md)


---

<!-- SOURCE: util-reference/stmp-patcher.md -->
---
icon: material/puzzle-edit-outline
---

# :material-puzzle-edit-outline: STMP Patcher

This window patches **RossAscends's SillyTavern MultiPlayer (STMP)** so it includes per-message names in Chat Completion payloads.

That makes IntenseRP much better at detecting the real user/character names when you're using STMP.

![STMP Patcher window](../pics/util-reference/stmp_patcher.png)

---

## :material-cursor-default-click: How to open it

1. Open **Help & Extras**
2. Click **STMP Patcher**

---

## :material-folder-search: Selecting the STMP folder

Click **Select STMP folder** and pick your RossAscends STMP root folder.

The patcher checks for:

- `server.js` (to confirm it's an STMP folder)
- `src/api-calls.js` (the file it patches)

After selecting a folder, you'll see a status like:

- **Status: already patched** (the button is disabled)
- **Status: not patched** (you can apply the patch)

---

## :material-auto-fix: Applying the patch

1. Click **Apply patch**
2. Confirm the warning (it will modify a file)
3. When it finishes, restart STMP

The patcher creates a backup copy next to `src/api-calls.js` before writing changes (example: `api-calls.js.irpnext.bak`).

!!! tip "Already using the Feature docs?"
    For the "why", plus the IntenseRP settings you need for name detection, see:

    :material-arrow-right: [Features - STMP Support](../features/stmp-support.md)

---

## :material-arrow-left: Back

[:material-arrow-left: Util Reference](../util-reference.md)


---

<!-- SOURCE: util-reference/contributors.md -->
---
icon: material/account-group
---

# :material-account-group: Contributors

This window shows a scrollable list of project contributors.

![Contributors window](../pics/util-reference/contributors.png)

---

## :material-cursor-default-click: How to open it

1. Open **Help & Extras**
2. Click **Contributors**

---

## :material-open-in-new: Links and avatars

- Clicking a contributor card opens their profile link in your browser.
- Avatars may take a moment to load (and may not load at all if you have no internet access).

---

## :material-arrow-left: Back

[:material-arrow-left: Util Reference](../util-reference.md)



---

<!-- SOURCE: hands/contact.md -->
---
icon: material/email
---

# :material-email: Means of Contact

If you need to reach me or the community, these are the best places to do it.

!!! tip "Bug reports and feature requests"
    Please open a GitHub issue first - it keeps things searchable and easier to track.

    [Open issues](https://github.com/LyubomirT/intense-rp-next/issues){ .md-button }
    [New issue](https://github.com/LyubomirT/intense-rp-next/issues/new/choose){ .md-button }

---

<div class="grid cards" markdown>

-   :material-github: **GitHub**

    Best for: bug reports, feature requests, pull requests.

    `github.com/LyubomirT`

    [:arrow_right: View profile](https://github.com/LyubomirT)

-   :material-chat: **Discord Server**

    Best for: quick questions, shared troubleshooting, and casual feedback.

    `discord.gg/4Gvjk2RdsK`

    [:arrow_right: Join server](https://discord.gg/4Gvjk2RdsK)

-   :material-send: **Telegram**

    Best for: quick DMs (mobile-friendly).

    Handle: `@LyubomirT`

    [:arrow_right: Open chat](https://t.me/LyubomirT)

-   :material-email: **Email**

    Best for: private stuff or sensitive details.

    `ternavski103@gmail.com`

    [:arrow_right: Send email](mailto:ternavski103@gmail.com)

</div>

!!! warning "Please redact secrets"
    If you share logs/screenshots, remove API keys, passwords, and personal info first.

---

## :material-arrow-left: Back to Home

[:material-arrow-left: Home](../index.md)


---

<!-- SOURCE: hands/support.md -->
---
icon: material/heart
---

# :material-heart: Support IntenseRP Next

If IntenseRP Next v2 made your setup easier (or saved you from paying for an API), thank you for using it!

This project is built and maintained by [one person](https://github.com/LyubomirT), so a little help goes a long way. There is absolutely no pressure to donate, though. Stars, bug reports, and thoughtful feedback are already huge.

---

## :material-star: The easiest ways to help

If you are not sure what to do, starring the repo and reporting what you tried (even if it "just didn't work") is genuinely helpful. It makes the project easier to discover, and it gives me real-world signals about what breaks first.

<div class="grid cards" markdown>

-   :material-star: **Star the repository**

    Stars are a simple signal that the project is useful, and they help other people find it.

    [:arrow_right: Star on GitHub](https://github.com/LyubomirT/intense-rp-next/stargazers)

-   :material-bug: **Report bugs**

    If something breaks, please open an issue with your version, OS, and what you did right before it failed. Logs (redacted) are extra helpful.

    [:arrow_right: Open issues](https://github.com/LyubomirT/intense-rp-next/issues)

-   :material-lightbulb: **Suggest features**

    Ideas are welcome - especially if you include your use case and what "done" would look like for you.

    [:arrow_right: New issue](https://github.com/LyubomirT/intense-rp-next/issues/new/choose)

-   :material-code-braces: **Contribute code**

    PRs are welcome, even small ones (docs fixes, cleanups, bugfixes). If you're unsure, start by opening an issue first.

    [:arrow_right: View the repo](https://github.com/LyubomirT/intense-rp-next)

-   :material-message-text: **Give feedback**

    Quick UX notes, shared troubleshooting, and casual feedback fit well in the Discord server. For private stuff, use the [contact options](contact.md) instead.

    [:arrow_right: Join Discord](https://discord.gg/4Gvjk2RdsK)

-   :material-share-variant: **Share it (optional)**

    If you know someone who would benefit from a "DeepSeek/GLM/Moonshot/QwenLM in SillyTavern" bridge, sharing the docs or the repo is appreciated.

</div>

---

## :material-currency-usd: Financial support (optional)

If you want to support development financially, thank you! It helps me spend more time on maintenance, fixes, and new features.

!!! note "No Ko-fi / Buy Me a Coffee right now"
    I'm Ukrainian, and due to regional Stripe/PayPal restrictions, platforms like Ko-fi or Buy Me a Coffee are effectively unavailable for me.

### Donations via Donatello

Donatello is a Ukrainian donation platform that supports various payment methods, including bank transfers and crypto. If you want to support IntenseRP Next, you can do that there (currently for Ukraine / EU residents only).

[:arrow_right: Donate via Donatello](https://donatello.to/lyubomirt)

### Bank transfer (IBAN / SWIFT)

```
Recipient name: TERNAVSKYI LIUBOMYR
IBAN: UA873052990262086400972406403
SWIFT/BIC: PBANUA2X
Bank name: PrivatBank
Country: Ukraine
Reference / purpose / note (optional): Donation for IntenseRP Next
```

### Crypto (USDT)

```
Token: USDT
Network: TRC20
Address: TCG9DpeWMKKoYH3KT51JQuUJMrzPouZVRG
```

!!! warning "Please double-check the network"
    Sending crypto to the wrong network can permanently lose funds.

---

## :material-arrow-left: Back to Home

[:material-arrow-left: Home](../index.md)



---

<!-- SOURCE: hands/faq.md -->
---
icon: material/frequently-asked-questions
---

# :material-frequently-asked-questions: FAQ

Quick answers to the questions that come up the most. If you need a step-by-step checklist, start with :material-bug: [Troubleshooting](troubleshooting.md).

---

## :material-help-circle: General

??? question "What is IntenseRP Next v2?"
    A local desktop app + OpenAI-compatible API that lets clients like SillyTavern talk to provider web chats (DeepSeek / GLM / Moonshot / QwenLM / Perplexity / Google AI Studio) by driving them in a real browser.

??? question "Is this an official DeepSeek or SillyTavern project?"
    Nope. This is a third-party tool and is not affiliated with DeepSeek, SillyTavern, or any provider.

??? question "Do I need a paid provider API key?"
    No. IntenseRP uses provider web apps you log into in the browser (DeepSeek / GLM / Moonshot / QwenLM / Perplexity / Google AI Studio). This project does not use paid official provider APIs.

??? question "What platforms are supported?"
    Windows and Linux are the supported targets right now. A graphical desktop is required because it launches a real browser.

??? question "Why does it open a browser window?"
    Because that's how it works: IntenseRP actually drives the provider UI (and intercepts the underlying network stream). It is not a headless, server-only API.

---

## :material-power-plug: Setup & usage

??? question "What endpoint do I paste into SillyTavern?"
    By default:

    `http://127.0.0.1:7777/v1`

    If you change the port in Settings, update the endpoint to match.

??? question "Do I need to keep the browser open?"
    Yes - keep the provider browser window open while you use IntenseRP. You can minimize it, but if you close it you'll usually need to press Start again.

??? question "Which model should I pick?"
    Use the preset that matches your active provider:

    - DeepSeek: `deepseek-auto` / `deepseek-chat` / `deepseek-reasoner`
    - GLM Chat: `glm-auto` / `glm-chat` / `glm-reasoner`
    - Moonshot: `moonshot-auto` / `moonshot-chat` / `moonshot-reasoner`
    - QwenLM: `qwen-auto` / `qwen-chat` / `qwen-reasoner`
    - Perplexity: `perplexity-auto` / `perplexity-chat` / `perplexity-reasoner`
    - Google AI Studio: `aistudio-auto` / `aistudio-chat` / `aistudio-reasoner`

??? question "Why are responses slow sometimes?"
    Two common reasons:

    - IntenseRP processes one request at a time by default (requests are queued)
    - DeepThink can add extra time

    For details, see :material-api: [API Behavior](../advanced/api-behavior.md).

??? question "My character names look wrong (or always say User/Character)."
    This is usually just name passing/detection. Start here: :material-format-text: [Formatting](../features/formatting.md).

---

## :material-lan: Networking & security

??? question "Can I connect from my phone or another PC?"
    Yes - enable **Allow Local Network Access**, then use your computer's LAN IP in the endpoint (example: `http://192.168.1.100:7777/v1`). See :material-lan: [Network & API](../features/network-api.md).

??? question "Can I expose IntenseRP to the internet?"
    Not recommended. IntenseRP is designed for local/LAN use. If you need remote access, use a VPN and consider enabling API keys.

??? question "Why am I getting 401 Unauthorized?"
    You most likely enabled **Require API Keys** in Settings. Either disable it, or put the same key into your client. See :material-key-variant: [API Keys](../features/network-api.md#require-api-keys).

---

## :material-lock: Privacy & data

??? question "Does IntenseRP store my provider password?"
    Only if you enable **Sign In Automatically**. Your config directory contains sensitive data (credentials, API keys, cookies), so treat it like a password vault. If you prefer, leave it off and just log in manually.

??? question "Where are my settings and sessions saved?"
    In your config directory (`[config_dir]`). If you enabled Persistent Sessions, it can also contain saved browser profiles for your providers. See :material-cog: [System](../features/system.md).

---

## :material-bug: Troubleshooting & support

??? question "The first launch takes forever - is it frozen?"
    Usually not. On first run it may download/verify browser components. Let it finish once - subsequent launches are much faster.

??? question "What's the best way to report a bug?"
    GitHub issues are best. Include your version, OS, exact steps to reproduce, and logs (redacted). Start with :material-bug: [Troubleshooting](troubleshooting.md) for a checklist and a copy/paste template.

??? question "I still need help - where do I reach you?"
    For quick help and shared troubleshooting, join the [Discord server](https://discord.gg/4Gvjk2RdsK).

    For private contact options, see :material-email: [Means of Contact](contact.md).

---

## :material-arrow-left: Back to Home

[:material-arrow-left: Home](../index.md)


---

<!-- SOURCE: index.md -->
---
icon: material/home
---

# Welcome to IntenseRP Next v2

<p align="center">
  <img
    src="assets/logo-strip.png"
    alt="IntenseRP Next v2 logo strip"
    style="max-width: 900px; width: 100%; height: auto;"
  />
</p>

**IntenseRP Next v2** is a complete rewrite of the original IntenseRP Next project. I rebuilt it from the ground up so that it's MUCH more stable, faster, and easier to use. It's a modern (but hacky) tool for getting free access to LLMs via their web apps, and connecting it to SillyTavern (or other clients) for RPs.

<div class="grid cards" markdown>

-   :material-rocket-launch: **Getting Started**

    New to IntenseRP? Set up your environment and start roleplaying in minutes.

    [:arrow_right: Get Started](getting-started.md)

-   :material-transfer: **Migration Guide**

    Coming from **IntenseRP Next v1** or **IntenseRP API** (by Omega-Slender)? Learn how to move to v2.

    [:arrow_right: Migrate to v2](migration.md)

-   :material-star-four-points: **Features**

    Explore the new architecture, tech stack, and capabilities of v2.

    [:arrow_right: See Features](features.md)

-   :material-flask-outline: **Experimental**

    Opt-in features that are still evolving.

    [:arrow_right: Experimental](experimental.md)

</div>

## Why v2?

IntenseRP Next v2 takes an entirely different path from its predecessors. I've learned from the challenges faced by the original **IntenseRP API** (by Omega-Slender) and **IntenseRP Next v1**.

### The "Rewrite" Philosophy

Instead of patching old code, I started from scratch. So, now we have:

*   **Modern Tech Stack**: I built it with **Python 3.13+**, **FastAPI**, **PySide6**, and **Playwright**.
*   **Stability First**: For v1, I used the original HTML scraping method, with my own then-buggy network interception. Now, v2 only has native network interception thanks to Playwright.
*   **Performance**: Optimized for speed and low resource usage.
*   **Maintainability**: A modular codebase that is easier to contribute to and extend.

### Key Differences

| Feature | IntenseRP API / Next v1 | IntenseRP Next v2 |
| :------ | :---------------------- | :---------------- |
| **Backend** | Python (Flask) | Python (FastAPI) |
| **UI** | Customtkinter | Native (PySide6) |
| **Automation** | SeleniumBase (UC) | Playwright (Patchright) |
| **Stability** | Workaround-based | Native patching |
| **Scraping** | HTML Parsing + Buggy Network Interception | Network Interception |

!!! note "Work in Progress"
    This project is currently under active development. Features are being added rapidly. Please check the [GitHub Repository](https://github.com/LyubomirT/intense-rp-next) for the latest updates.

## Community & Support

Most of the support resources are still being built. Meanwhile, you can:

[Contact The Dev](hands/contact.md){ .md-button }
[Join Discord](https://discord.gg/4Gvjk2RdsK){ .md-button }
[Report a Bug](https://github.com/LyubomirT/intense-rp-next/issues){ .md-button }
[Support the Project](hands/support.md){ .md-button }


---



---

<!-- SOURCE: experimental/parallel-mode-network.md -->
# Parallel Mode Network Architecture

This document explains the network connection flow and architecture of the "Parallel Mode" feature in IntenseRP.

## Overview

Parallel Mode allows the application to handle multiple requests concurrently by utilizing multiple browser instances and accounts. It consists of a multi-slot architecture where each slot represents a specific driver instance (and its associated browser/account).

## Key Components

- **ParallelDriversManager**: Responsible for the lifecycle (start, stop, crash monitoring) of multiple driver instances.
- **RuntimeExecutionSlot**: An abstraction representing a single driver lane. Each slot has a unique ID, a label, and a reference to its driver.
- **RequestQueue**: Each slot maintains its own asynchronous queue of pending requests.
- **Worker**: A dedicated task for each slot that consumes requests from the queue and executes them through the driver.
- **API Server (FastAPI)**: Routes incoming OpenAI-compatible requests to the appropriate slot based on the requested model and the current load.

## Visual Flow: Request Lifecycle

The following diagram illustrates how a single request travels from the client to a specific parallel slot and back.

```mermaid
sequenceDiagram
    participant C as Client (e.g., SillyTavern)
    participant API as API Server (FastAPI)
    participant LB as Slot Selector
    participant Q as RequestQueue (Slot X)
    participant W as Worker (Slot X)
    participant D as Driver (Slot X)
    participant B as Browser (Account X)

    C->>API: POST /v1/chat/completions
    API->>LB: _resolve_request_slot(model)
    LB-->>API: Target Slot (Least Loaded)
    API->>Q: Put QueueEntry
    Note over Q,W: Request is queued if Slot is busy
    Q-->>W: Get QueueEntry
    W->>D: generate_response(messages, ...)
    D->>B: Automate UI / Intercept RPC
    B-->>D: Raw Stream Chunks
    D-->>W: Normalized Stream Chunks
    W-->>API: Put response_queue (SSE format)
    API-->>C: SSE stream (data: {...})
```

## Network Architecture (Multi-Slot Fan-out)

In Parallel Mode, the API server acts as a load balancer for multiple internal driver "lanes".

```mermaid
graph TD
    Client1[Client Request A] --> API[API Server]
    Client2[Client Request B] --> API
    
    API --> LB[Load Balancer / Slot Selector]
    
    subgraph Parallel Runtime Slots
        direction LR
        LB --> Slot1[Slot: DeepSeek 1]
        LB --> Slot2[Slot: DeepSeek 2]
        LB --> Slot3[Slot: AI Studio 1]
        
        Slot1 --> Q1[Queue 1]
        Slot2 --> Q2[Queue 2]
        Slot3 --> Q3[Queue 3]
        
        Q1 --> W1[Worker 1]
        Q2 --> W2[Worker 2]
        Q3 --> W3[Worker 3]
        
        W1 --> D1[Driver 1]
        W2 --> D2[Driver 2]
        W3 --> D3[Driver 3]
    end
    
    D1 --> B1[Browser: DeepSeek Acc 1]
    D2 --> B2[Browser: DeepSeek Acc 2]
    D3 --> B3[Browser: AI Studio Acc 1]

    style API fill:#f9f,stroke:#333,stroke-width:2px
    style LB fill:#bbf,stroke:#333,stroke-width:2px
```

## Load Balancing Logic

The `API` class implements a "least loaded" strategy in `_select_execution_slot_for_provider`:
1. **Filtering**: Identifies all running slots for the requested provider.
2. **Load Calculation**: Calculates load for each slot (`queued requests` + `1 if currently processing`).
3. **Selection**:
   - Picks the slot(s) with the minimum load.
   - If multiple slots have the same minimum load, it favors slots that haven't been used yet.
   - Finally, it uses a Round Robin / LRU approach among the least-loaded slots to ensure even distribution.

## Parallelization Types

1. **Multi-Provider Parallelism**: Running different providers (e.g., DeepSeek and AI Studio) simultaneously.
2. **Full Parallelization (Multi-Account)**: Running multiple instances of the *same* provider using different credentials managed via `EceManager`.
3. **Request Queue Parallelization**: Allowing the API to accept and queue multiple requests instead of blocking with a "busy" error.


---

<!-- SOURCE: experimental/sarg.md -->
# Stateful Agentic Relay Gateway (SARG)

SARG is a hybrid proxy/relay system designed to solve connection instability, network timeouts, and sleep-mode disconnects when connecting a secure web frontend like **Janitor AI (HTTPS)** to a local model proxy server like **Intense RP Next** via a VPN (e.g., Tailscale).

---

## The Problem & The SARG Solution

1. **Browser Mixed Content Restrictions**: Browsers running HTTPS sites (like `janitorai.com`) block requests to plain HTTP endpoints (like your Tailscale IP `http://100.x.y.z:7777`) due to mixed content blocking.
2. **Mac Sleep Modes & TCP Drops**: When your computer sleeps or you switch Wi-Fi networks, active inbound TCP sockets drop. If the browser requests the API while the path is cold, the connection fails.

**SARG solves this** by splitting your setup into two pieces:
- **Cloud Edge Relay**: An always-on public HTTPS server (VPS/Cloud) that accepts requests from Janitor AI and forwards them. If your local machine goes offline or is sleeping, it falls back to a Gemini 3.5 Flash agent via the **Google Antigravity SDK** to complete the generation, preventing chat failure.
- **Local Client**: Runs on your local Mac/PC, establishing an *outbound* WebSocket connection to the Cloud Edge. Outbound connections easily bypass firewalls and automatically re-establish themselves after sleep mode.

---

## Getting Started

### 1. Install Dependencies Locally
Ensure you have the required dependencies installed in your Python environment:
```bash
# Activate your virtual environment and install dependencies
source venv/bin/activate
pip install -r SARG/requirements.txt
```

### 2. Deploy the Cloud Edge Server
You need to deploy `edge_server.py` to a cloud server (VPS, Railway, Render, etc.) so it has a public HTTPS URL.

#### Option A: Deploying on a VPS (Ubuntu/Debian)
1. Copy `edge_server.py` and `requirements.txt` to your VPS.
2. Set your environment variables:
   ```bash
   export GEMINI_API_KEY="your-google-ai-studio-key"
   export PORT=8080
   ```
3. Install dependencies and run the server:
   ```bash
   pip3 install -r requirements.txt
   python3 edge_server.py
   ```
4. Set up Caddy or Nginx to proxy HTTPS to port 8080 (Railway/Render handle HTTPS automatically).

#### Option B: Deploying on Railway / Render / Koyeb
1. Create a new service pointing to your GitHub repository or upload the files directly.
2. Set the build command to `pip install -r SARG/requirements.txt` and the start command to `python SARG/edge_server.py`.
3. Set the Environment Variable:
   - `GEMINI_API_KEY`: Get one from [Google AI Studio](https://aistudio.google.com/app/api-keys).
   - `PORT`: `8080` (or whatever the platform defaults to).

---

### 3. Run SARG Local Client
Once your cloud server is running, start the local client on your Mac/PC to connect the tunnel:

```bash
source venv/bin/activate
python SARG/local_client.py --edge-ws wss://your-edge-domain.com/ws/tunnel --local-api http://127.0.0.1:7777
```

- Change `wss://your-edge-domain.com` to your deployed cloud domain (use `ws://` if testing locally).
- If your Intense RP Next server runs on a different port, change `http://127.0.0.1:7777` accordingly.

---

### 4. Connect Janitor AI
1. Open your chat settings on **Janitor AI**.
2. Set **API Type** to `OpenAI`.
3. Set the **Reverse Proxy / OpenAI URL** to your Cloud Edge Server URL:
   ```
   https://your-edge-domain.com/v1
   ```
4. Click **Check API Connection**.
5. Save settings and start chatting!

---

## How Agentic Fallback Works
When a request arrives at the Cloud Edge Server, it checks if a local client is connected. 

- **Local Client Connected**: The request is routed to your Mac, processed by Intense RP Next, and streamed back to Janitor AI.
- **Local Client Offline (PC Sleeping/Shut down)**: The server spins up a Google Antigravity Agent using the Gemini 3.5 Flash model and your `GEMINI_API_KEY` to fulfill the request. The response streams back to Janitor AI as standard OpenAI SSE chunks, keeping your session active and responsive.


---

<!-- SOURCE: experimental/vision-features.md -->
---
icon: material/eye-outline
---

# :material-eye-outline: Vision Features (Experimental)

IntenseRP Next now includes experimental Vision features that allow the AI to "see" and "remember" images using local object detection and semantic embedding models. 

These features enable powerful multimodal workflows without relying on the primary provider's vision capabilities (which can be expensive or censored).

---

## :material-cube-scan: Scene Graph Generator (YOLO)

The `SceneGraphGenerator` uses Ultralytics YOLO models (e.g., `yolo11n.pt`, `yolov8n.pt`) to detect objects in an image and generate a text-based "Scene Graph". This graph describes what objects are present, their relative sizes, and their spatial relationships to one another (e.g., "The cup is to the left of the laptop and below it.").

This text can then be injected into your prompt so the language model understands the composition of an image.

**Requirements:**
- Python packages: `ultralytics`
- Model weights: `yolo11n.pt` or `yolov8n.pt` (automatically downloaded if not present).

---

## :material-brain: Visual RAG Store (CLIP + FAISS)

The `VisualRAGStore` acts as a long-term memory for images. When an image is processed, it is converted into a semantic vector embedding using a small local CLIP model (`clip-ViT-B-32`).

You can attach text context to an image (e.g., "This is the layout of the space station's command deck.") and store it. Later, if a visually similar image is provided, IntenseRP uses FAISS (Facebook AI Similarity Search) to retrieve the stored context and inject it into the conversation.

**Features:**
- **Semantic Search:** Finds similar images based on meaning and content, not just exact pixel matches.
- **Local Processing:** Embeddings are generated locally using `sentence-transformers`, meaning your images aren't sent to a third-party embedding API.
- **Fast Retrieval:** Uses FAISS for sub-millisecond similarity lookups.

**Requirements:**
- Python packages: `sentence-transformers`, `faiss-cpu`, `Pillow`, `imagehash`
