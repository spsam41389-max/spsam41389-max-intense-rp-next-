---
icon: material/robot-outline
---

# :material-robot-outline: Autonomous Director Mode

Autonomous Director Mode is an experimental feature designed to automate provider switching and orchestration behind the scenes. Instead of relying on a single provider for every turn of the chat, IntenseRP Next can dynamically evaluate the context and pick the best provider for the specific message.

---

## :material-tab: 3 Tabs, Not 3 Browsers

A major optimization introduced in Autonomous Director Mode is how we handle multiple providers in parallel. 

In older setups, attempting to run 3 different providers at the same time would spawn 3 entirely separate Chromium instances, eating up massive amounts of RAM and cluttering your system. 

With the new Director Mode, IntenseRP leverages a unified browser context:
- It launches **one single browser window**.
- It opens **separate tabs** for each active provider (e.g., DeepSeek in Tab 1, GLM in Tab 2, Qwen in Tab 3).
- It handles session isolation at the tab level rather than the browser level where possible, or utilizes lightweight isolated browser contexts.

This drastically reduces memory footprint, speeds up provider switching, and keeps your desktop cleaner while you run a full multi-provider loadout.

---

## :material-cogs: How It Works (Visualized)

When enabled, Autonomous Director Mode acts as a proxy-level router between your frontend and the backend web instances. Here is a visual breakdown of the architecture:

```mermaid
flowchart TD
    %% Styling
    classDef client fill:#2a2a2a,stroke:#666,stroke-width:2px,color:#fff
    classDef proxy fill:#402060,stroke:#9050d0,stroke-width:2px,color:#fff
    classDef browser fill:#113355,stroke:#3388ff,stroke-width:2px,color:#fff
    classDef tab fill:#225522,stroke:#44aa44,stroke-width:2px,color:#fff

    A[Frontend Client<br/>SillyTavern / Janitor AI]:::client -->|API Request| B(IntenseRP Router<br/>Director Mode):::proxy
    
    B -->|Analyzes Prompt| C{Context Evaluation}:::proxy
    
    subgraph Single Browser Window
        C -->|Logic/Worldbuilding| T1[Tab 1: DeepSeek / Perplexity]:::tab
        C -->|Creative/NSFW| T2[Tab 2: Qwen / Moonshot]:::tab
        C -->|Quick Dialogue| T3[Tab 3: GLM Chat]:::tab
    end
    
    T1 -.->|Response| B
    T2 -.->|Response| B
    T3 -.->|Response| B
    
    B -->|OpenAI Compatible Stream| A
```

### The Process

1. **Context Analysis:** It reads the incoming prompt from your frontend (like SillyTavern or Janitor AI). It evaluates metadata such as the length of the prompt, the system instructions, and previous context.
2. **Provider Dispatch:** Instead of using whatever you manually selected in the UI, the Director decides which provider is best suited for the task based on your configured loadout rules. For example, it might route logic-heavy prompts to Perplexity, and creative/roleplay responses to Moonshot or Qwen.
3. **Tab Switching:** The routing happens instantly across the pre-opened tabs in your single browser window. The playwright controller simply shifts focus to the required tab, executes the request, and reads the DOM output.

Because the browser is already loaded and the sessions are active, there is **zero cold-boot overhead** when swapping between providers mid-conversation.

### Client Integration (Janitor AI, Chub AI)

When connected to frontends like **Janitor AI** or **Chub AI**, the Director acts as the brain behind the custom OpenAI endpoint (`http://127.0.0.1:7777/v1`). It translates standard OpenAI API requests into dynamic browser actions, letting you use multiple providers seamlessly in your favorite web clients. 

For full details on how the API bridge translates requests for these clients, see the [Getting Started - How the Integration Works](../getting-started.md#how-the-integration-works) guide.

To configure loadouts for Director Mode, refer to the [Loadouts](loadouts.md) documentation.
