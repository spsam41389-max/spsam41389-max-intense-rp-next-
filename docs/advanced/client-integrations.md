---
icon: material/web
---

# :material-web: Client Integrations (Janitor AI, Chub AI)

IntenseRP Next acts as an **API Bridge** (or Reverse Proxy) between your chat frontend (like Janitor AI, Chub AI, or SillyTavern) and the underlying provider's web interface (like DeepSeek, Google AI Studio, etc).

This page details exactly how that integration works under the hood.

## :material-bridge: How the API Bridge Works

Most modern AI chat frontends are built to talk to standard APIs, usually defaulting to the OpenAI standard format. IntenseRP Next exploits this standard to let you use web-only providers seamlessly.

When you connect a frontend to `http://127.0.0.1:7777/v1`:

1. **The Request:** The frontend (e.g., Janitor AI) thinks it is talking to the official OpenAI API. It bundles up your persona, the bot's persona, and the chat history into a standard API payload.
2. **The Interception:** IntenseRP Next receives this payload locally on your machine.
3. **The Translation:** IntenseRP applies your selected formatting templates to convert the structured API payload into a raw text prompt.
4. **The Execution:** The prompt is sent to the active provider's browser tab using Playwright automation.
5. **The Stream:** IntenseRP intercepts the incoming web UI response (usually an SSE stream or WebSocket) and translates it back into an OpenAI-compatible stream.
6. **The Response:** The frontend receives the stream, entirely unaware that the text was generated via a browser automation layer.

### Visual Architecture

```mermaid
flowchart TD
    subgraph Frontend Clients
        J[Janitor AI]
        C[Chub AI]
        S[SillyTavern]
    end

    subgraph IntenseRP Next
        API[OpenAI API Server\n127.0.0.1:7777/v1]
        F[Formatter\nTranslates payload to text]
        P[Playwright Driver\nAutomates browser UI]
    end

    subgraph Browser & Providers
        D[DeepSeek UI]
        G[Google AI Studio UI]
        Q[QwenLM UI]
    end

    J -->|Standard OpenAI payload| API
    C -->|Standard OpenAI payload| API
    S -->|Standard OpenAI payload| API
    
    API --> F
    F --> P
    
    P -->|Types prompt into web UI| D
    P -.->|Optional| G
    P -.->|Optional| Q
    
    D -->|Intercepts response stream| P
    P -->|Translates to OpenAI stream| API
    API -->|Streams back to client| J
```

## :material-application-cog: Specific Client Notes

### Janitor AI

Janitor AI allows configuring a **Custom OpenAI Endpoint**. Because Janitor AI is entirely web-based, connecting to a local address (`127.0.0.1`) requires the browser itself to allow mixed content (or CORS). 

* IntenseRP automatically handles CORS headers, so modern browsers can communicate with the local server from the Janitor AI web app.
* Janitor AI heavily relies on the System Prompt to guide behavior. IntenseRP's formatting engine ensures the system prompt is injected correctly, either prepended to the user's first message or sent natively if the provider supports it (like Google AI Studio).

### Chub AI

Chub AI (Venus Chub) works similarly to Janitor AI. It provides a robust interface for defining characters and lorebooks.

* When Chub AI injects lorebooks, it often does so dynamically into the chat history or system prompt.
* IntenseRP parses these dynamic payloads flawlessly, formatting them into the unified text block that the web provider expects.

### SillyTavern

SillyTavern is a local client, meaning no CORS issues. It is the most robust frontend supported, offering extreme customization of the API payload (Custom Chat Completion templates).

* SillyTavern users often send massive context payloads (e.g., summarizing previous chats or injecting massive lorebooks).
* IntenseRP handles these by aggressively formatting the entire block, but users should be mindful of the web provider's actual context limit, as web UIs usually have stricter context windows than paid APIs.

---

## :material-arrow-left: Back to Advanced

[:material-arrow-left: Advanced](../advanced.md)
